//! Pinned Rust profiles and restartable upgrades. Never run project scripts here.
use super::{Result, read};
use serde::Deserialize;
use std::{collections::BTreeSet, fs, io::Write};
use tempfile::NamedTempFile;

const BASE: &str = include_str!("../standards.toml");
const LOCAL_CI: &str = include_str!("../.github/workflows/ci.yml");
const SECTION: &str = "\n# Project recipes\n";
const PIN: &str = "standards.toml";
const WORKFLOW: &str = ".github/workflows/ci.yml";

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Manifest {
    version: String,
    policy_revision: String,
    project: String,
    language: String,
    platform: String,
    workflow: String,
    managed: Vec<String>,
    shared: Vec<String>,
    #[serde(default)]
    components: Vec<Component>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Component {
    path: String,
    project: String,
}

fn parse(text: &str) -> Result<Manifest> {
    toml::from_str(text).map_err(|_| "Invalid standards.toml".into())
}

fn validate_project(project: &str) -> Result<()> {
    if matches!(
        project,
        "cli" | "library" | "desktop" | "web" | "service" | "mcp-server"
    ) {
        Ok(())
    } else {
        Err("Choose a supported project type".into())
    }
}

// No absolute paths, traversal, symlink parents or ambiguous aliases.
fn directory(path: &str) -> Result<()> {
    let mut current = std::path::PathBuf::new();
    for part in path.split('/') {
        current.push(part);
        if matches!(part, "" | "." | "..")
            || !fs::symlink_metadata(&current).is_ok_and(|m| m.is_dir())
        {
            return Err("Invalid component or configuration directory".into());
        }
    }
    Ok(())
}

fn effective(pin: &Manifest) -> Result<BTreeSet<&str>> {
    let target = parse(BASE)?;
    if pin.version != target.version
        || pin.policy_revision != target.policy_revision
        || pin.language != target.language
        || pin.platform != target.platform
        || pin.managed != target.managed
        || pin.shared != target.shared
        || !matches!(pin.workflow.as_str(), "source" | "pinned")
    {
        return Err("Policy, platform, language or ownership mismatch".into());
    }
    validate_project(&pin.project)?;
    let mut projects = BTreeSet::from([pin.project.as_str()]);
    let mut paths = BTreeSet::new();
    for component in &pin.components {
        directory(&component.path)?;
        validate_project(&component.project)?;
        if !paths.insert(&component.path) {
            return Err("Duplicate component".into());
        }
        projects.insert(&component.project);
    }
    Ok(projects)
}

fn verify_workflow(source: bool) -> Result<()> {
    directory(".github/workflows")?;
    let workflow = read(WORKFLOW)?;
    if source {
        if workflow != LOCAL_CI
            || read(".github/workflows/rust-ci.yml")?
                != include_str!("../.github/workflows/rust-ci.yml")
        {
            return Err("Source workflow drift".into());
        }
    } else {
        let revision = workflow
            .lines()
            .find_map(|l| l.strip_prefix("      tooling-revision: "))
            .unwrap_or_default();
        let caller = format!(
            "KyleTheAutomator/engineering-standards/.github/workflows/rust-ci.yml@{revision}\n    with:\n      tooling-revision: {revision}"
        );
        if revision.len() != 40
            || !revision.bytes().all(|b| b.is_ascii_hexdigit())
            || workflow != LOCAL_CI.replace("./.github/workflows/rust-ci.yml", &caller)
        {
            return Err("Expected reviewed CI caller with matching immutable workflow and tooling revisions".into());
        }
    }
    Ok(())
}

pub(super) fn inspect() -> Result<String> {
    let pin = parse(&read(PIN)?)?;
    let profiles = effective(&pin)?;
    verify_workflow(pin.workflow == "source")?;
    if let Some(edit) = managed(&pin)?.first() {
        return Err(format!("Managed file drift: {}", edit.path));
    }
    if profiles.contains("mcp-server") {
        directory("docs/security")?;
        if read("docs/security/threat-model.md")?.trim().is_empty() {
            return Err("Empty MCP threat model".into());
        }
    }
    Ok(format!(
        "Partial inspection: Rust {profiles:?}, {} policy {}. Review CI provenance, project-owned files and component behavior separately.",
        pin.platform, pin.version
    ))
}

fn new_manifest(project: &str) -> String {
    BASE.replace("project = \"cli\"", &format!("project = \"{project}\""))
        .replace("workflow = \"source\"", "workflow = \"pinned\"")
}

fn updated(text: &str) -> Result<String> {
    let target = parse(BASE)?;
    let version = toml::from_str::<toml::Table>(text)
        .ok()
        .and_then(|t| t.get("version")?.as_str().map(String::from))
        .ok_or("Invalid standards.toml")?;
    if version != target.version
        && !version
            .strip_prefix("0.0.")
            .is_some_and(|v| v.parse::<u32>().is_ok())
    {
        return Err(
            "Unsupported migration or downgrade. Breaking changes require owner approval.".into(),
        );
    }
    let replacement = text.replacen(
        &format!("version = \"{version}\""),
        &format!("version = \"{}\"", target.version),
        1,
    );
    if parse(&replacement).is_ok() {
        return Ok(replacement);
    }
    // The four-key pilot manifest had no platform, ownership or workflow mode.
    let (legacy, fields) = BASE
        .split_once("platform = ")
        .ok_or("Missing platform declaration")?;
    let extra = fields.replace("workflow = \"source\"", "workflow = \"pinned\"");
    if replacement.lines().count() != legacy.lines().count() {
        return Err("Review custom manifest before migration".into());
    }
    Ok(format!("{}\nplatform = {extra}", replacement.trim_end()))
}

struct Change<'a> {
    path: &'a str,
    old: Option<String>,
    new: String,
}

fn existing(path: &str) -> Result<Option<String>> {
    match fs::symlink_metadata(path) {
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(None),
        _ => read(path).map(Some),
    }
}

fn managed(pin: &Manifest) -> Result<Vec<Change<'static>>> {
    let source = pin.workflow == "source";
    let files: [(&str, &[&str], &str); 4] = [
        (
            ".editorconfig",
            &[include_str!("../templates/baseline/1d3a1ed/.editorconfig")],
            include_str!("../templates/rust/.editorconfig"),
        ),
        (
            "lefthook.yml",
            &[include_str!("../templates/baseline/1d3a1ed/lefthook.yml")],
            include_str!("../templates/rust/lefthook.yml"),
        ),
        (
            "bootstrap.sh",
            &[
                include_str!("../templates/baseline/1d3a1ed/bootstrap.sh"),
                include_str!("../templates/baseline/b54e88c/bootstrap.sh"),
            ],
            include_str!("../templates/rust/bootstrap.sh"),
        ),
        if source {
            (
                "Justfile",
                &[
                    include_str!("../templates/baseline/1d3a1ed/Justfile.source"),
                    include_str!("../templates/baseline/b54e88c/Justfile.source"),
                    include_str!("../templates/baseline/252019b/Justfile.source"),
                    include_str!("../templates/baseline/04535ad/Justfile.source"),
                ],
                include_str!("../Justfile"),
            )
        } else {
            (
                "Justfile",
                &[
                    include_str!("../templates/baseline/1d3a1ed/Justfile"),
                    include_str!("../templates/baseline/b54e88c/Justfile"),
                ],
                include_str!("../templates/rust/Justfile"),
            )
        },
    ];
    let mut edits = Vec::new();
    for (path, baselines, template) in files {
        let old = existing(path)?;
        let mut new = template.to_owned();
        if let Some(file) = &old {
            let (body, tail) = if path == "Justfile" {
                file.split_at(file.find(SECTION).unwrap_or(file.len()))
            } else {
                (file.as_str(), "")
            };
            if body == template {
                continue;
            }
            if !baselines.contains(&body) {
                return Err(format!("Conflict: review local changes to {path}"));
            }
            new.push_str(tail);
        }
        edits.push(Change { path, old, new })
    }
    Ok(edits)
}

impl Change<'_> {
    fn apply(&self) -> Result<()> {
        let mut temp = NamedTempFile::new_in(".").map_err(|e| e.to_string())?;
        if self.old.is_some() {
            let attrs = fs::metadata(self.path).map_err(|e| e.to_string())?;
            temp.as_file()
                .set_permissions(attrs.permissions())
                .map_err(|e| e.to_string())?;
        }
        temp.write_all(self.new.as_bytes())
            .and_then(|()| temp.as_file().sync_all())
            .map_err(|e| e.to_string())?;
        if existing(self.path)? != self.old {
            return Err(format!("Concurrent change to {}", self.path));
        }
        if self.old.is_some() {
            temp.persist(self.path)
        } else {
            temp.persist_noclobber(self.path)
        }
        .map_err(|e| e.to_string())?;
        Ok(())
    }
}

pub(super) fn sync(project: Option<&str>, preview: bool) -> Result<String> {
    read("Cargo.toml")?;
    let old = existing(PIN)?;
    let new = match (&old, project) {
        (Some(text), None) => updated(text)?,
        (Some(text), Some(_)) => text.clone(),
        (None, Some(p)) => {
            validate_project(p)?;
            new_manifest(p)
        }
        (None, None) => return Err("Missing standards.toml".into()),
    };
    let pin = parse(&new)?;
    effective(&pin)?;
    if project.is_some_and(|p| p != pin.project) {
        return Err("Existing project type differs".into());
    }
    let mut edits = managed(&pin)?;
    // Commit the manifest last. A retry recognizes each previous or fully replaced template.
    if old.as_deref() != Some(&new) {
        edits.push(Change {
            path: PIN,
            old,
            new,
        })
    }
    if edits.is_empty() {
        return Ok("No changes".into());
    }
    let mut report = String::new();
    for edit in edits {
        if !preview {
            edit.apply()?;
        }
        let status = if edit.old.is_some() {
            "update"
        } else {
            "create"
        };
        let action = if preview { "Would" } else { "Applied" };
        report.push_str(&format!("{action} {status} {}\n", edit.path));
        if preview {
            let before = edit.old.as_deref().unwrap_or_default();
            for (prefix, lines, other) in [('-', before, &*edit.new), ('+', &*edit.new, before)] {
                for line in lines.lines().filter(|l| !other.lines().any(|s| s == *l)) {
                    report.push_str(&format!("{prefix}{line}\n"));
                }
            }
        }
    }
    Ok(report + "Submit through a reviewed PR and require the quality gate.")
}

#[cfg(test)]
mod tests {
    use super::Change;
    use std::fs;

    #[test]
    fn stop_before_publish_if_the_file_changed() {
        let dir = tempfile::tempdir_in(".").unwrap();
        let path = dir.path().join("example");
        let change = Change {
            path: path.to_str().unwrap(),
            old: Some("before".into()),
            new: "target".into(),
        };
        fs::write(&path, "concurrent edit").unwrap();
        assert!(change.apply().is_err());
        assert_eq!(fs::read_to_string(&path).unwrap(), "concurrent edit");
    }
}

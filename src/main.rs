//! Offline project policy inspection and conservative Rust template installation.
#![forbid(unsafe_code)]

use serde::Deserialize;
use std::{env, fs, io::Write, path::Path, process::ExitCode};

const VERSION: &str = env!("CARGO_PKG_VERSION");
const BASE: &str = include_str!("../standards.toml");
const USAGE: &str = "standards <init|migrate|update|check|verify|diff|status|doctor|exceptions|explain ID|version> [--project cli|mcp-server|desktop|library|web|service] [--language rust] [--dry-run] [--json]";

type Result<T> = std::result::Result<T, String>;

#[derive(Deserialize, PartialEq)]
#[serde(deny_unknown_fields)]
struct Manifest {
    version: String,
    policy_revision: String,
    project: String,
    language: String,
}

fn read(path: &str) -> Result<String> {
    if !fs::symlink_metadata(path).is_ok_and(|m| m.is_file() && m.len() < 1_048_576) {
        return Err(format!("Missing, oversized or non-regular file: {path}"));
    }
    fs::read_to_string(path).map_err(|_| format!("Cannot read {path}"))
}

fn parse(input: &str) -> Result<Manifest> {
    toml::from_str(input).map_err(|_| "Invalid standards.toml".into())
}

fn profile(project: &str) -> Result<String> {
    if !matches!(
        project,
        "cli" | "mcp-server" | "desktop" | "library" | "web" | "service"
    ) {
        return Err("Choose a supported project type".into());
    }
    Ok(BASE.replace("project = \"cli\"", &format!("project = \"{project}\"")))
}

fn templates() -> [(&'static str, &'static str); 4] {
    [
        (
            ".editorconfig",
            include_str!("../templates/rust/.editorconfig"),
        ),
        (
            "lefthook.yml",
            include_str!("../templates/rust/lefthook.yml"),
        ),
        (
            "bootstrap.sh",
            include_str!("../templates/rust/bootstrap.sh"),
        ),
        ("Justfile", include_str!("../templates/rust/Justfile")),
    ]
}

// Preflight the whole plan. Never replace customized files, including dangling links.
fn sync(project: Option<&str>, preview: bool) -> Result<String> {
    read("Cargo.toml")?;
    let pin = match project {
        Some(p) => profile(p)?,
        None => profile(&parse(&read("standards.toml")?)?.project)?,
    };
    let mut plan = Vec::new();
    for (path, content) in templates()
        .into_iter()
        .chain([("standards.toml", pin.as_str())])
    {
        if Path::new(path).try_exists().map_err(|e| e.to_string())?
            || fs::symlink_metadata(path).is_ok()
        {
            if read(path)? != content
                && !(path == "Justfile" && read(path)? == include_str!("../Justfile"))
            {
                return Err(format!("Conflict: review local changes to {path}"));
            }
        } else {
            plan.push((path, content));
        }
    }
    if plan.is_empty() {
        return Ok("No changes".into());
    }
    let mut report = Vec::new();
    for (path, content) in plan {
        if !preview {
            fs::File::create_new(path)
                .and_then(|mut f| f.write_all(content.as_bytes()))
                .map_err(|e| format!("{path}: {e}"))?;
        }
        report.push(format!(
            "{} {path}",
            if preview { "Would create" } else { "Created" }
        ));
    }
    Ok(report.join("\n"))
}

fn exceptions() -> Result<String> {
    match fs::symlink_metadata(".standards") {
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => {}
        Ok(meta)
            if meta.is_dir()
                && fs::symlink_metadata(".standards/exceptions.toml")
                    .is_err_and(|e| e.kind() == std::io::ErrorKind::NotFound) => {}
        _ => return Err("Exceptions require independent approval and expiry verification".into()),
    }
    Ok("No project exceptions".into())
}

fn check() -> Result<String> {
    let pin = parse(&read("standards.toml")?)?;
    if pin != parse(&profile(&pin.project)?)? {
        return Err("Policy pin or language mismatch".into());
    }
    exceptions()?;
    for file in [
        "README.md",
        "AGENTS.md",
        "CHANGELOG.md",
        "Cargo.toml",
        "Cargo.lock",
        "Justfile",
        "deny.toml",
    ] {
        if read(file)?.trim().is_empty() {
            return Err(format!("Empty {file}"));
        }
    }
    for (path, template) in templates() {
        if read(path)? != template
            && !(path == "Justfile" && read(path)? == include_str!("../Justfile"))
        {
            return Err(format!("Managed file drift: {path}"));
        }
    }
    if pin.project == "mcp-server" && read("docs/security/threat-model.md")?.trim().is_empty() {
        return Err("Empty MCP threat model".into());
    }
    Ok(format!(
        "Rust {} baseline files match policy {VERSION}. Manual review still required.",
        pin.project
    ))
}

fn explain(id: &str) -> Result<String> {
    let docs = [
        include_str!("../standards/agents/README.md"),
        include_str!("../standards/core/architecture.md"),
        include_str!("../standards/core/delivery.md"),
        include_str!("../standards/core/docs.md"),
        include_str!("../standards/core/governance.md"),
        include_str!("../standards/core/quality.md"),
        include_str!("../standards/core/releases.md"),
        include_str!("../standards/core/security.md"),
        include_str!("../standards/languages/README.md"),
        include_str!("../standards/projects/README.md"),
    ];
    docs.iter()
        .flat_map(|s| s.split("\n## "))
        .find(|s| s.split_once(" — ").is_some_and(|(code, _)| code == id))
        .map(|s| s.trim().to_owned())
        .ok_or_else(|| "Unknown requirement".into())
}

fn run(args: &[&str]) -> Result<String> {
    match args {
        ["--version" | "version"] => Ok(format!("standards {VERSION}")),
        ["-h" | "--help"] => Ok(USAGE.into()),
        ["explain", id] => explain(id),
        ["exceptions"] => exceptions(),
        ["status" | "check"] => check(),
        ["doctor"] => {
            for tool in [
                "cargo",
                "just",
                "lefthook",
                "cargo-llvm-cov",
                "cargo-deny",
                "gitleaks",
            ] {
                if !env::split_paths(&env::var_os("PATH").unwrap_or_default())
                    .any(|d| d.join(tool).is_file())
                {
                    return Err(format!("Missing {tool}"));
                }
            }
            check()
        }
        ["verify"] => {
            let message = check()?;
            if !std::process::Command::new("just")
                .arg("check")
                .stdout(std::process::Stdio::from(std::io::stderr()))
                .status()
                .is_ok_and(|s| s.success())
            {
                return Err("just check failed".into());
            }
            Ok(message)
        }
        ["diff"] | ["update", "--dry-run"] => sync(None, true),
        ["update"] => sync(None, false),
        [
            "init" | "migrate",
            "--language",
            "rust",
            "--project",
            p,
            tail @ ..,
        ] if tail.is_empty() || *tail == ["--dry-run"] => sync(Some(p), !tail.is_empty()),
        _ => Err(USAGE.into()),
    }
}

fn main() -> ExitCode {
    let values: Vec<_> = env::args().skip(1).collect();
    let mut args: Vec<_> = values.iter().map(String::as_str).collect();
    let json = args.last() == Some(&"--json");
    if json {
        args.pop();
    }
    let result = run(&args);
    let ok = result.is_ok();
    let message = result.unwrap_or_else(|e| e);
    if json {
        println!("{}", serde_json::json!({"ok":ok,"message":message}))
    } else if ok {
        println!("{message}")
    } else {
        eprintln!("{message}")
    }
    if ok {
        ExitCode::SUCCESS
    } else {
        ExitCode::FAILURE
    }
}

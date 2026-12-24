//! Verify time-bound exception records without granting any waiver to other checks.
use crate::{Result, explain};
use jiff::{SignedDuration, Span, Timestamp, tz::TimeZone};
use serde::Deserialize;
use std::{
    collections::HashSet,
    fs, io,
    os::unix::fs::MetadataExt,
    path::{Path, PathBuf},
};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Records {
    exception: Vec<Record>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Authority {
    owner: String,
    project: Vec<Project>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Project {
    checkout: PathBuf,
    approval: Vec<Record>,
}

#[derive(Deserialize, PartialEq)]
#[serde(deny_unknown_fields)]
struct Record {
    id: String,
    issue: u64,
    rule: String,
    scope: String,
    rationale: String,
    risk: String,
    mitigation: String,
    remediation: String,
    reviewer: String,
    approval_ref: String,
    approved_at: String,
    reviewed_at: String,
    expires_at: String,
    category: Category,
    severity: Option<Severity>,
    discovered_at: Option<String>,
}

#[derive(Deserialize, PartialEq)]
#[serde(rename_all = "kebab-case")]
enum Category {
    Security,
    Tests,
    Coverage,
    Tooling,
    Debt,
    Architecture,
    Permanent,
}

#[derive(Deserialize, PartialEq)]
#[serde(rename_all = "lowercase")]
enum Severity {
    Critical,
    High,
    Medium,
    Low,
}

fn timestamp(value: &str) -> Result<Timestamp> {
    value
        .parse()
        .map_err(|_| "CORE-004: invalid UTC timestamp".into())
}

fn required(ok: bool, message: &str) -> Result<()> {
    if ok {
        Ok(())
    } else {
        Err(format!("CORE-004: {message}"))
    }
}

impl Record {
    fn details(&self, root: &Path) -> Result<()> {
        required(
            self.id.starts_with("EXC-")
                && self.id.len() > 4
                && self.id[4..].bytes().all(|b| b.is_ascii_digit())
                && self.issue > 0
                && [
                    &self.rationale,
                    &self.risk,
                    &self.mitigation,
                    &self.remediation,
                    &self.reviewer,
                ]
                .iter()
                .all(|s| !s.trim().is_empty()),
            "missing or invalid exception details",
        )?;
        required(
            self.approval_ref.len() == 40
                && self.approval_ref.bytes().all(|b| b.is_ascii_hexdigit()),
            "invalid approval reference",
        )?;
        required(explain(&self.rule).is_ok(), "unknown rule")?;
        let file = root.join(&self.scope);
        required(
            self.scope.split('/').all(|part| {
                !matches!(part, "" | "." | "..") && !part.contains(['*', '?', '[', ']', '\\'])
            }) && file.canonicalize().is_ok_and(|resolved| resolved == file)
                && file.is_file(),
            "scope must be one existing project file",
        )
    }

    fn dates(&self, now: Timestamp) -> Result<()> {
        let approved = timestamp(&self.approved_at)?;
        let reviewed = timestamp(&self.reviewed_at)?;
        let expires = timestamp(&self.expires_at)?;
        required(
            approved <= reviewed && reviewed <= now && now < expires,
            "inactive or expired exception",
        )?;
        required(
            reviewed
                .to_zoned_datetime(TimeZone::UTC)
                .checked_add(Span::new().months(3))
                .map(|z| z.timestamp())
                .is_ok_and(|due| now < due),
            "quarterly review due",
        )?;
        let security = self.rule.starts_with("SEC-") || self.rule.starts_with("PRIV-");
        let limit = match (&self.category, &self.severity, &self.discovered_at) {
            (Category::Security, Some(severity), Some(discovery)) => {
                let start = timestamp(discovery)?;
                required(start <= approved, "discovery must precede approval")?;
                let days = match severity {
                    Severity::Critical => 1,
                    Severity::High => 7,
                    Severity::Medium | Severity::Low => 30,
                };
                start.checked_add(SignedDuration::from_hours(24 * days))
            }
            (
                Category::Tests | Category::Coverage | Category::Tooling | Category::Debt,
                None,
                None,
            ) if !security => approved.checked_add(SignedDuration::from_hours(24 * 90)),
            (Category::Architecture, None, None) if !security => {
                approved.checked_add(SignedDuration::from_hours(24 * 180))
            }
            (Category::Permanent, None, None) if !security => approved
                .to_zoned_datetime(TimeZone::UTC)
                .checked_add(Span::new().months(12))
                .map(|z| z.timestamp()),
            _ => return Err("CORE-004: invalid security classification".into()),
        };
        required(
            limit.is_ok_and(|max| expires <= max),
            "exception exceeds the remediation deadline",
        )
    }
}

fn metadata(path: &Path) -> Result<Option<fs::Metadata>> {
    match path.symlink_metadata() {
        Ok(m) => Ok(Some(m)),
        Err(e) if e.kind() == io::ErrorKind::NotFound => Ok(None),
        Err(_) => Err("CORE-004: inaccessible exception metadata".into()),
    }
}

fn document<T: serde::de::DeserializeOwned>(path: &Path) -> Result<T> {
    let input = fs::read_to_string(path).map_err(|_| "CORE-004: unreadable record")?;
    toml::from_str(&input).map_err(|_| "CORE-004: invalid record".into())
}

// The operator supplies approvals independently of any files, arguments or environment
// controlled by the checked project. Never follow links or accept writable registries.
fn receipts(root: &Path, dir: &Path, uid: u32) -> Result<Authority> {
    let file = dir.join("approvals.toml");
    for path in [dir, &file] {
        let m = metadata(path)?.ok_or("CORE-004: owner approval registry unavailable")?;
        required(
            m.uid() == uid
                && m.mode() & 0o022 == 0
                && !path.starts_with(root)
                && if path == dir {
                    m.is_dir()
                } else {
                    m.is_file() && m.nlink() == 1 && m.len() < 1_048_576
                },
            "untrusted approval registry",
        )?;
    }
    document(&file)
}

fn validate(records: Records, authority: Authority, root: &Path, now: Timestamp) -> Result<String> {
    let mut projects = authority.project.iter().filter(|p| p.checkout == root);
    let project = projects.next().ok_or("CORE-004: project not authorized")?;
    required(
        projects.next().is_none() && !records.exception.is_empty(),
        "ambiguous project or empty request",
    )?;
    let mut ids = HashSet::new();
    let mut report = Vec::new();
    for r in records.exception {
        r.details(root)?;
        r.dates(now)?;
        required(ids.insert(r.id.clone()), "duplicate exception ID")?;
        let mut receipts = project.approval.iter().filter(|a| a.id == r.id);
        required(
            authority.owner == r.reviewer
                && receipts.next() == Some(&r)
                && receipts.next().is_none(),
            "approval absent, revoked or inconsistent",
        )?;
        report.push(format!("{} {} expires {}", r.id, r.rule, r.expires_at));
    }
    Ok(report.join("\n"))
}

fn inspect(root: &Path, dir: &Path, uid: u32, now: Timestamp) -> Result<String> {
    let folder = root.join(".standards");
    required(
        metadata(&folder)?.is_none_or(|m| m.is_dir()),
        "invalid exception directory",
    )?;
    let path = folder.join("exceptions.toml");
    let Some(m) = metadata(&path)? else {
        return Ok("No project exceptions".into());
    };
    required(m.is_file() && m.len() < 1_048_576, "invalid exception file")?;
    validate(document(&path)?, receipts(root, dir, uid)?, root, now)
}

pub(super) fn check() -> Result<String> {
    let root = std::env::current_dir().map_err(|_| "CORE-004: inaccessible checkout")?;
    inspect(
        &root,
        Path::new("/etc/engineering-standards"),
        0,
        Timestamp::now(),
    )
}

#[cfg(test)]
#[path = "../tests/support/exception_tests.rs"]
mod tests;

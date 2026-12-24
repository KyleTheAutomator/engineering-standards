use super::*;
use std::os::unix::fs::{PermissionsExt, symlink};

const FIELDS: &str = r#"
id = "EXC-001"
rule = "TEST-002"
issue = 42
scope = "lib.rs"
rationale = "Porting the storage adapter"
risk = "Incomplete legacy coverage"
mitigation = "Read-only operation"
remediation = "Add missing adapter tests"
reviewer = "owner"
approval_ref = "a123456789012345678901234567890123456789"
approved_at = "2026-01-01T00:00:00Z"
reviewed_at = "2026-01-01T00:00:00Z"
expires_at = "2026-04-01T00:00:00Z"
category = "coverage"
"#;

fn at(when: &str) -> Timestamp {
    timestamp(when).unwrap()
}

fn record() -> Record {
    toml::from_str(FIELDS).unwrap()
}

struct Fixture {
    _temp: tempfile::TempDir,
    root: PathBuf,
    dir: PathBuf,
    uid: u32,
}

impl Fixture {
    fn new() -> Self {
        let temp = tempfile::tempdir().unwrap();
        let root = temp.path().join("checkout");
        let dir = temp.path().join("authority");
        fs::create_dir_all(root.join(".standards")).unwrap();
        fs::write(root.join("lib.rs"), "").unwrap();
        fs::create_dir(&dir).unwrap();
        fs::set_permissions(&dir, fs::Permissions::from_mode(0o700)).unwrap();
        let uid = dir.metadata().unwrap().uid();
        let f = Self {
            _temp: temp,
            root,
            dir,
            uid,
        };
        f.submit(FIELDS);
        f.authorize(FIELDS);
        f
    }
    fn submit(&self, fields: &str) {
        fs::write(
            self.root.join(".standards/exceptions.toml"),
            format!("[[exception]]\n{fields}"),
        )
        .unwrap();
    }
    fn authorize(&self, fields: &str) {
        let file = self.dir.join("approvals.toml");
        fs::write(
            &file,
            format!(
                "owner='owner'\n[[project]]\ncheckout={:?}\n[[project.approval]]\n{fields}",
                self.root
            ),
        )
        .unwrap();
        fs::set_permissions(file, fs::Permissions::from_mode(0o600)).unwrap();
    }
    fn check(&self) -> Result<String> {
        inspect(&self.root, &self.dir, self.uid, at("2026-02-01T00:00:00Z"))
    }
}

#[test]
fn checks_expiry_and_review_at_the_exact_boundary() {
    let mut r = record();
    assert!(r.dates(at("2025-12-31T23:59:59Z")).is_err());
    assert!(r.dates(at("2026-01-01T00:00:00Z")).is_ok());
    assert!(r.dates(at("2026-03-31T23:59:59Z")).is_ok());
    assert!(r.dates(at(&r.expires_at)).is_err());
    r.expires_at = "2026-04-01T00:00:01Z".into();
    assert!(r.dates(at(&r.approved_at)).is_err());
    r.category = Category::Architecture;
    assert!(r.dates(at("2026-04-01T00:00:00Z")).is_err());
    r.reviewed_at = "2026-03-30T00:00:00Z".into();
    assert!(r.dates(at("2026-04-01T00:00:00Z")).is_ok());
    r.expires_at = "2027-01-01T00:00:00Z".into();
    assert!(r.dates(at(&r.reviewed_at)).is_err());
    r.category = Category::Permanent;
    assert!(r.dates(at(&r.reviewed_at)).is_ok());
    r.expires_at = "2027-01-01T00:00:01Z".into();
    assert!(r.dates(at(&r.reviewed_at)).is_err());
}

#[test]
fn security_deadlines_begin_at_discovery() {
    let mut r = record();
    r.rule = "SEC-005".into();
    let now = at(&r.approved_at);
    assert!(r.dates(now).is_err());
    r.category = Category::Security;
    assert!(r.dates(now).is_err());
    let discovery = now - SignedDuration::from_hours(1);
    r.discovered_at = Some(discovery.to_string());
    for (severity, days) in [
        (Severity::Critical, 1),
        (Severity::High, 7),
        (Severity::Medium, 30),
        (Severity::Low, 30),
    ] {
        r.severity = Some(severity);
        let deadline = discovery + SignedDuration::from_hours(24 * days);
        r.expires_at = deadline.to_string();
        assert!(r.dates(now).is_ok());
        r.expires_at = (deadline + SignedDuration::from_secs(1)).to_string();
        assert!(r.dates(now).is_err());
    }
}

#[test]
fn independent_approval_is_required_for_each_unmodified_record() {
    let f = Fixture::new();
    assert!(f.check().unwrap().contains("EXC-001 TEST-002"));
    fs::write(f.root.join("other.rs"), "").unwrap();
    f.submit(&FIELDS.replace("lib.rs", "other.rs"));
    assert!(f.check().is_err());
    f.submit(&format!("{FIELDS}\n[[exception]]{FIELDS}"));
    assert!(f.check().is_err());
    f.submit(FIELDS);
    f.authorize(&FIELDS.replace("EXC-001", "EXC-002"));
    assert!(f.check().is_err());
    f.authorize(&format!("{FIELDS}\n[[project.approval]]{FIELDS}"));
    assert!(f.check().is_err());
    f.authorize(FIELDS);
    fs::remove_file(f.dir.join("approvals.toml")).unwrap();
    assert!(f.check().is_err());
}

#[test]
fn invalid_details_or_unsafe_targets_fail_even_with_matching_receipts() {
    let f = Fixture::new();
    symlink("lib.rs", f.root.join("link.rs")).unwrap();
    for (value, replacement) in [
        ("issue = 42", "issue = 0"),
        ("TEST-002", "TEST-000"),
        ("lib.rs", "**"),
        ("lib.rs", "../other.rs"),
        ("lib.rs", "link.rs"),
        ("lib.rs", "/etc/passwd"),
        ("lib.rs", "missing.rs"),
        ("2026-04-01", "2026-02-31"),
        ("reviewer = \"owner\"", "reviewer = \"another\""),
        ("a123", "123"),
        ("Read-only operation", "   "),
        ("EXC-001", "EXC-abc"),
    ] {
        let change = FIELDS.replace(value, replacement);
        f.submit(&change);
        f.authorize(&change);
        assert!(f.check().is_err(), "{value} -> {replacement}");
    }
}

#[test]
fn rejects_untrusted_registries_and_invalid_files() {
    let f = Fixture::new();
    let registry = f.dir.join("approvals.toml");
    assert!(receipts(&f.root, &f.dir, f.uid + 1).is_err());
    assert!(receipts(&f.dir, &f.dir, f.uid).is_err());
    fs::set_permissions(&registry, fs::Permissions::from_mode(0o666)).unwrap();
    assert!(f.check().is_err());
    fs::remove_file(&registry).unwrap();
    symlink(f.root.join(".standards/exceptions.toml"), &registry).unwrap();
    assert!(f.check().is_err());
    fs::write(f.root.join(".standards/exceptions.toml"), [0xff]).unwrap();
    assert!(f.check().is_err());
    assert!(metadata(&f.root.join("a".repeat(4096))).is_err());
}

#[test]
fn rejects_empty_requests_and_indirect_record_directories() {
    let f = Fixture::new();
    let folder = f.root.join(".standards");
    fs::write(folder.join("exceptions.toml"), "exception=[]").unwrap();
    assert!(f.check().is_err());
    fs::rename(&folder, f.root.join("alternate")).unwrap();
    symlink("alternate", &folder).unwrap();
    assert!(f.check().is_err());
}

#[test]
fn rejects_local_anonymous_or_foreign_project_receipts() {
    let f = Fixture::new();
    let file = f.dir.join("approvals.toml");
    fs::write(&file, [0xff]).unwrap();
    assert!(f.check().is_err());
    fs::write(&file, "[corrupt]").unwrap();
    assert!(f.check().is_err());
    f.authorize(FIELDS);
    let original = fs::read_to_string(&file).unwrap();
    f.submit("unknown=true");
    assert!(f.check().is_err());
    f.submit(FIELDS);
    fs::write(&file, original.replace("checkout\"", "other\"")).unwrap();
    assert!(f.check().is_err());
    fs::write(&file, original.replace("owner='owner'", "owner='outsider'")).unwrap();
    assert!(f.check().is_err());
}

#[test]
fn rejects_bad_dates_and_future_discovery() {
    let mut r = record();
    let now = at(&r.approved_at);
    r.approved_at = "bad".into();
    assert!(r.dates(now).is_err());
    r.approved_at = now.to_string();
    r.reviewed_at = "bad".into();
    assert!(r.dates(now).is_err());
    r.reviewed_at = now.to_string();
    for category in [Category::Debt, Category::Tooling, Category::Tests] {
        r.category = category;
        assert!(r.dates(now).is_ok());
    }
    r.category = Category::Security;
    r.severity = Some(Severity::Critical);
    r.discovered_at = Some("bad".into());
    assert!(r.dates(now).is_err());
    r.discovered_at = Some((now + SignedDuration::from_hours(1)).to_string());
    assert!(r.dates(now).is_err());
}

#[test]
fn rejects_symlinked_request_files_and_overlong_paths() {
    let f = Fixture::new();
    let file = f.root.join(".standards/exceptions.toml");
    fs::remove_file(&file).unwrap();
    symlink("missing", &file).unwrap();
    assert!(f.check().is_err());
    let now = at("2026-01-01T00:00:00Z");
    for len in [4076, 4096] {
        let dir = f
            .root
            .join("d/".repeat((len - f.root.as_os_str().len()) / 2));
        assert!(inspect(&dir, &f.dir, f.uid, now).is_err());
        assert!(receipts(&f.root, &dir, f.uid).is_err());
    }
}

#[test]
fn projects_without_records_do_not_need_an_authority() {
    let f = Fixture::new();
    fs::remove_file(f.root.join(".standards/exceptions.toml")).unwrap();
    fs::remove_file(f.dir.join("approvals.toml")).unwrap();
    assert_eq!(f.check().unwrap(), "No project exceptions");
}

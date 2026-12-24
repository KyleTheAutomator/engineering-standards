use std::{fs, os::unix::fs::symlink, path::Path, process::Command};
use tempfile::TempDir;

fn cli(root: &Path, args: &str, ok: bool) -> String {
    let output = Command::new(env!("CARGO_BIN_EXE_standards"))
        .current_dir(root)
        .args(args.split_whitespace())
        .output()
        .unwrap();
    assert_eq!(output.status.success(), ok, "{args}: {output:?}");
    String::from_utf8(if ok { output.stdout } else { output.stderr }).unwrap()
}

fn fixture() -> TempDir {
    let dir = tempfile::tempdir().unwrap();
    for file in [
        "Cargo.toml",
        "Cargo.lock",
        "CHANGELOG.md",
        "AGENTS.md",
        "README.md",
        "deny.toml",
    ] {
        fs::write(dir.path().join(file), "# test").unwrap();
    }
    dir
}

#[test]
fn previews_then_installs_without_clobbering() {
    let dir = fixture();
    let root = dir.path();
    cli(root, "init --language rust --project cli --dry-run", true);
    assert!(!root.join("Justfile").exists());
    cli(root, "migrate --language rust --project cli", true);
    cli(root, "check", true);
    assert!(cli(root, "diff", true).contains("No changes"));
    fs::remove_file(root.join(".editorconfig")).unwrap();
    cli(root, "update --dry-run", true);
    assert!(!root.join(".editorconfig").exists());
    cli(root, "update", true);
    fs::write(root.join("lefthook.yml"), "local").unwrap();
    cli(root, "check", false);
    cli(root, "update", false);
    assert_eq!(
        fs::read_to_string(root.join("lefthook.yml")).unwrap(),
        "local"
    );
}

#[test]
fn rejects_untrusted_inputs_without_partial_writes() {
    let dir = fixture();
    let root = dir.path();
    symlink("missing", root.join("Justfile")).unwrap();
    cli(root, "init --language rust --project cli", false);
    assert!(!root.join(".editorconfig").exists());
    assert!(!root.join("missing").exists());
    cli(root, "init --language rust --project unknown", false);
    cli(root, "diff", false);
    for bad in [
        "invalid",
        "version='bad'\npolicy_revision='x'\nproject='cli'\nlanguage='rust'",
    ] {
        fs::write(root.join("standards.toml"), bad).unwrap();
        cli(root, "check", false);
    }
}

#[test]
fn requires_threat_model_and_rejects_unverified_exceptions() {
    let dir = fixture();
    let root = dir.path();
    cli(root, "init --language rust --project mcp-server", true);
    cli(root, "status", false);
    fs::create_dir_all(root.join("docs/security")).unwrap();
    fs::write(root.join("docs/security/threat-model.md"), "  ").unwrap();
    cli(root, "check", false);
    fs::write(root.join("docs/security/threat-model.md"), "# Model").unwrap();
    cli(root, "check", true);
    fs::create_dir(root.join(".standards")).unwrap();
    cli(root, "exceptions", true);
    fs::write(root.join(".standards/exceptions.toml"), "approved=true").unwrap();
    cli(root, "check", false);
}

#[test]
fn explains_rules_offline_and_reports_invalid_usage() {
    let dir = fixture();
    let root = dir.path();
    assert!(cli(root, "explain TEST-002", true).contains("85%"));
    cli(root, "explain UNKNOWN", false);
    cli(root, "--help", true);
    cli(root, "invalid", false);
    cli(root, "version", true);
    let msg = cli(root, "version --json", true);
    assert_eq!(
        serde_json::from_str::<serde_json::Value>(&msg).unwrap()["ok"],
        true
    );
}

#[test]
fn doctor_checks_tools_and_only_verify_invokes_just() {
    let dir = fixture();
    let root = dir.path();
    cli(root, "init --language rust --project cli", true);
    let call = |arg: &str| {
        Command::new(env!("CARGO_BIN_EXE_standards"))
            .current_dir(root)
            .env("PATH", root)
            .arg(arg)
            .output()
            .unwrap()
            .status
            .success()
    };
    assert!(!call("doctor"));
    for tool in [
        "cargo",
        "lefthook",
        "cargo-llvm-cov",
        "cargo-deny",
        "gitleaks",
    ] {
        symlink("/usr/bin/false", root.join(tool)).unwrap();
    }
    symlink("/usr/bin/false", root.join("just")).unwrap();
    assert!(call("doctor"));
    assert!(!call("verify"));
    fs::remove_file(root.join("just")).unwrap();
    symlink("/usr/bin/true", root.join("just")).unwrap();
    assert!(call("verify"));
    fs::write(root.join("AGENTS.md"), "").unwrap();
    assert!(!call("check"));
}

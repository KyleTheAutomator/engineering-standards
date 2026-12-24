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
    write_ci(dir.path());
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

#[test]
fn baseline_requires_real_ci_and_checks_consumer_pins() {
    let dir = fixture();
    let root = dir.path();
    cli(root, "init --language rust --project cli", true);
    fs::remove_file(root.join(".github/workflows/ci.yml")).unwrap();
    cli(root, "check", false);
    write_ci(root);
    let path = root.join(".github/workflows/ci.yml");
    let yaml = fs::read_to_string(&path).unwrap();
    for bad in [
        yaml.replace(TOOLING, "main"),
        yaml.replacen(TOOLING, &"a".repeat(40), 1),
        yaml.replace("pull_request:", "issues:"),
    ] {
        fs::write(&path, bad).unwrap();
        cli(root, "check", false);
    }
}

const TOOLING: &str = "1d3a1edd57fd0a75f68ae173282a39df5525c87a";

fn write_ci(root: &Path) {
    fs::create_dir_all(root.join(".github/workflows")).unwrap();
    let yaml=include_str!("../.github/workflows/ci.yml").replace("./.github/workflows/rust-ci.yml",
        &format!("KyleTheAutomator/engineering-standards/.github/workflows/rust-ci.yml@{TOOLING}\n    with:\n      tooling-revision: {TOOLING}"));
    fs::write(root.join(".github/workflows/ci.yml"), yaml).unwrap();
}

#[test]
fn upgrades_legacy_pin_and_preserves_local_sections() {
    let temp = fixture();
    let root = temp.path();
    cli(root, "init --language rust --project cli", true);
    let pin = root.join("standards.toml");
    let contents = fs::read_to_string(&pin).unwrap();
    let old = contents
        .split_once("platform = ")
        .unwrap()
        .0
        .replace("0.1.0", "0.0.9");
    fs::write(&pin, &old).unwrap();
    let custom = "\n# Project recipes\nlocal:\n    echo local\n";
    fs::write(
        root.join("Justfile"),
        format!(
            "{}{custom}",
            include_str!("../templates/baseline/1d3a1ed/Justfile")
        ),
    )
    .unwrap();
    let preview = cli(root, "diff", true);
    assert!(preview.contains("-version = \"0.0.9\"") && preview.contains("+version = \"0.1.0\""));
    assert!(!preview.contains("echo local"));
    assert_eq!(fs::read_to_string(&pin).unwrap(), old);
    cli(root, "update", true);
    assert_eq!(
        fs::read_to_string(root.join("Justfile")).unwrap(),
        format!("{}{custom}", include_str!("../templates/rust/Justfile"))
    );
    assert_eq!(fs::read_to_string(&pin).unwrap(), contents);
    assert!(cli(root, "update", true).contains("No changes"));
    cli(root, "check", true);
}

#[test]
fn completes_an_interrupted_upgrade_and_refuses_unknown_migrations() {
    let temp = fixture();
    let root = temp.path();
    cli(root, "init --language rust --project cli", true);
    let pin = root.join("standards.toml");
    let current = fs::read_to_string(&pin).unwrap();
    fs::write(&pin, current.replace("0.1.0", "0.0.9")).unwrap();
    // Simulate a stop after installing some but not all target files.
    fs::remove_file(root.join("bootstrap.sh")).unwrap();
    fs::write(root.join("lefthook.yml"), "local").unwrap();
    cli(root, "update", false);
    assert!(!root.join("bootstrap.sh").exists());
    fs::write(
        root.join("lefthook.yml"),
        include_str!("../templates/rust/lefthook.yml"),
    )
    .unwrap();
    cli(root, "update", true);
    cli(root, "check", true);
    for bad in [
        current.replace("0.1.0", "1.2.0"),
        current.replace("linux-x86_64", "other"),
        current.replace("Justfile", "README.md"),
        current.replace("pinned", "unknown"),
        current.clone() + "unknown = true\n",
    ] {
        fs::write(&pin, &bad).unwrap();
        cli(root, "update", false);
        assert_eq!(fs::read_to_string(&pin).unwrap(), bad);
    }
    fs::write(&pin, current).unwrap();
    cli(root, "migrate --language rust --project web", false);
    cli(root, "init --language rust --project cli", true);
}

#[test]
fn component_profiles_are_additive_and_confined() {
    let temp = fixture();
    let root = temp.path();
    cli(root, "init --language rust --project cli", true);
    let pin = root.join("standards.toml");
    let base = fs::read_to_string(&pin).unwrap();
    fs::create_dir(root.join("child")).unwrap();
    symlink("child", root.join("link")).unwrap();
    let declaration = "\n[[components]]\npath = 'child'\nproject = 'desktop'\n";
    fs::write(&pin, base.clone() + declaration).unwrap();
    let msg = cli(root, "check", true);
    assert!(msg.contains("cli") && msg.contains("desktop") && msg.contains("Partial"));
    for bad in [
        declaration.replace("child", "link"),
        declaration.replace("child", ".."),
        declaration.replace("desktop", "mcp-server"),
        declaration.repeat(2),
    ] {
        fs::write(&pin, base.clone() + &bad).unwrap();
        cli(root, "check", false);
    }
    fs::write(&pin, base).unwrap();
    fs::remove_file(root.join("bootstrap.sh")).unwrap();
    cli(root, "check", false);
}

#[test]
fn source_workflow_must_match_the_reviewed_definitions() {
    let temp = fixture();
    let root = temp.path();
    fs::write(
        root.join("standards.toml"),
        include_str!("../standards.toml"),
    )
    .unwrap();
    cli(root, "update", true);
    cli(root, "check", false);
    fs::write(
        root.join(".github/workflows/ci.yml"),
        include_str!("../.github/workflows/ci.yml"),
    )
    .unwrap();
    fs::write(
        root.join(".github/workflows/rust-ci.yml"),
        include_str!("../.github/workflows/rust-ci.yml"),
    )
    .unwrap();
    cli(root, "check", true);
}

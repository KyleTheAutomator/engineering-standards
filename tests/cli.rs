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
fn rejects_duplicate_policy_pins_before_updating() {
    let dir = fixture();
    let root = dir.path();
    cli(root, "init --language rust --project cli", true);
    let path = root.join("standards.toml");
    let mut manifest = fs::read_to_string(&path).unwrap();
    manifest.push_str("\npolicy_revision = '0000000000000000000000000000000000000000'\n");
    fs::write(&path, &manifest).unwrap();
    fs::remove_file(root.join(".editorconfig")).unwrap();
    assert!(cli(root, "update", false).contains("Invalid standards.toml"));
    assert_eq!(fs::read_to_string(path).unwrap(), manifest);
    assert!(!root.join(".editorconfig").exists());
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
    let expected = format!("standards {}", env!("CARGO_PKG_VERSION"));
    assert_eq!(cli(root, "version", true).trim(), expected);
    assert_eq!(cli(root, "--version", true).trim(), expected);
    let msg = cli(root, "version --json", true);
    assert_eq!(
        serde_json::from_str::<serde_json::Value>(&msg).unwrap(),
        serde_json::json!({"ok": true, "message": expected})
    );
}

#[test]
fn tooling_patch_preserves_the_signed_pilot_policy() {
    let dir = fixture();
    let root = dir.path();
    cli(root, "init --language rust --project cli", true);
    let pin = root.join("standards.toml");
    let original = fs::read_to_string(&pin).unwrap();
    assert!(original.starts_with(concat!(
        "version = \"0.1.0\"\n",
        "policy_revision = \"098f4b35184d3ac8c69c826fa348efcab6e0597a\"\n"
    )));
    assert!(cli(root, "check", true).contains("policy 0.1.0"));
    assert!(cli(root, "update --dry-run", true).contains("No changes"));
    assert!(cli(root, "update", true).contains("No changes"));
    assert_eq!(fs::read_to_string(pin).unwrap(), original);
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
        "bats",
        "shellcheck",
        "yamllint",
        "uv",
        "shfmt",
        "typos",
        "lychee",
        "actionlint",
        "node",
        "gitleaks",
    ] {
        symlink("/usr/bin/false", root.join(tool)).unwrap();
    }
    symlink("/usr/bin/false", root.join("just")).unwrap();
    assert!(!call("doctor"));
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

fn executable(path: &Path, body: &str) {
    use std::os::unix::fs::PermissionsExt;
    fs::write(path, format!("#!/bin/sh\n{body}\n")).unwrap();
    fs::set_permissions(path, fs::Permissions::from_mode(0o700)).unwrap();
}

#[test]
fn trusted_probes_check_versions_and_reject_failed_tools() {
    let dir = fixture();
    let root = dir.path();
    cli(root, "init --language rust --project cli", true);
    let doctor = || {
        Command::new(env!("CARGO_BIN_EXE_standards"))
            .current_dir(root)
            .args(["doctor", "--trusted"])
            .env("PATH", root)
            .env("LLVM_COV", root.join("llvm-cov"))
            .env("LLVM_PROFDATA", root.join("llvm-profdata"))
            .output()
            .unwrap()
    };
    assert!(!doctor().status.success());
    executable(&root.join("cargo"), "echo 1.98.0");
    assert!(String::from_utf8_lossy(&doctor().stderr).contains("TOOL-002"));
    for (name, version) in [
        ("cargo", "1.99.0"),
        ("rustc", "1.99.0"),
        ("lefthook", "2.3.3"),
        ("just", "1.60.0"),
        ("cargo-audit", "0.23.0"),
        ("cargo-llvm-cov", "0.9.4"),
        ("cargo-deny", "0.22.3"),
        ("bats", "1.14.0"),
        ("shellcheck", "0.12.0"),
        ("yamllint", "1.38.0"),
        ("uv", "0.14.0"),
        ("shfmt", "v3.15.0"),
        ("typos", "1.53.0"),
        ("lychee", "0.24.2"),
        ("actionlint", "1.7.12"),
        ("node", "v24.24.0"),
        ("gitleaks", "8.30.1"),
    ] {
        executable(&root.join(name), &format!("echo {version}"));
    }
    assert!(String::from_utf8_lossy(&doctor().stderr).contains("TOOL-003"));
    for name in ["llvm-cov", "llvm-profdata"] {
        executable(&root.join(name), "echo LLVM-rust-1.99.0");
    }
    assert!(doctor().status.success());
}

#[test]
fn verification_is_bounded_and_json_omits_child_diagnostics() {
    let dir = fixture();
    let root = dir.path();
    cli(root, "init --language rust --project cli", true);
    let verify = |limit: &str| {
        Command::new(env!("CARGO_BIN_EXE_standards"))
            .current_dir(root)
            .args(["verify", "--json"])
            .env("PATH", root)
            .env("STANDARDS_VERIFY_SECONDS", limit)
            .output()
            .unwrap()
    };
    let just = root.join("just");
    executable(&just, "echo PRIVATE_MARKER >&2; exit 1");
    assert!(!verify("0").status.success());
    let error = verify("5");
    assert!(error.stderr.is_empty());
    let result = serde_json::from_slice::<serde_json::Value>(&error.stdout).unwrap();
    assert_eq!(result["ok"], false);
    assert!(!result.to_string().contains("PRIVATE_MARKER"));
    executable(&just, "echo $$ > child.pid; exec /bin/sleep 30");
    assert_eq!(verify("1").status.code(), Some(124));
    let pid = fs::read_to_string(root.join("child.pid")).unwrap();
    let state = fs::read_to_string(format!("/proc/{}/status", pid.trim()));
    assert_eq!(state.unwrap_err().kind(), std::io::ErrorKind::NotFound);
}

#[test]
fn inspection_does_not_execute_path_tools() {
    let dir = fixture();
    let root = dir.path();
    cli(root, "init --language rust --project cli", true);
    for name in [
        "cargo",
        "rustc",
        "just",
        "lefthook",
        "cargo-llvm-cov",
        "cargo-audit",
        "cargo-deny",
        "bats",
        "shellcheck",
        "yamllint",
        "uv",
        "shfmt",
        "typos",
        "lychee",
        "actionlint",
        "node",
        "gitleaks",
    ] {
        executable(&root.join(name), "echo invoked > unexpected");
    }
    let inspect = || {
        Command::new(env!("CARGO_BIN_EXE_standards"))
            .current_dir(root)
            .arg("doctor")
            .env("PATH", root)
            .output()
            .unwrap()
    };
    assert!(inspect().status.success());
    assert!(!root.join("unexpected").exists());
    fs::remove_file(root.join("cargo")).unwrap();
    fs::write(root.join("cargo"), "not executable").unwrap();
    assert!(!inspect().status.success());
}

#[test]
fn cancelling_verification_stops_the_child() {
    let dir = fixture();
    let root = dir.path();
    cli(root, "init --language rust --project cli", true);
    executable(
        &root.join("just"),
        "trap '/bin/sleep 0.05; echo stopped > acknowledged; exit 42' TERM\necho $$ > ready\n/bin/sleep 30",
    );
    let mut child = Command::new(env!("CARGO_BIN_EXE_standards"))
        .current_dir(root)
        .arg("verify")
        .env("PATH", root)
        .env("STANDARDS_VERIFY_SECONDS", "5")
        .spawn()
        .unwrap();
    let deadline = std::time::Instant::now() + std::time::Duration::from_secs(3);
    while !root.join("ready").exists() && std::time::Instant::now() < deadline {
        std::thread::sleep(std::time::Duration::from_millis(10));
    }
    assert!(
        Command::new("/bin/kill")
            .args(["-TERM", &child.id().to_string()])
            .status()
            .unwrap()
            .success()
    );
    assert!(!child.wait().unwrap().success());
    assert_eq!(
        fs::read_to_string(root.join("acknowledged"))
            .unwrap()
            .trim(),
        "stopped"
    );
    let pid = fs::read_to_string(root.join("ready")).unwrap();
    let state = fs::read_to_string(format!("/proc/{}/status", pid.trim()));
    assert_eq!(state.unwrap_err().kind(), std::io::ErrorKind::NotFound);
}

#[test]
fn upgrades_reviewed_profiles_without_replacing_project_recipes() {
    const TAIL: &str = "\n# Project recipes\ncustom:\n    echo local\n";
    let bootstrap = include_str!("../templates/baseline/b54e88c/bootstrap.sh");
    for (mode, old, target) in [
        (
            "pinned",
            include_str!("../templates/baseline/b54e88c/Justfile"),
            include_str!("../templates/rust/Justfile"),
        ),
        (
            "source",
            include_str!("../templates/baseline/04535ad/Justfile.source"),
            include_str!("../Justfile"),
        ),
        (
            "source",
            include_str!("../templates/baseline/252019b/Justfile.source"),
            include_str!("../Justfile"),
        ),
        (
            "source",
            include_str!("../templates/baseline/b54e88c/Justfile.source"),
            include_str!("../Justfile"),
        ),
    ] {
        let temp = fixture();
        let root = temp.path();
        let manifest = include_str!("../standards.toml")
            .replace("workflow = \"source\"", &format!("workflow = \"{mode}\""));
        fs::write(root.join("standards.toml"), manifest).unwrap();
        let script = root.join("bootstrap.sh");
        let recipes = root.join("Justfile");
        fs::write(&script, bootstrap).unwrap();
        fs::write(&recipes, format!("{old}{TAIL}")).unwrap();
        let preview = cli(root, "update --dry-run", true);
        assert_eq!(preview.contains("Would update Justfile"), old != target);
        assert_eq!(
            preview.contains("Would update bootstrap.sh"),
            bootstrap != include_str!("../templates/rust/bootstrap.sh")
        );
        assert!(!preview.contains("echo local"));
        assert_eq!(
            fs::read_to_string(&recipes).unwrap(),
            format!("{old}{TAIL}")
        );
        assert_eq!(fs::read_to_string(&script).unwrap(), bootstrap);
        cli(root, "update", true);
        assert_eq!(
            fs::read_to_string(&recipes).unwrap(),
            format!("{target}{TAIL}")
        );
        assert_eq!(
            fs::read_to_string(&script).unwrap(),
            include_str!("../templates/rust/bootstrap.sh")
        );
        assert!(cli(root, "diff", true).contains("No changes"));
    }
}

#[test]
fn locally_edited_prefix_blocks_all_pending_upgrades() {
    let temp = fixture();
    let root = temp.path();
    cli(root, "init --language rust --project cli", true);
    let bootstrap = include_str!("../templates/baseline/b54e88c/bootstrap.sh");
    let managed = include_str!("../templates/baseline/b54e88c/Justfile");
    let customized = format!("{managed}# changed locally\n\n# Project recipes\n");
    fs::write(root.join("bootstrap.sh"), bootstrap).unwrap();
    fs::write(root.join("Justfile"), &customized).unwrap();
    assert!(cli(root, "update", false).contains("Conflict"));
    assert_eq!(
        fs::read_to_string(root.join("Justfile")).unwrap(),
        customized
    );
    assert_eq!(
        fs::read_to_string(root.join("bootstrap.sh")).unwrap(),
        bootstrap
    );
}

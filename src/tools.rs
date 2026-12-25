//! Run version probes only on explicit request. Offline policy inspection never runs tools.
use crate::Result;
use std::{
    env, fs,
    io::Read,
    os::unix::process::CommandExt,
    path::Path,
    process::{Command, Stdio},
};

pub(super) const TIMEOUT: &str = "/usr/bin/timeout";

fn probe(tool: &str, args: &[&str]) -> Result<String> {
    let mut cmd = Command::new(TIMEOUT);
    let mut child = cmd
        .args(["-k", "1", "5", tool])
        .args(args)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .map_err(|_| "TOOL-001: cannot launch timeout")?;
    let mut out = String::new();
    let read = child
        .stdout
        .take()
        .is_some_and(|pipe| pipe.take(8193).read_to_string(&mut out).is_ok());
    if !child.wait().is_ok_and(|s| s.success()) || !read || out.len() > 8192 {
        return Err("TOOL-001: tool missing, failed or exceeded probe budget".into());
    }
    Ok(out)
}

fn version(tool: &str, args: &[&str], expected: &str) -> Result<()> {
    let report =
        probe(tool, args).map_err(|_| format!("TOOL-001: check installation of {tool}"))?;
    if !report.split_whitespace().any(|field| field == expected) {
        return Err(format!("TOOL-002: expected {tool} {expected}"));
    }
    Ok(())
}

pub(super) fn doctor() -> Result<String> {
    let baseline = crate::check()?;
    for (tool, expected) in [
        ("cargo", "1.99.0"),
        ("rustc", "1.99.0"),
        ("just", "1.60.0"),
        ("lefthook", "2.3.3"),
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
        ("cargo-deny", "0.22.3"),
    ] {
        version(tool, &["--version"], expected)?;
    }
    version("cargo-llvm-cov", &["llvm-cov", "--version"], "0.9.4")?;
    version("cargo-audit", &["audit", "--version"], "0.23.0")?;
    let libdir = probe("rustc", &["--print", "target-libdir"])?;
    for (key, name) in [("LLVM_COV", "llvm-cov"), ("LLVM_PROFDATA", "llvm-profdata")] {
        let path = env::var_os(key)
            .map(std::path::PathBuf::from)
            .unwrap_or_else(|| Path::new(libdir.trim()).join("../bin").join(name));
        if !fs::metadata(&path).is_ok_and(|m| m.is_file())
            || !probe(path.to_str().unwrap_or_default(), &["--version"])
                .is_ok_and(|output| output.contains("rust-1.99.0"))
        {
            return Err(format!(
                "TOOL-003: install matching {name} from llvm-tools-preview"
            ));
        }
    }
    Ok(baseline)
}

// Replace this process with the supervisor so SIGINT and SIGTERM reach the entire job.
pub(super) fn supervise(json: bool, supervisor: &str) -> Result<String> {
    let seconds = env::var("STANDARDS_VERIFY_SECONDS").unwrap_or_else(|_| "900".into());
    if !seconds.parse::<u16>().is_ok_and(|n| (1..=900).contains(&n)) {
        return Err("VERIFY-001: deadline must be 1 to 900 seconds".into());
    }
    let mut cmd = Command::new(supervisor);
    cmd.args(["-k", "5", &seconds])
        .arg(env::current_exe().map_err(|_| "VERIFY-001: no executable")?)
        .arg("--supervised-check");
    if json {
        cmd.arg("--json");
    }
    Err(format!(
        "VERIFY-001: supervisor unavailable ({})",
        cmd.exec().kind()
    ))
}

pub(super) fn verify(json: bool) -> Result<String> {
    let message = crate::check()?;
    // timeout signals the whole group. Keep this immediate child alive until
    // Just has finished its cleanup so timeout can enforce the kill grace period.
    use signal_hook::{
        consts::{SIGINT, SIGTERM},
        flag,
    };
    use std::sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
    };
    let cancelled = Arc::new(AtomicBool::new(false));
    for signal in [SIGINT, SIGTERM] {
        flag::register(signal, Arc::clone(&cancelled))
            .map_err(|_| "VERIFY-001: signal registration failed")?;
    }
    let mut child = Command::new("just");
    child.arg("check").stdin(Stdio::null());
    if json {
        child.stdout(Stdio::null()).stderr(Stdio::null());
    } else {
        child.stdout(Stdio::from(std::io::stderr()));
    }
    if !child.status().is_ok_and(|s| s.success()) || cancelled.load(Ordering::Relaxed) {
        return Err("VERIFY-002: just check failed".into());
    }
    Ok(message)
}

#[cfg(test)]
#[test]
fn unavailable_supervisor_does_not_fall_back_to_unbounded_execution() {
    assert!(
        supervise(true, "/dev/null/unavailable")
            .unwrap_err()
            .contains("VERIFY-001")
    );
}

pub(super) fn inspect() -> Result<String> {
    use std::os::unix::fs::PermissionsExt;
    let directories = env::var_os("PATH").unwrap_or_default();
    for tool in [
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
        let present = env::split_paths(&directories).any(|path| {
            path.join(tool)
                .metadata()
                .is_ok_and(|m| m.is_file() && m.permissions().mode() & 0o111 != 0)
        });
        if !present {
            return Err(format!("TOOL-001: missing or non-executable {tool}"));
        }
    }
    Ok(format!(
        "{} PATH inspection only. Run doctor --trusted for versions and LLVM.",
        crate::check()?
    ))
}

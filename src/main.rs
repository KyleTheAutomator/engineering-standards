//! Offline project policy inspection and conservative Rust template installation.
#![forbid(unsafe_code)]

mod exceptions;
mod profile;
use profile::sync;
use std::{env, fs, process::ExitCode};

const VERSION: &str = env!("CARGO_PKG_VERSION");
const USAGE: &str = "standards <init|migrate|update|check|verify|diff|status|doctor|exceptions|explain ID|version> [--project cli|mcp-server|desktop|library|web|service] [--language rust] [--dry-run] [--json]";

type Result<T> = std::result::Result<T, String>;

fn read(path: &str) -> Result<String> {
    if !fs::symlink_metadata(path).is_ok_and(|m| m.is_file() && m.len() < 1_048_576) {
        return Err(format!("Missing, oversized or non-regular file: {path}"));
    }
    fs::read_to_string(path).map_err(|_| format!("Cannot read {path}"))
}

fn check() -> Result<String> {
    exceptions::check()?;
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
    profile::inspect()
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
        ["exceptions"] => exceptions::check(),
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

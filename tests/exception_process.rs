use std::{fs, process::Command};

#[test]
fn unavailable_project_directory_cannot_verify_exceptions() {
    let temp = tempfile::tempdir().unwrap();
    let root = temp.path().join("removed");
    fs::create_dir(&root).unwrap();
    // Exercise getcwd failure in a child only. No test process shares its working directory.
    let result = Command::new("/bin/sh")
        .args([
            "-ec",
            r#"cd "$1"; rmdir "$1"; exec "$2" exceptions"#,
            "check",
        ])
        .arg(root)
        .arg(env!("CARGO_BIN_EXE_standards"))
        .output()
        .unwrap();
    assert!(!result.status.success());
    assert!(String::from_utf8_lossy(&result.stderr).contains("CORE-004"));
}

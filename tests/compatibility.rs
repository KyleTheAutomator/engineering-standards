use std::fs;

#[test]
fn local_toolchain_matches_the_verification_workflow() {
    let file = fs::read_to_string("rust-toolchain.toml").unwrap();
    let pin: toml::Table = toml::from_str(&file).unwrap();
    let compiler = &pin["toolchain"];
    let channel = compiler["channel"].as_str().unwrap();
    assert_eq!(channel, "1.99.0");
    let components = compiler["components"].as_array().unwrap();
    for name in ["rustfmt", "clippy", "llvm-tools-preview"] {
        assert!(components.iter().any(|v| v.as_str() == Some(name)));
    }
    let workflow = include_str!("../.github/workflows/rust-ci.yml");
    assert!(workflow.contains(&format!("RUSTUP_TOOLCHAIN: '{channel}'")));
    assert_eq!(env!("CARGO_PKG_RUST_VERSION"), "1.85.0");
}

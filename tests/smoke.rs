#![cfg(unix)]

use std::{path::PathBuf, process::Command};

#[test]
fn smoke_script_runs_sync_then_dry_run_apply() {
    let script = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("scripts")
        .join("smoke.py");
    let out = Command::new("python3")
        .arg(script)
        .arg(env!("CARGO_BIN_EXE_ghvfs"))
        .output()
        .expect("spawn python3");
    let text = format!(
        "{}{}",
        String::from_utf8_lossy(&out.stdout),
        String::from_utf8_lossy(&out.stderr)
    );
    assert!(out.status.success(), "smoke script failed:\n{text}");
    assert!(
        text.contains("synced 1 issues, 1 prs, 0 discussions"),
        "{text}"
    );
    assert!(text.contains("apply: 0 changed"), "{text}");
}

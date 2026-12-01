//! Unit S2 (the lead's ruling, 24 Nov 2026), S2.8 test 4: the engine, opened on a temporary folder the way the app opens it
//! (`open_production(_, rig = true)`), writes one line in core.log for one slow store write:
//! `<time> slow: kind=write at=<file>:<line> wait_ms=<n> run_ms=<n>`, and nothing of what the write's closure used.
//! Made-up data only; nothing reaches the network (no account is added).
use contracts::constants::OPERATION_MS;
use engine::RustCore;

/// Made-up text the slow write's closure hands to SQLite; core.log must hold none of it.
const MADE_UP: &str = "made-up-subject-zq7 someone@example.invalid";
const MADE_UP_SQL: &str = "SELECT ?1 AS made_up_column_zq7";
const THIS_FILE: &str = "engine_slow_ops.rs";

/// `^[0-9]+ slow: kind=write at=[A-Za-z0-9_./-]+:[0-9]+ wait_ms=[0-9]+ run_ms=[0-9]+ main=[01]$`, by hand (no regex crate here); the
/// fourth part ` main=<0|1>` is unit S5.1's (the calling thread was the process's main thread).
/// `log_line` (engine/src/log.rs) writes `<epoch ms> <line>`.
fn matches_write_line(line: &str) -> bool {
    let digits = |s: &str| !s.is_empty() && s.bytes().all(|b| b.is_ascii_digit());
    let Some((time, rest)) = line.split_once(' ') else {
        return false;
    };
    let Some(rest) = rest.strip_prefix("slow: kind=write at=") else {
        return false;
    };
    let parts: Vec<&str> = rest.split(' ').collect();
    let [at, wait, run, main] = parts.as_slice() else {
        return false;
    };
    let main_ok = *main == "main=0" || *main == "main=1";
    let Some((file, at_line)) = at.rsplit_once(':') else {
        return false;
    };
    let file_ok = !file.is_empty()
        && file
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b"_./-".contains(&b));
    let wait_ok = wait.strip_prefix("wait_ms=").is_some_and(digits);
    let run_ok = run.strip_prefix("run_ms=").is_some_and(digits);
    digits(time) && file_ok && digits(at_line) && wait_ok && run_ok && main_ok
}

/// `^[0-9]+ slow: (kind=(read|write) at=... wait_ms=[0-9]+ run_ms=[0-9]+ main=[01]|suppressed=[0-9]+)$`: any line the hook may write.
fn is_slow_grammar(line: &str) -> bool {
    let read_as_write = line.replacen(" slow: kind=read ", " slow: kind=write ", 1);
    let suppressed = line
        .split_once(' ')
        .and_then(|(t, r)| r.strip_prefix("slow: suppressed=").map(|n| (t, n)))
        .is_some_and(|(t, n)| {
            [t, n]
                .iter()
                .all(|s| !s.is_empty() && s.bytes().all(|b| b.is_ascii_digit()))
        });
    matches_write_line(&read_as_write) || suppressed
}

#[test]
fn the_grammar_check_itself_takes_the_ruled_line_and_refuses_others() {
    assert!(matches_write_line(
        "1764000000000 slow: kind=write at=lib.rs:142 wait_ms=0 run_ms=80 main=0"
    ));
    assert!(matches_write_line(
        "1764000000000 slow: kind=write at=lib.rs:142 wait_ms=0 run_ms=80 main=1"
    ));
    assert!(!matches_write_line(
        "1764000000000 slow: kind=write at=lib.rs:142 wait_ms=0 run_ms=80"
    ));
    assert!(!matches_write_line(
        "1764000000000 slow: kind=write at=lib.rs:142 wait_ms=0 run_ms=80 main=2"
    ));
    assert!(!matches_write_line(
        "1764000000000 slow: kind=write at=lib.rs:142 wait_ms=0 run_ms=80 main=0 sql=x"
    ));
    assert!(!matches_write_line(
        "1764000000000 slow: kind=read at=lib.rs:142 wait_ms=0 run_ms=80 main=0"
    ));
    assert!(!matches_write_line(
        "slow: kind=write at=lib.rs:142 wait_ms=0 run_ms=80 main=0"
    ));
    assert!(!matches_write_line(
        "1764000000000 slow: kind=write at=a b.rs:142 wait_ms=0 run_ms=80 main=0"
    ));
    assert!(is_slow_grammar("1764000000000 slow: suppressed=5"));
    assert!(is_slow_grammar(
        "1764000000000 slow: kind=read at=read.rs:9 wait_ms=51 run_ms=0 main=1"
    ));
    assert!(!is_slow_grammar("1764000000000 slow: suppressed=five"));
}

#[test]
fn one_slow_write_gives_exactly_one_slow_line_in_core_log_with_nothing_of_its_closure() {
    let dir = tempfile::tempdir().unwrap();
    let core =
        RustCore::open_production(dir.path().to_str().unwrap(), true).expect("the rig core opens");
    let store = core.store();
    let job = |ctx: &mut store::WriteCtx<'_>| -> Result<String, store::StoreError> {
        let echoed: String = ctx.tx.query_row(MADE_UP_SQL, [MADE_UP], |r| r.get(0))?;
        std::thread::sleep(std::time::Duration::from_millis(OPERATION_MS + 30));
        Ok(echoed)
    };
    let (here, echoed) = (line!(), store.write(job));
    assert_eq!(
        echoed.unwrap(),
        MADE_UP,
        "a timed write returns what its closure returns"
    );
    // the writer runs one job at a time: once this fast write returned, the slow one has reported
    store.write(|_ctx| Ok(())).unwrap();
    let text = std::fs::read_to_string(dir.path().join("core.log")).unwrap_or_default();
    let ours: Vec<&str> = text
        .lines()
        .filter(|l| matches_write_line(l) && l.contains(&format!(" at={THIS_FILE}:")))
        .collect();
    assert_eq!(
        ours.len(),
        1,
        "exactly one slow line for the slow write:\n{text}"
    );
    assert!(
        ours[0].contains(&format!(" at={THIS_FILE}:{here} ")),
        "at= names this test's call site (line {here}): {}",
        ours[0]
    );
    let run_ms: u64 = ours[0].rsplit_once("run_ms=").unwrap().1.split(' ').next().unwrap().parse().unwrap();   // unit S5 round 1, the lead's line: ` main=<0|1>` follows run_ms now
    assert!(
        run_ms >= OPERATION_MS,
        "the slow write reaches the log by its run: {}",
        ours[0]
    );
    for l in text.lines().filter(|l| l.contains(" slow:")) {
        assert!(
            is_slow_grammar(l),
            "every slow line keeps the ruled grammar: {l}"
        );
    }
    for needle in [
        MADE_UP,
        "made-up-subject-zq7",
        "example.invalid",
        "SELECT",
        "made_up_column_zq7",
        "?1",
    ] {
        assert!(!text.contains(needle), "core.log holds {needle:?}:\n{text}");
    }
    drop(store);
    drop(core);
}

//! Unit S4.3 (the lead's ruling, 24 Nov 2026): the two reads that RAN over the budget on the owner's iPhone (build a75389db7):
//! `prepared_missing` (realcore.rs:596, up to 747 ms) and `account_summaries` (realcore.rs:53, 142 ms). On 100,000 made-up mails
//! (_captures/reader-wait/plans-base-body4k-allprep.txt) each reads every mail row of its folder from the mail table itself: the
//! mail's columns these statements test (`body_text IS NOT NULL`, `read`, `archived`, `muted`) sit in the row after the body, so
//! each row of the folder costs the row and its body's pages. Ruling S4.5 test 3: one plan test per repaired statement, red on the
//! base by its plan's own words ("USING INDEX message_by_folder"), green when the plan reads only an index ("USING COVERING INDEX").
//! The answers on made-up data are the same before and after (these two tests pass on the base too).
//! Correction in the code commit: `prepared_missing` is keyed (NOT EXISTS on the record's key, OR the time-limit index), since the index
//! alone left the read of every engine record's text; the plan test names all three searches and a test compares the old statement's
//! answers with the new one's.
//! Made-up data only: no real address, no mail text.
mod common;
use common::TempDb;
use rusqlite::{params, Connection, OpenFlags};
use store::Store;

/// `prepared_missing`'s statement at a75389db7, word for word: the reference the keyed form's answers must equal.
const PREPARED_MISSING_BEFORE: &str = "SELECT m.remote_id, m.id FROM message m LEFT JOIN message_prepared p ON p.message_id = m.id \
     WHERE m.account_id = ?1 AND m.folder = ?2 AND m.remote_id IS NOT NULL AND (m.body_text IS NOT NULL OR m.body_html IS NOT NULL) \
       AND (p.message_id IS NULL OR instr(p.prepared, 'time limit reached') > 0) \
     ORDER BY m.received_at_ms DESC, m.id LIMIT ?3";

/// `prepared_missing`'s statement, word for word (realcore.rs); `the_statements_here_are_the_code_s` checks it is still there.
/// Correction in the code commit (unit S4.3): the index alone left the read of every record's text (made-up data, 2 KiB records:
/// 290 ms before, 278 ms with the index alone, 15 ms keyed; _captures/reader-wait/try-p-keyed-2k.txt), so the statement is keyed.
const PREPARED_MISSING: &str = "SELECT m.remote_id, m.id FROM message m \
     WHERE m.account_id = ?1 AND m.folder = ?2 AND m.remote_id IS NOT NULL AND (m.body_text IS NOT NULL OR m.body_html IS NOT NULL) \
       AND (NOT EXISTS (SELECT 1 FROM message_prepared p WHERE p.message_id = m.id) \
            OR EXISTS (SELECT 1 FROM message_prepared t INDEXED BY message_prepared_time_limit \
                       WHERE t.message_id = m.id AND instr(t.prepared, 'time limit reached') > 0)) \
     ORDER BY m.received_at_ms DESC, m.id LIMIT ?3";

/// read.rs `VISIBLE`, word for word.
const VISIBLE: &str = "m.folder = 'INBOX' AND m.archived = 0 AND m.muted = 0 AND NOT EXISTS (SELECT 1 FROM snooze s WHERE s.message_id = m.id)";

/// `account_summaries`'s statement (realcore.rs), with `VISIBLE` written in.
fn account_summaries_sql() -> String {
    format!(
        "SELECT a.id, a.display_name, a.address, a.provider, a.colour, a.icon_id, a.group_name, a.paused, \
                (SELECT count(*) FROM message m WHERE m.account_id = a.id AND m.read = 0 AND {}), \
                (SELECT f.local_path FROM account_icon_file f WHERE f.account_id = a.id) \
         FROM account a ORDER BY a.sort_order, a.id",
        VISIBLE
    )
}

#[test]
fn the_statements_here_are_the_code_s() {
    let realcore = include_str!("../src/realcore.rs");
    for part in [
        "\"SELECT m.remote_id, m.id FROM message m \\",
        "WHERE m.account_id = ?1 AND m.folder = ?2 AND m.remote_id IS NOT NULL AND (m.body_text IS NOT NULL OR m.body_html IS NOT NULL) \\",
        "AND (NOT EXISTS (SELECT 1 FROM message_prepared p WHERE p.message_id = m.id) \\",
        "OR EXISTS (SELECT 1 FROM message_prepared t INDEXED BY message_prepared_time_limit \\",
        "WHERE t.message_id = m.id AND instr(t.prepared, 'time limit reached') > 0)) \\",
        "ORDER BY m.received_at_ms DESC, m.id LIMIT ?3\")?;",
        "\"SELECT a.id, a.display_name, a.address, a.provider, a.colour, a.icon_id, a.group_name, a.paused, \\",
        "(SELECT count(*) FROM message m WHERE m.account_id = a.id AND m.read = 0 AND {}), \\",
        "(SELECT f.local_path FROM account_icon_file f WHERE f.account_id = a.id) \\",
        "FROM account a ORDER BY a.sort_order, a.id\", crate::read::VISIBLE))?;",
    ] {
        assert!(realcore.contains(part), "realcore.rs no longer holds: {part}");
    }
    let read = include_str!("../src/read.rs");
    assert!(read.contains(&format!("pub(crate) const VISIBLE: &str = \"{VISIBLE}\";")), "read.rs VISIBLE changed");
}

/// Two accounts and made-up mail that covers each test of the two statements (see `expected` in each test).
fn made_up_store(db: &TempDb) -> Store {
    let store = Store::open(&db.0).unwrap();
    store
        .write(|ctx| {
            ctx.tx.execute_batch(
                "INSERT INTO account (id, address, provider, display_name, colour, sort_order, credential_kind, keychain_ref, updated_at_ms) VALUES
                   ('acc-a', 'owner-a@example.test', 'imap', 'A', '#336699', 0, 'manual', 'svc' || char(31) || 'acc-a', 0),
                   ('acc-b', 'owner-b@example.test', 'imap', 'B', '#996633', 1, 'manual', 'svc' || char(31) || 'acc-b', 0);
                 INSERT INTO thread (id, account_id, subject, participants_json, last_message_at_ms) VALUES ('t1', 'acc-a', 'T', '[]', 0);",
            )?;
            // (id, account, folder, uid, body_text, body_html, received, read, archived, muted)
            let rows: [(&str, &str, &str, Option<&str>, Option<&str>, Option<&str>, i64, i64, i64, i64); 9] = [
                ("p1", "acc-a", "INBOX", Some("101"), Some("made-up text"), None, 1000, 0, 0, 0),
                ("p2", "acc-a", "INBOX", Some("102"), None, Some("<p>made-up</p>"), 2000, 1, 0, 0),
                ("p3", "acc-a", "INBOX", Some("103"), Some("made-up text"), None, 3000, 0, 0, 0),
                ("p4", "acc-a", "INBOX", None, Some("made-up text"), None, 4000, 0, 1, 0),
                ("p5", "acc-a", "INBOX", Some("105"), None, None, 5000, 0, 0, 1),
                ("p6", "acc-a", "INBOX", Some("x9"), Some("made-up text"), None, 2500, 0, 0, 0),
                ("p7", "acc-a", "Sent", Some("107"), Some("made-up text"), None, 6000, 0, 0, 0),
                ("p8", "acc-b", "INBOX", Some("108"), Some("made-up text"), None, 7000, 0, 0, 0),
                ("p9", "acc-a", "INBOX", Some("109"), Some("made-up text"), None, 3000, 0, 0, 0),
            ];
            for (id, acc, folder, uid, text, html, at, read, archived, muted) in rows {
                ctx.tx.execute(
                    "INSERT INTO message (id, thread_id, account_id, remote_id, sender_name, from_address, to_json, subject, preview, body_text, body_html, \
                       received_at_ms, read, archived, muted, folder) \
                     VALUES (?1, 't1', ?2, ?3, 'S', 'someone@example.test', '[]', 'S', 'P', ?4, ?5, ?6, ?7, ?8, ?9, ?10)",
                    params![id, acc, uid, text, html, at, read, archived, muted, folder],
                )?;
            }
            ctx.tx.execute_batch(
                "INSERT INTO message_prepared (message_id, prepared) VALUES ('p2', '{\"made_up\":1}'), ('p3', '{\"warnings\":[\"time limit reached\"]}');
                 INSERT INTO snooze (message_id, return_at_ms, updated_at_ms) VALUES ('p6', 99999, 0);",
            )?;
            Ok(())
        })
        .unwrap();
    assert!(store.set_account_uploaded_icon("acc-b", "icon.png", "image/png", 10, "/made-up/icon.png", 0).unwrap());
    store
}

fn plan(path: &std::path::Path, sql: &str, args: &[&dyn rusqlite::ToSql]) -> Vec<String> {
    let c = Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
    let mut st = c.prepare(&format!("EXPLAIN QUERY PLAN {sql}")).unwrap();
    let rows = st.query_map(args, |r| r.get::<_, String>(3)).unwrap();
    rows.map(Result::unwrap).collect()
}

/// Ruling S4.5 test 3, `prepared_missing`: the folder's mails are read from an index that holds every column the statement tests.
#[test]
fn prepared_missing_reads_the_folder_from_a_covering_index() {
    let db = TempDb::new("s4-plan-prepared");
    let _store = made_up_store(&db);
    let lines = plan(&db.0, PREPARED_MISSING, params!["acc-a", "INBOX", 50]);
    println!("prepared_missing plan: {lines:?}");
    assert!(
        lines.iter().any(|l| l.starts_with("SEARCH m USING COVERING INDEX message_bodied (account_id=? AND folder=?)")),
        "the mail rows are read, not only an index: {lines:?}"
    );
    assert!(
        lines.iter().any(|l| l.starts_with("SEARCH p USING COVERING INDEX sqlite_autoindex_message_prepared_1 (message_id=?)")),
        "\"no record\" reads the record's row: {lines:?}"
    );
    assert!(
        lines.iter().any(|l| l.starts_with("SEARCH t USING INDEX message_prepared_time_limit (message_id=?)")),
        "\"stopped by the time limit\" is not read from the time-limit index: {lines:?}"
    );
    assert!(!lines.iter().any(|l| l.starts_with("SCAN")), "{lines:?}");
}

/// S4.3 "with the SAME answers": the keyed statement answers what the statement at a75389db7 answered, on every account, folder and
/// limit of the made-up mail, read on one connection.
#[test]
fn prepared_missing_keyed_answers_what_the_old_statement_answered() {
    let db = TempDb::new("s4-keyed-same");
    let _store = made_up_store(&db);
    let c = Connection::open_with_flags(&db.0, OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
    let rows = |sql: &str, a: &str, f: &str, n: i64| -> Vec<(String, String)> {
        let mut st = c.prepare(sql).unwrap();
        let out = st.query_map(params![a, f, n], |r| Ok((r.get(0)?, r.get(1)?))).unwrap();
        out.map(Result::unwrap).collect()
    };
    let mut compared = 0;
    for a in ["acc-a", "acc-b", "acc-none"] {
        for f in ["INBOX", "Sent", "Archive"] {
            for n in [0, 1, 2, 3, 50] {
                assert_eq!(rows(PREPARED_MISSING, a, f, n), rows(PREPARED_MISSING_BEFORE, a, f, n), "{a} {f} {n}");
                compared += 1;
            }
        }
    }
    assert_eq!(compared, 45);
    assert_eq!(rows(PREPARED_MISSING, "acc-a", "INBOX", 50).len(), 4, "p3, p9, p6, p1: the case is not empty");
}

/// Ruling S4.5 test 3, `account_summaries`: each account's unread count reads an index of the unread visible inbox mail only.
#[test]
fn account_summaries_counts_unread_from_a_covering_index() {
    let db = TempDb::new("s4-plan-summaries");
    let _store = made_up_store(&db);
    let lines = plan(&db.0, &account_summaries_sql(), params![]);
    println!("account_summaries plan: {lines:?}");
    assert!(
        lines.iter().any(|l| l.starts_with("SEARCH m USING COVERING INDEX message_unread_inbox (account_id=?")),
        "the unread count reads the mail rows of the whole inbox: {lines:?}"
    );
    assert!(!lines.iter().any(|l| l.starts_with("SCAN m")), "{lines:?}");
}

/// S4.2 / S4.3 "with the SAME answers": `prepared_missing` on the made-up mail. Expected, by the statement's own terms: acc-a INBOX,
/// a UID, a body (text or html), no record or a record stopped by the time limit, newest first then by id; p6's UID is not a number,
/// so the row is read and dropped (a limit of 3 gives two).
#[test]
fn prepared_missing_answers_are_the_same() {
    let db = TempDb::new("s4-answers-prepared");
    let store = made_up_store(&db);
    let expected = vec![(103u32, "p3".to_string()), (109, "p9".to_string()), (101, "p1".to_string())];
    assert_eq!(store.prepared_missing("acc-a", "INBOX", 50).unwrap(), expected);
    assert_eq!(store.prepared_missing("acc-a", "INBOX", 3).unwrap(), expected[..2].to_vec(), "p6 takes the third place and is dropped");
    assert_eq!(store.prepared_missing("acc-a", "Sent", 50).unwrap(), vec![(107u32, "p7".to_string())]);
    assert_eq!(store.prepared_missing("acc-b", "INBOX", 50).unwrap(), vec![(108u32, "p8".to_string())]);
    assert_eq!(store.prepared_missing("acc-b", "Sent", 50).unwrap(), Vec::<(u32, String)>::new());
}

/// S4.2 / S4.3 "with the SAME answers": `account_summaries` on the made-up mail. Expected unread: acc-a 3 (p1, p3, p9; p2 is read, p4
/// archived, p5 muted, p6 snoozed, p7 in Sent), acc-b 1 (p8); acc-b's uploaded icon file.
#[test]
fn account_summaries_answers_are_the_same() {
    let db = TempDb::new("s4-answers-summaries");
    let store = made_up_store(&db);
    let got: Vec<(String, u32, Option<String>)> =
        store.account_summaries().unwrap().into_iter().map(|a| (a.id, a.unread, a.icon_file)).collect();
    assert_eq!(
        got,
        vec![("acc-a".to_string(), 3, None), ("acc-b".to_string(), 1, Some("/made-up/icon.png".to_string()))]
    );
}

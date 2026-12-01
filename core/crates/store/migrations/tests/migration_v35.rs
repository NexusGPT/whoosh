//! Migration 0035 (unit S4.3, the lead's ruling, 24 Nov 2026): three indexes that let the screen's reads read an index instead of every
//! mail row of a folder: `message_bodied` and `message_prepared_time_limit` (prepared_missing) and `message_unread_inbox`
//! (account_summaries' unread count). Additive: no table, column or row changes; the reversal drops all three. Made-up mail only.
//! Correction in the code commit: the third index (`message_prepared_time_limit`) joined the migration with the keyed statement.
//! MUTANTS: M1 one CREATE INDEX removed          -> a_copy_of_the_version_before_gains_the_indexes_and_keeps_every_row
//!          M2 the reversal's DROP INDEX removed -> the_reversal_gives_back_the_version_before
//!          M3 a partial WHERE dropped            -> each_index_holds_only_the_mail_its_read_needs
use rusqlite::Connection;
use store_migrations::{migrate, revert_to, MIGRATIONS};

fn at(version: usize) -> Connection {
    let c = Connection::open_in_memory().unwrap();
    c.pragma_update(None, "foreign_keys", false).unwrap();
    for (_, sql) in MIGRATIONS.iter().filter(|(v, _)| (*v as usize) <= version) {
        c.execute_batch(sql).unwrap();
    }
    c.pragma_update(None, "user_version", version as i64)
        .unwrap();
    c
}

fn schema(c: &Connection) -> Vec<String> {
    c.prepare("SELECT type || ' ' || name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name")
        .unwrap()
        .query_map([], |r| r.get(0))
        .unwrap()
        .map(Result::unwrap)
        .collect()
}

fn mail(c: &Connection) -> Vec<String> {
    c.prepare("SELECT id || '|' || coalesce(remote_id, '-') || '|' || read || '|' || folder FROM message ORDER BY id")
        .unwrap()
        .query_map([], |r| r.get(0))
        .unwrap()
        .map(Result::unwrap)
        .collect()
}

/// One account, mail with and without a body or a UID, read and unread, in and out of the inbox.
fn with_mail(c: &Connection) {
    c.execute_batch(
        "INSERT INTO account (id, address, provider, display_name, colour, sort_order, credential_kind, keychain_ref, updated_at_ms)
           VALUES ('acc-a', 'owner0@example.test', 'imap', 'A', '#336699', 0, 'manual', 'svc' || char(31) || 'acc-a', 0);
         INSERT INTO thread (id, account_id, subject, participants_json, last_message_at_ms) VALUES ('t1', 'acc-a', 'T', '[]', 0);
         INSERT INTO message (id, thread_id, account_id, remote_id, sender_name, from_address, to_json, subject, preview, body_text, body_html,
                              received_at_ms, read, archived, muted, folder) VALUES
           ('m1', 't1', 'acc-a', '1', 'S', 'x@example.test', '[]', 'S', 'P', 'made-up', NULL, 1000, 0, 0, 0, 'INBOX'),
           ('m2', 't1', 'acc-a', '2', 'S', 'x@example.test', '[]', 'S', 'P', NULL, '<p>made-up</p>', 2000, 1, 0, 0, 'INBOX'),
           ('m3', 't1', 'acc-a', NULL, 'S', 'x@example.test', '[]', 'S', 'P', 'made-up', NULL, 3000, 0, 1, 0, 'INBOX'),
           ('m4', 't1', 'acc-a', '4', 'S', 'x@example.test', '[]', 'S', 'P', NULL, NULL, 4000, 0, 0, 0, 'Sent');
         INSERT INTO message_prepared (message_id, prepared) VALUES
           ('m1', '{\"made_up\":1}'), ('m2', '{\"warnings\":[\"time limit reached\"]}'), ('m3', '{\"made_up\":3}');",
    )
    .unwrap();
}

fn index_rows(c: &Connection, index: &str) -> i64 {
    // the index's own entries, counted from the index (INDEXED BY refuses the statement when the index cannot serve it)
    let sql = match index {
        "message_bodied" => "SELECT count(*) FROM message INDEXED BY message_bodied \
                             WHERE account_id = 'acc-a' AND remote_id IS NOT NULL AND (body_text IS NOT NULL OR body_html IS NOT NULL)",
        "message_prepared_time_limit" => "SELECT count(*) FROM message_prepared INDEXED BY message_prepared_time_limit \
                                          WHERE instr(prepared, 'time limit reached') > 0",
        _ => "SELECT count(*) FROM message INDEXED BY message_unread_inbox \
              WHERE account_id = 'acc-a' AND folder = 'INBOX' AND read = 0 AND archived = 0 AND muted = 0",
    };
    c.query_row(sql, [], |r| r.get(0)).unwrap()
}

#[test]
fn a_copy_of_the_version_before_gains_the_indexes_and_keeps_every_row() {
    assert!(
        MIGRATIONS.iter().any(|(v, _)| *v == 35),
        "there is no migration 35"
    );
    let mut c = at(34);
    with_mail(&c);
    let before = mail(&c);
    migrate(&mut c).unwrap();
    let s = schema(&c);
    assert!(s.contains(&"index message_bodied".to_string()), "{s:?}");
    assert!(
        s.contains(&"index message_unread_inbox".to_string()),
        "{s:?}"
    );
    assert!(
        s.contains(&"index message_prepared_time_limit".to_string()),
        "{s:?}"
    );
    assert_eq!(mail(&c), before, "no mail row changed");
}

#[test]
fn each_index_holds_only_the_mail_its_read_needs() {
    let mut c = at(34);
    with_mail(&c);
    migrate(&mut c).unwrap();
    assert_eq!(
        index_rows(&c, "message_bodied"),
        2,
        "m1 and m2: a UID and a body"
    );
    assert_eq!(
        index_rows(&c, "message_unread_inbox"),
        1,
        "m1: unread, in the inbox, not archived, not muted"
    );
    assert_eq!(
        index_rows(&c, "message_prepared_time_limit"),
        1,
        "m2: the one record stopped by the time limit"
    );
    let partial: Vec<String> = c
        .prepare("SELECT name FROM sqlite_master WHERE type = 'index' AND name IN ('message_bodied', 'message_prepared_time_limit', 'message_unread_inbox') AND sql LIKE '%WHERE%' ORDER BY name")
        .unwrap()
        .query_map([], |r| r.get(0))
        .unwrap()
        .map(Result::unwrap)
        .collect();
    assert_eq!(
        partial,
        vec![
            "message_bodied".to_string(),
            "message_prepared_time_limit".to_string(),
            "message_unread_inbox".to_string()
        ],
        "all three are partial indexes"
    );
}

#[test]
fn the_migration_runs_twice_on_a_database_that_has_it() {
    let mut c = at(34);
    with_mail(&c);
    migrate(&mut c).unwrap();
    let sql = MIGRATIONS
        .iter()
        .find(|(v, _)| *v == 35)
        .expect("there is no migration 35")
        .1;
    c.execute_batch(sql).expect("idempotent");
    assert_eq!(index_rows(&c, "message_bodied"), 2);
}

#[test]
fn the_reversal_gives_back_the_version_before() {
    let before = schema(&at(34));
    let mut c = at(34);
    with_mail(&c);
    let mail_before = mail(&c);
    migrate(&mut c).unwrap();
    assert!(
        schema(&c).contains(&"index message_bodied".to_string()),
        "migration 35 ran"
    );
    revert_to(&mut c, 34).unwrap();
    assert_eq!(
        schema(&c),
        before,
        "the three indexes are gone; nothing else"
    );
    assert_eq!(mail(&c), mail_before, "message is as it was");
}

//! Migration 0034 (unit S1, the lead's rulings S1.2 and S1.3, 24 Nov 2026): the lowercase sender index and the table of the addresses the owner
//! wrote to. Additive: a database of the version before keeps every row it had, gains the index and `sent_recipient` filled from the stored mail
//! (to_json only, lowercased, the earliest time kept), the triggers keep it, and the reversal removes both. Made-up mail only.
//! MUTANTS: M1 the fill statement removed                     -> a_copy_of_the_version_before_gains_the_index_and_the_filled_table
//!          M2 the insert trigger removed                     -> a_mail_the_owner_sends_after_it_is_added
//!          M3 the reversal's DROP TABLE or DROP INDEX removed -> the_reversal_gives_back_the_version_before
use rusqlite::Connection;
use store_migrations::{migrate, revert_to, MIGRATIONS};

fn at(version: usize) -> Connection {
    let c = Connection::open_in_memory().unwrap();
    c.pragma_update(None, "foreign_keys", false).unwrap();
    for (_, sql) in MIGRATIONS.iter().filter(|(v, _)| (*v as usize) <= version) { c.execute_batch(sql).unwrap(); }
    c.pragma_update(None, "user_version", version as i64).unwrap();
    c
}
fn schema(c: &Connection) -> Vec<String> {
    c.prepare("SELECT type || ' ' || name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name").unwrap().query_map([], |r| r.get(0)).unwrap().map(Result::unwrap).collect()
}
fn rows(c: &Connection) -> Vec<(String, i64)> {
    c.prepare("SELECT address, first_ms FROM sent_recipient ORDER BY address").unwrap().query_map([], |r| Ok((r.get(0)?, r.get(1)?))).unwrap().map(Result::unwrap).collect()
}
/// One account; mail it sent (to and cc, mixed case, two times for one address), mail from outside, and mail from the account's address in
/// other case (not the owner's for the old statement, whose `IN` is exact).
fn with_mail(c: &Connection) {
    c.execute_batch(
        "INSERT INTO account (id, address, provider, display_name, colour, sort_order, credential_kind, keychain_ref, updated_at_ms)
           VALUES ('acc-a', 'owner0@example.test', 'imap', 'A', '#336699', 0, 'manual', 'svc' || char(31) || 'acc-a', 0);
         INSERT INTO thread (id, account_id, subject, participants_json, last_message_at_ms) VALUES ('t1', 'acc-a', 'T', '[]', 0);
         INSERT INTO message (id, thread_id, account_id, sender_name, from_address, to_json, cc_json, subject, preview, received_at_ms, folder) VALUES
           ('s1', 't1', 'acc-a', 'S', 'owner0@example.test', '[\"Alice@Mixed.test\",\"bob@x.test\"]', '[\"carol@cc.test\"]', 'S', 'P', 2000, 'Sent'),
           ('s2', 't1', 'acc-a', 'S', 'owner0@example.test', '[\"ALICE@MIXED.TEST\"]', '[]', 'S', 'P', 1000, 'Sent'),
           ('s3', 't1', 'acc-a', 'S', 'Owner0@Example.test', '[\"frank@case.test\"]', '[]', 'S', 'P', 500, 'Sent'),
           ('i1', 't1', 'acc-a', 'S', 'erin@x.test', '[\"gina@x.test\"]', '[]', 'S', 'P', 1500, 'INBOX');",
    )
    .unwrap();
}

#[test]
fn a_copy_of_the_version_before_gains_the_index_and_the_filled_table() {
    let mut c = at(33);
    with_mail(&c);
    migrate(&mut c).unwrap();
    let s = schema(&c);
    assert!(s.contains(&"index message_by_sender_lower".to_string()) && s.contains(&"table sent_recipient".to_string()), "{s:?}");
    assert_eq!(rows(&c), vec![("alice@mixed.test".to_string(), 1000), ("bob@x.test".to_string(), 2000)], "to_json only, lowercased, the earliest time");
    assert_eq!(c.query_row("SELECT count(*) FROM message", [], |r| r.get::<_, i64>(0)).unwrap(), 4, "no mail row moved");
}

#[test]
fn a_mail_the_owner_sends_after_it_is_added() {
    let mut c = at(33);
    with_mail(&c);
    migrate(&mut c).unwrap();
    c.execute("INSERT INTO message (id, thread_id, account_id, sender_name, from_address, to_json, subject, preview, received_at_ms, folder) \
               VALUES ('s4', 't1', 'acc-a', 'S', 'owner0@example.test', '[\"Bob@X.test\",\"dave@x.test\"]', 'S', 'P', 100, 'Sent')", []).unwrap();
    assert_eq!(rows(&c), vec![("alice@mixed.test".to_string(), 1000), ("bob@x.test".to_string(), 100), ("dave@x.test".to_string(), 100)]);
    c.execute("DELETE FROM message WHERE id = 's4'", []).unwrap();
    assert_eq!(rows(&c), vec![("alice@mixed.test".to_string(), 1000), ("bob@x.test".to_string(), 2000)], "the delete reads the earliest time again");
}

#[test]
fn the_migration_runs_twice_on_a_database_that_has_it() {
    let mut c = at(33);
    with_mail(&c);
    migrate(&mut c).unwrap();
    let sql = MIGRATIONS.iter().find(|(v, _)| *v == 34).unwrap().1;
    c.execute_batch(sql).expect("idempotent");
    assert_eq!(rows(&c).len(), 2);
}

#[test]
fn the_reversal_gives_back_the_version_before() {
    let before = schema(&at(33));
    let mut c = at(33);
    with_mail(&c);
    let mail = |c: &Connection| -> Vec<String> { c.prepare("SELECT id || '|' || from_address || '|' || to_json || '|' || received_at_ms FROM message ORDER BY id").unwrap().query_map([], |r| r.get(0)).unwrap().map(Result::unwrap).collect() };
    let mail_before = mail(&c);
    migrate(&mut c).unwrap();
    assert!(schema(&c).contains(&"table sent_recipient".to_string()) && schema(&c).contains(&"index message_by_sender_lower".to_string()));
    revert_to(&mut c, 33).unwrap();
    assert_eq!(schema(&c), before, "the table, the index and the triggers are gone; nothing else");
    assert_eq!(mail(&c), mail_before, "message is as it was");
}

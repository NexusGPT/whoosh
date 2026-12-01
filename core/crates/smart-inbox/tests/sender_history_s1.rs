//! Unit S1 (24 Nov 2026): `load::sender_history` costs an index lookup per filed mail, with the same answers.
//!
//! On the owner's iPhone during his first fetch, `smart_inbox::load::sender_history` took 8,294 of the filing worker's 9,028 ms in 60 s
//! (lead-r1/phone-recording-p3-60s.txt). Its two statements at d8b92f1d0 (load.rs:119 and :122): (a) `lower(from_address) = lower(?1)`,
//! which the index on from_address cannot serve, so every filed mail walked the mail table; (b) every mail the owner sent and each of
//! its recipients, per filed mail. Rulings S1.2 (a new index on lower(from_address), received_at_ms) and S1.3 (a table of the addresses
//! the owner wrote to, the earliest time kept). Today's (b) reads to_json only (never cc or bcc): the new answer keeps exactly that.
//! Made-up mail only: no real address, no mail text.
use contracts::Message;
use rusqlite::{params, Connection};
use smart_inbox::load::sender_history;
use std::time::Instant;
use store::{NewMessage, Store};

mod support;
use support::TempDb;

/// Today's two statements (load.rs at d8b92f1d0, lines 119 and 122-123), kept word for word as the reference.
const OLD_RECEIVED: &str = "SELECT count(*) FROM message WHERE lower(from_address) = lower(?1) AND received_at_ms < ?2";
const OLD_WROTE: &str = "SELECT EXISTS (SELECT 1 FROM message s, json_each(s.to_json) j \
     WHERE s.from_address IN (SELECT address FROM account) AND lower(j.value) = lower(?1) AND s.received_at_ms < ?2)";
/// The earliest time the owner wrote to an address, as today's (b) reads the mail table (the value S1.3's table must hold).
const OLD_FIRST: &str = "SELECT min(s.received_at_ms) FROM message s, json_each(s.to_json) j \
     WHERE s.from_address IN (SELECT address FROM account) AND lower(j.value) = lower(?1)";

const T0: i64 = 1_700_000_000_000;

fn prepared_sql(conn: &Connection) -> Vec<String> {
    let mut out = vec![];
    // SAFETY: the handle is only read while `conn` is alive and no statement is being stepped.
    unsafe {
        let db = conn.handle();
        let mut st = rusqlite::ffi::sqlite3_next_stmt(db, std::ptr::null_mut());
        while !st.is_null() {
            let p = rusqlite::ffi::sqlite3_sql(st);
            if !p.is_null() {
                out.push(std::ffi::CStr::from_ptr(p).to_string_lossy().into_owned());
            }
            st = rusqlite::ffi::sqlite3_next_stmt(db, st);
        }
    }
    out
}

fn plan(conn: &Connection, sql: &str) -> Vec<String> {
    let mut st = conn.prepare(&format!("EXPLAIN QUERY PLAN {sql}")).unwrap();
    // one NULL bound to each placeholder of the statement (S1.5): SQLite plans at prepare time, so the values do not change the plan
    let nulls = std::iter::repeat(rusqlite::types::Null).take(st.parameter_count());
    let rows = st.query_map(rusqlite::params_from_iter(nulls), |r| r.get::<_, String>(3)).unwrap();
    rows.map(Result::unwrap).collect()
}

fn accounts_sql() -> &'static str {
    "INSERT INTO account (id, address, provider, display_name, colour, sort_order, credential_kind, keychain_ref, updated_at_ms)
       VALUES ('acc-a', 'owner0@example.test', 'imap', 'A', '#336699', 0, 'manual', 'svc' || char(31) || 'acc-a', 0),
              ('acc-b', 'owner1@example.test', 'imap', 'B', '#336699', 1, 'manual', 'svc' || char(31) || 'acc-b', 0);"
}

/// A migrated store file with `n` made-up mails written in one transaction: one in four sent by the owner (Sent folder, two recipients),
/// the rest from 500 outside senders.
fn mail_table(db: &TempDb, n: usize) {
    let mut conn = Connection::open(&db.0).unwrap();
    store::migrations::migrate(&mut conn).unwrap();
    let tx = conn.transaction().unwrap();
    tx.execute_batch(&format!(
        "{accounts}
         WITH RECURSIVE s(i) AS (SELECT 0 UNION ALL SELECT i + 1 FROM s WHERE i < {n} - 1)
         INSERT INTO thread (id, account_id, subject, participants_json, last_message_at_ms) SELECT 't' || i, 'acc-a', 'T', '[]', {T0} + i * 1000 FROM s;
         WITH RECURSIVE s(i) AS (SELECT 0 UNION ALL SELECT i + 1 FROM s WHERE i < {n} - 1)
         INSERT INTO message (id, thread_id, account_id, sender_name, from_address, to_json, subject, preview, received_at_ms, read, archived, folder)
         SELECT 'm' || i, 't' || i, 'acc-a', 'S',
                CASE WHEN i % 4 = 3 THEN 'owner0@example.test' ELSE 'Sender' || (i % 500) || '@ext.test' END,
                CASE WHEN i % 4 = 3 THEN json_array('r' || (i % 2000) || '@ext.test', 'Shared@Team.test') ELSE '[\"owner0@example.test\"]' END,
                'Subject', 'Preview', {T0} + i * 1000, 1, 0, CASE WHEN i % 4 = 3 THEN 'Sent' ELSE 'INBOX' END FROM s;",
        accounts = accounts_sql()
    ))
    .unwrap();
    tx.commit().unwrap();
}

#[test]
fn sender_history_uses_an_index() {
    let db = TempDb::new("s1-histplan");
    mail_table(&db, 8);
    let conn = Connection::open(&db.0).unwrap();
    sender_history(&conn, "someone@ext.test", T0 + 1).unwrap();
    let used = prepared_sql(&conn);
    let a: Vec<&String> = used.iter().filter(|s| s.contains("count(*)")).collect();
    let b: Vec<&String> = used.iter().filter(|s| s.contains("EXISTS")).collect();
    assert_eq!((a.len(), b.len()), (1, 1), "one statement for each half of the history: {used:?}");
    // (a): SQLite's words for the expression index are "SEARCH message USING [COVERING ]INDEX message_by_sender_lower (<expr>=? AND ...)".
    let pa = plan(&conn, a[0]);
    assert!(pa.iter().any(|l| l.contains("INDEX message_by_sender_lower")), "(a) is served by the new index: {pa:?}");
    assert!(!pa.iter().any(|l| l.starts_with("SCAN message")), "(a) walks no mail table: {pa:?}");
    // (b): today's plan reads "SEARCH s USING INDEX message_by_sender (from_address=?)" then "SCAN j VIRTUAL TABLE INDEX 1:", every mail the
    // owner sent and each recipient (plan-base/plans-base.out): no SCAN of message, yet a walk of all sent mail per filed mail. The bar is
    // therefore stricter than "no SCAN": (b) reads no message row at all, one SEARCH of sent_recipient by its key.
    let pb = plan(&conn, b[0]);
    let reads_message = |l: &String| l.starts_with("SCAN s") || l.starts_with("SEARCH s ") || l.starts_with("SCAN message") || l.starts_with("SEARCH message");
    assert!(!pb.iter().any(reads_message), "(b) reads no message row: {pb:?}");
    assert!(pb.iter().any(|l| l.starts_with("SEARCH sent_recipient")), "(b) is one lookup in sent_recipient: {pb:?}");
}

#[test]
fn sender_history_on_20000_mails_costs_an_index_lookup_per_mail() {
    // 200 calls on 20,000 mails (5,000 of them sent by the owner, two recipients each) under 200 ms in all: 1 ms a filed mail on average,
    // a fraction of the owner's for a batch of arrivals. Two index lookups cost microseconds; today's two walks
    // (20,000 rows through lower(), then 10,000 recipients through json_each, per call) cost many times the bound, as the phone's 8,294 ms showed.
    let db = TempDb::new("s1-histcost");
    mail_table(&db, 20_000);
    let conn = Connection::open(&db.0).unwrap();
    sender_history(&conn, "warm@ext.test", T0).unwrap(); // warm: the statements are prepared once, as in the filing worker
    let started = Instant::now();
    let mut seen = 0u32;
    for k in 0..200 {
        let h = sender_history(&conn, &format!("sender{}@ext.test", k % 500), T0 + 20_000 * 1000).unwrap();
        seen += h.received_before;
    }
    let ms = started.elapsed().as_millis();
    assert!(seen > 0, "the calls found earlier mail");
    assert!(ms < 200, "200 calls of sender_history on 20,000 mails took {ms} ms (bound 200 ms)");
}

fn mail(id: &str, account: &str, from: &str, to: &[&str], cc: &[&str], at: i64, folder: &str) -> NewMessage {
    let m = Message {
        list_unsubscribe: vec![], list_unsubscribe_one_click: false,
        id: id.into(), thread_id: format!("t-{id}"), account_id: account.into(), sender_name: "S".into(), from_address: from.into(),
        to: to.iter().map(|s| s.to_string()).collect(), subject: "Subject".into(), preview: "Preview".into(), received_at_ms: at,
        read: true, archived: false, folder: folder.into(), attachment_names: vec![], login_code: None, trackers_blocked: 0,
        reply_to_name: None, cc: cc.iter().map(|s| s.to_string()).collect(), bcc: vec![], is_outgoing: folder == "Sent",
    };
    NewMessage { message: m, remote_id: None, body_text: None, body_html: None, has_list_header: false, size_bytes: None, tab_id: None }
}

/// The store, saved through its real path (`Store::insert_messages`): sent mail before and after the times asked, upper and lower case,
/// a cc-only recipient, a mail from an address that is the owner's only by case (today's `IN` is exact), and mail from outside.
fn saved_store(db: &TempDb) -> Store {
    let s = Store::open(&db.0).unwrap();
    s.write(|ctx| { ctx.tx.execute_batch(accounts_sql())?; Ok(()) }).unwrap();
    s.insert_messages(vec![
        mail("s1", "acc-a", "owner0@example.test", &["Alice@Mixed.test", "bob@x.test"], &["carol@cc.test"], T0 + 10_000, "Sent"),
        mail("s2", "acc-b", "owner1@example.test", &["ALICE@MIXED.TEST"], &[], T0 + 5_000, "Sent"),
        mail("s3", "acc-a", "owner0@example.test", &["dave@late.test"], &[], T0 + 50_000, "Sent"),
        mail("s4", "acc-a", "Owner0@Example.test", &["frank@case.test"], &[], T0 + 1_000, "Sent"),
        mail("i1", "acc-a", "alice@mixed.test", &["owner0@example.test"], &[], T0 + 20_000, "INBOX"),
        mail("i2", "acc-a", "Alice@Mixed.TEST", &["owner0@example.test"], &[], T0 + 30_000, "INBOX"),
        mail("i3", "acc-b", "erin@x.test", &["gina@x.test"], &[], T0 + 2_000, "INBOX"),
    ])
    .unwrap();
    s
}

const ADDRESSES: [&str; 10] = ["alice@mixed.test", "ALICE@mixed.TEST", "bob@x.test", "carol@cc.test", "dave@late.test", "frank@case.test", "erin@x.test", "gina@x.test", "nobody@x.test", "owner0@example.test"];
const BEFORE: [i64; 7] = [0, T0 + 5_000, T0 + 5_001, T0 + 10_000, T0 + 10_001, T0 + 40_000, i64::MAX];

/// Every (address, before) of the grid: the new answers equal today's two statements.
fn same_answers(conn: &Connection, when: &str) {
    let mut wrote_true = 0;
    for a in ADDRESSES {
        for b in BEFORE {
            let h = sender_history(conn, a, b).unwrap();
            let received: i64 = conn.query_row(OLD_RECEIVED, params![a, b], |r| r.get(0)).unwrap();
            let wrote: i64 = conn.query_row(OLD_WROTE, params![a, b], |r| r.get(0)).unwrap();
            assert_eq!((h.received_before as i64, h.owner_wrote_to), (received, wrote != 0), "{when}: {a} before {b}");
            wrote_true += (wrote != 0) as u32;
        }
    }
    assert!(wrote_true > 0, "{when}: the grid holds both answers");
}

/// The table S1.3 adds holds, per address, exactly the earliest time today's (b) reads. On a store without the table it reads None.
fn table_matches(conn: &Connection, when: &str) {
    for a in ADDRESSES {
        let old: Option<i64> = conn.query_row(OLD_FIRST, params![a], |r| r.get(0)).unwrap();
        let kept: Option<i64> = conn
            .query_row("SELECT first_ms FROM sent_recipient WHERE address = lower(?1)", params![a], |r| r.get(0))
            .unwrap_or(None);
        assert_eq!(kept, old, "{when}: sent_recipient for {a}");
    }
}

#[test]
fn sender_history_equals_the_old_sql_on_saved_and_changed_mail() {
    let db = TempDb::new("s1-histsame");
    let s = saved_store(&db);
    let conn = Connection::open(&db.0).unwrap();
    same_answers(&conn, "saved");
    // a sent mail's recipients change, the earliest sent mail goes, an account goes: the answers still equal today's statements
    s.write(|ctx| { ctx.tx.execute("UPDATE message SET to_json = '[\"Bob@X.test\",\"nobody@x.test\"]' WHERE id = 's1'", [])?; Ok(()) }).unwrap();
    same_answers(&conn, "to_json changed");
    s.write(|ctx| { ctx.tx.execute("DELETE FROM message WHERE id = 's2'", [])?; Ok(()) }).unwrap();
    same_answers(&conn, "earliest sent mail deleted");
    s.write(|ctx| { ctx.tx.execute("UPDATE account SET address = 'Owner0@Example.test' WHERE id = 'acc-a'", [])?; Ok(()) }).unwrap();
    same_answers(&conn, "account address changed");
}

#[test]
fn sent_recipient_holds_the_earliest_time_the_owner_wrote_to_each_address() {
    let db = TempDb::new("s1-histtable");
    let s = saved_store(&db);
    let conn = Connection::open(&db.0).unwrap();
    table_matches(&conn, "saved");
    s.write(|ctx| { ctx.tx.execute("UPDATE message SET to_json = '[\"Bob@X.test\",\"nobody@x.test\"]', received_at_ms = received_at_ms + 1 WHERE id = 's1'", [])?; Ok(()) }).unwrap();
    table_matches(&conn, "to_json and time changed");
    s.write(|ctx| { ctx.tx.execute("DELETE FROM message WHERE id = 's2'", [])?; Ok(()) }).unwrap();
    table_matches(&conn, "earliest sent mail deleted");
    s.write(|ctx| { ctx.tx.execute("UPDATE account SET address = 'Owner0@Example.test' WHERE id = 'acc-a'", [])?; Ok(()) }).unwrap();
    table_matches(&conn, "account address changed");
    s.write(|ctx| { ctx.tx.execute("DELETE FROM account WHERE id = 'acc-b'", [])?; Ok(()) }).unwrap();
    table_matches(&conn, "account removed");
}

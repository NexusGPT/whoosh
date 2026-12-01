//! Unit S1 (24 Nov 2026): the VIPs figure's per-mail statement reads ONE mail by its key.
//!
//! On the owner's iPhone during his first fetch, `store::counts::vips_unread` took 10,390 of the store writer's 11,653 ms in 60 s
//! (lead-r1/phone-recording-p3-60s.txt): `vips_contribution` ran the from-scratch statement with `(?1 IS NULL OR m.id = ?1)`, a form
//! SQLite cannot serve by the key, so every saved mail walked the whole mail table (twice: before and after the write).
//! Ruling S1.1: one mail is read by its key (its own statement); the whole-table form stays for the from-scratch tally only.
//! Made-up mail only: no real address, no mail text.
mod common;
use common::*;
use rusqlite::{params, Connection};
use std::time::Instant;

/// The statement today's code used for one mail (counts.rs at d8b92f1d0, line 27, with `VIP_SENDER` and read.rs `VISIBLE` written out),
/// kept here word for word as the reference the new answers must equal.
const OLD_SQL: &str = "SELECT count(*) FROM message m WHERE m.read = 0 AND \
    (EXISTS (SELECT 1 FROM vip v WHERE v.kind = 'address' AND v.value = lower(m.from_address)) \
    OR EXISTS (SELECT 1 FROM vip v WHERE v.kind = 'domain' AND lower(m.from_address) LIKE '%@' || v.value)) \
    AND m.folder = 'INBOX' AND m.archived = 0 AND m.muted = 0 AND NOT EXISTS (SELECT 1 FROM snooze s WHERE s.message_id = m.id) \
    AND (?1 IS NULL OR m.id = ?1)";

/// The text of every statement prepared on `conn` (the statement cache keeps them prepared after use), read from SQLite itself,
/// so the test sees the statement the code really ran, with its `?` parameters, whatever the code names it.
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

/// The detail lines of SQLite's plan for `sql` (EXPLAIN QUERY PLAN, column 3), e.g. "SCAN m" or "SEARCH m USING INDEX ... (id=?)".
fn plan(conn: &Connection, sql: &str) -> Vec<String> {
    let mut st = conn.prepare(&format!("EXPLAIN QUERY PLAN {sql}")).unwrap();
    // one NULL bound to each placeholder of the statement (S1.5): SQLite plans at prepare time, so the values do not change the plan
    let nulls = std::iter::repeat(rusqlite::types::Null).take(st.parameter_count());
    let rows = st.query_map(rusqlite::params_from_iter(nulls), |r| r.get::<_, String>(3)).unwrap();
    rows.map(Result::unwrap).collect()
}

/// A migrated store file with two accounts, VIP rules and `n` made-up mails written in one transaction (no writer, no tally):
/// every fourth mail from the VIP address (mixed case), every fourth from the VIP domain, every eighth read, every 16th archived.
fn mail_table(db: &TempDb, n: usize) -> Connection {
    let mut conn = Connection::open(&db.0).unwrap();
    store::migrations::migrate(&mut conn).unwrap();
    let tx = conn.transaction().unwrap();
    tx.execute_batch(&format!(
        "INSERT INTO account (id, address, provider, display_name, colour, sort_order, credential_kind, keychain_ref, updated_at_ms)
           VALUES ('acc-a', 'owner0@example.test', 'imap', 'A', '#336699', 0, 'manual', 'svc' || char(31) || 'acc-a', 0),
                  ('acc-b', 'owner1@example.test', 'imap', 'B', '#336699', 1, 'manual', 'svc' || char(31) || 'acc-b', 0);
         INSERT INTO vip (kind, value, updated_at_ms) VALUES ('address', 'vip@partner.test', 0), ('domain', 'board.test', 0);
         WITH RECURSIVE s(i) AS (SELECT 0 UNION ALL SELECT i + 1 FROM s WHERE i < {n} - 1)
         INSERT INTO thread (id, account_id, subject, participants_json, last_message_at_ms) SELECT 't' || i, 'acc-a', 'T', '[]', 1700000000000 + i * 1000 FROM s;
         WITH RECURSIVE s(i) AS (SELECT 0 UNION ALL SELECT i + 1 FROM s WHERE i < {n} - 1)
         INSERT INTO message (id, thread_id, account_id, sender_name, from_address, subject, preview, received_at_ms, read, archived, folder)
         SELECT 'm' || i, 't' || i, 'acc-a', 'S',
                CASE i % 4 WHEN 0 THEN 'VIP@Partner.test' WHEN 1 THEN 'ceo@board.test' ELSE 'sender' || (i % 500) || '@ext.test' END,
                'Subject', 'Preview', 1700000000000 + i * 1000, CASE WHEN i % 8 = 7 THEN 1 ELSE 0 END, CASE WHEN i % 16 = 5 THEN 1 ELSE 0 END, 'INBOX' FROM s;"
    ))
    .unwrap();
    tx.commit().unwrap();
    conn
}

#[test]
fn vips_contribution_reads_one_mail_by_its_key() {
    let db = TempDb::new("s1-vipkey");
    drop(mail_table(&db, 40));
    let conn = Connection::open(&db.0).unwrap();
    assert_eq!(store::counts::vips_contribution(&conn, "m0").unwrap(), 1, "m0 is unread inbox mail from the VIP address");
    let used: Vec<String> = prepared_sql(&conn).into_iter().filter(|s| s.contains("FROM message m")).collect();
    assert_eq!(used.len(), 1, "one statement on the message table for one mail: {used:?}");
    let lines = plan(&conn, &used[0]);
    // SQLite 3's words for a read of the alias `m` by its primary key: "SEARCH m USING INDEX sqlite_autoindex_message_1 (id=?)";
    // a walk of the whole table reads "SCAN m" (both seen with EXPLAIN QUERY PLAN on the schema of migrations 0001 to 0032, plan-base/plans-base.out).
    assert!(lines.iter().any(|l| l.starts_with("SEARCH m USING ") && l.contains("(id=?)")), "one mail is read by its key: {lines:?}");
    assert!(!lines.iter().any(|l| l == "SCAN m" || l.starts_with("SCAN m ")), "no walk of the message table for one mail: {lines:?}");
}

#[test]
fn vips_contribution_on_20000_mails_costs_a_key_lookup_per_mail() {
    // 200 calls on 20,000 mails under 200 ms in all: 1 ms a mail on average, a fraction of the owner's words
    // for a batch of saved mails. A key lookup costs microseconds; the whole-table walk costs every row per call
    // (200 x 20,000 rows with the VIP subqueries), many times the bound, as the phone's 10,390 ms showed.
    let db = TempDb::new("s1-vipcost");
    drop(mail_table(&db, 20_000));
    let conn = Connection::open(&db.0).unwrap();
    store::counts::vips_contribution(&conn, "m1").unwrap(); // warm: the statement is prepared once, as in the writer
    let started = Instant::now();
    let mut sum = 0;
    for i in 0..200 {
        sum += store::counts::vips_contribution(&conn, &format!("m{}", i * 97)).unwrap();
    }
    let ms = started.elapsed().as_millis();
    assert!(sum > 0, "the calls counted VIP mail");
    assert!(ms < 200, "200 calls of vips_contribution on 20,000 mails took {ms} ms (bound 200 ms)");
}

#[test]
fn vips_contribution_equals_the_old_sql_on_every_kind_of_mail() {
    let db = TempDb::new("s1-vipsame");
    drop(mail_table(&db, 64));
    let conn = Connection::open(&db.0).unwrap();
    // the cases the whole-table form handled: snoozed, muted, outside the inbox, read, archived, a mail that does not exist
    conn.execute_batch(
        "INSERT INTO snooze (message_id, return_at_ms, updated_at_ms) VALUES ('m4', 9000000000000, 0);
         UPDATE message SET muted = 1 WHERE id = 'm8';
         UPDATE message SET folder = 'Sent' WHERE id = 'm12';
         UPDATE message SET folder = 'Junk' WHERE id = 'm13';",
    )
    .unwrap();
    let mut ids: Vec<String> = (0..64).map(|i| format!("m{i}")).collect();
    ids.push("no-such-mail".into());
    let mut ones = 0;
    for id in &ids {
        let old: i64 = conn.query_row(OLD_SQL, params![id], |r| r.get(0)).unwrap();
        let new = store::counts::vips_contribution(&conn, id).unwrap();
        assert_eq!(new, old, "mail {id}");
        ones += new;
    }
    assert!(ones > 0 && ones < 64, "the fixture holds both answers ({ones} of 64 count)");
    // the from-scratch tally keeps the whole-table form: recount's VIPs figure equals the old SQL with no id
    let all: i64 = conn.query_row(OLD_SQL, params![Option::<String>::None], |r| r.get(0)).unwrap();
    assert_eq!(all, ones, "the per-mail answers add up to the whole-table figure");
}

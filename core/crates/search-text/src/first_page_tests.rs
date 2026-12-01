//! search-rank (unit T2.3, T2.4): the first page at once. A search with more than SEARCH_FIRST_PAGE hits hands its first page (at most
//! SEARCH_FIRST_PAGE hits, with their evidence) to `on_first` as soon as those hits are ranked and read, BEFORE any evidence is read for
//! hit SEARCH_FIRST_PAGE + 1 and after; then the whole list is returned, the page its head. The test's own port counts every read of a
//! hit's facts. A search with fewer hits than the page hands nothing (the whole list is the first).
//! Written with the tests, before the code: on the tests' commit `run_ranked_paged` hands the page after the whole list's evidence
//! (today's single list), so the count at the page is the whole list's: red at its assertion.
//! Broken copy (red): in `run_ranked_paged`, the page handed after the loop instead of inside it.
use super::*;
use std::cell::{Cell, RefCell};
use std::sync::Arc;

fn index_with(holders: usize, others: usize) -> (tempfile::TempDir, crate::TextIndex, std::path::PathBuf) {
    let dir = tempfile::tempdir().unwrap();
    let db = dir.path().join("whoosh.db");
    let store = Arc::new(store::Store::open(&db).unwrap());
    store
        .write(|ctx| {
            ctx.tx.execute(
                "INSERT INTO account (id, address, provider, display_name, colour, sort_order, credential_kind, keychain_ref, updated_at_ms) \
                 VALUES ('acc-a', 'owner@example.test', 'imap', 'A', '#336699', 0, 'manual', 'svc' || char(31) || 'a', 0)",
                [],
            )?;
            Ok(())
        })
        .unwrap();
    let mail = |i: usize, body: &str| {
        let message = contracts::Message {
            list_unsubscribe: vec![], list_unsubscribe_one_click: false, id: format!("m{i}"), thread_id: format!("t{i}"), account_id: "acc-a".into(),
            sender_name: "Sender".into(), from_address: "sender@ext.test".into(), to: vec!["owner@example.test".into()], subject: "Notes".into(),
            preview: "Preview".into(), received_at_ms: 1_700_000_000_000 + i as i64 * 1_000, read: false, archived: false, folder: "INBOX".into(),
            attachment_names: vec![], login_code: None, trackers_blocked: 0, reply_to_name: None, cc: vec![], bcc: vec![], is_outgoing: false,
        };
        store::NewMessage { message, remote_id: None, body_text: Some(body.into()), body_html: None, has_list_header: false, size_bytes: None, tab_id: Some("primary".into()) }
    };
    let mut batch = Vec::new();
    for i in 0..holders {
        batch.push(mail(i, "The budget review of the week."));
    }
    for i in holders..holders + others {
        batch.push(mail(i, "Lunch at noon."));
    }
    store.insert_messages(batch).unwrap();
    let index = crate::TextIndex::open(&store, &dir.path().join("text")).unwrap();
    (dir, index, db)
}

fn page() -> usize {
    crate::limits::SEARCH_FIRST_PAGE
}

#[test]
fn the_first_page_is_out_before_any_evidence_of_the_rest_is_read() {
    let holders = page() + 10;
    let (_dir, index, db) = index_with(holders, 5);
    let conn = crate::source::open_reader(&db).unwrap();
    let reads = Cell::new(0usize);
    let facts_of = |id: &str, with_text: bool| {
        reads.set(reads.get() + 1);
        crate::source::hit_facts(&conn, id, with_text).ok().flatten()
    };
    let at_page: RefCell<Option<(usize, Vec<String>)>> = RefCell::new(None);
    let mut on_first = |hits: &[SearchHit]| {
        *at_page.borrow_mut() = Some((reads.get(), hits.iter().map(|h| h.message_id.clone()).collect()));
    };
    let (s, idx) = (&index.shared, &index.shared.index);
    let limit = contracts::constants::SEARCH_RANKED_MAX as usize;
    let whole = run_ranked_paged(idx, &s.fields, &s.reader, "budget review", limit, &facts_of, true, Some((page(), &mut on_first as &mut dyn FnMut(&[SearchHit])))).unwrap();
    assert_eq!(whole.len(), holders, "the whole list holds every match");
    let (read_then, page_ids) = at_page.into_inner().expect("a search with more hits than the page hands its first page");
    assert_eq!(page_ids.len(), page(), "the first page holds SEARCH_FIRST_PAGE hits");
    assert_eq!(read_then, page(), "no evidence read for a hit after the page before the page is out (reads at the page)");
    let head: Vec<String> = whole.iter().take(page()).map(|h| h.message_id.clone()).collect();
    assert_eq!(page_ids, head, "the page is the whole list's head, in its order");
}

#[test]
fn a_search_under_the_page_hands_no_page() {
    let (_dir, index, db) = index_with(page() - 5, 5);
    let conn = crate::source::open_reader(&db).unwrap();
    let facts_of = |id: &str, with_text: bool| crate::source::hit_facts(&conn, id, with_text).ok().flatten();
    let called = Cell::new(false);
    let mut on_first = |_: &[SearchHit]| called.set(true);
    let (s, idx) = (&index.shared, &index.shared.index);
    let whole = run_ranked_paged(idx, &s.fields, &s.reader, "budget review", 1_000, &facts_of, true, Some((page(), &mut on_first as &mut dyn FnMut(&[SearchHit])))).unwrap();
    assert_eq!(whole.len(), page() - 5);
    assert!(!called.get(), "fewer hits than the page: the whole list is the first, no page is handed");
}

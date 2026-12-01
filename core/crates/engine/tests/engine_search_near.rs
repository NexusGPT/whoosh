//! near-words (unit T1, the lead's order of 27 Nov 2026): the known-answer set of core/crates/search-text/tests/near.rs through the
//! real engine. Over the rig's production core with no model (the first list is the answer), each misspelt query's mail is the first
//! of the match group (the hits before the first `MeaningOnly`), and a right query's match group is the same with the near rule as
//! before it (no near word for a typed word that has a form). The corpus is made here; no test prints a mail's text.
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use contracts::*;
use engine::RustCore;
use store::NewMessage;

const USER: &str = "owner@example.test";
const WAIT: Duration = Duration::from_secs(300);
const T: i64 = 1_700_000_000_000;

struct Lists(Mutex<Vec<(String, Vec<SearchHit>)>>);
impl EventSink for Lists {
    fn on_event(&self, e: CoreEvent) {
        if let CoreEvent::SearchResults { query, hits } = e { self.0.lock().unwrap().push((query, hits)); }
    }
}
impl Lists {
    fn first_for(&self, query: &str) -> Option<Vec<SearchHit>> {
        self.0.lock().unwrap().iter().find(|(q, _)| q == query).map(|(_, h)| h.clone())
    }
}

fn wait_until(what: &str, mut ok: impl FnMut() -> bool) {
    let t0 = Instant::now();
    while t0.elapsed() < WAIT {
        if ok() { return; }
        std::thread::sleep(Duration::from_millis(5));
    }
    panic!("never reached within {WAIT:?}: {what}");
}

fn config() -> AccountConfig {
    AccountConfig {
        imap_host: "127.0.0.1".into(), imap_port: 1, imap_security: ConnectionSecurity::Ssl, smtp_host: "127.0.0.1".into(), smtp_port: 1,
        smtp_security: ConnectionSecurity::Starttls, username: USER.into(), smtp_username: USER.into(), auth_method: AuthMethod::Password, source: DetectionSource::Manual,
    }
}

fn mail(account: &str, id: &str, subject: &str, body: &str, at: i64) -> NewMessage {
    NewMessage {
        message: Message {
            id: id.into(), thread_id: format!("{id}:thread"), account_id: account.into(), sender_name: "Ops".into(), from_address: "ops@ext.test".into(),
            to: vec![USER.into()], subject: subject.into(), preview: body.chars().take(60).collect(), received_at_ms: at, read: false, archived: false,
            folder: "INBOX".into(), attachment_names: vec![], login_code: None, trackers_blocked: 0, list_unsubscribe: vec![], list_unsubscribe_one_click: false,
            reply_to_name: None, cc: vec![], bcc: vec![], is_outgoing: false,
        },
        remote_id: None, body_text: Some(body.into()), body_html: None, has_list_header: false, size_bytes: None, tab_id: None,
    }
}

/// The twin of search-text/tests/near.rs `WORDS`: one mail per key word.
const WORDS: [&str; 23] = [
    "invoice", "meeting", "schedule", "contract", "payment", "delivery", "warehouse", "quarterly", "proposal", "approval", "receipt",
    "calendar", "budget", "shipment", "customer", "password", "holiday", "vendor", "refund", "transfer", "interview", "mortgage", "discount",
];

/// The twin of search-text/tests/near.rs `MISSPELT`.
const MISSPELT: [(&str, &str); 25] = [
    ("invoce", "invoice"), ("meetimg", "meeting"), ("schedlue", "schedule"), ("contarct", "contract"), ("paymment", "payment"),
    ("delivary", "delivery"), ("warhouse", "warehouse"), ("quartrly", "quarterly"), ("propsoal", "proposal"), ("aproval", "approval"),
    ("reciept", "receipt"), ("calender", "calendar"), ("budgte", "budget"), ("shipmnet", "shipment"), ("custommer", "customer"),
    ("pasword", "password"), ("holliday", "holiday"), ("vendro", "vendor"), ("refnud", "refund"), ("tranfser", "transfer"),
    ("interveiw", "interview"), ("morgage", "mortgage"), ("discoumt", "discount"), ("invoce today", "invoice"), ("Budgte", "budget"),
];

fn production(dir: &std::path::Path) -> RustCore {
    let core = RustCore::open_production(dir.to_str().unwrap(), true).expect("the rig core opens");
    let store = core.store();
    let a = store.add_account(USER, "Owner", MailProvider::Imap, "svc\u{1f}acct", false, config(), 1).unwrap();
    let rows: Vec<NewMessage> = WORDS.iter().enumerate().map(|(i, w)| {
        let subject = format!("{}{} for the team", &w[..1].to_uppercase(), &w[1..]);
        mail(&a, &format!("m-{w}"), &subject, &format!("Hello team, please see the details about the {w} today."), T + i as i64 * 1_000)
    }).collect();
    let ids: Vec<String> = rows.iter().map(|r| r.message.id.clone()).collect();
    store.insert_messages(rows).unwrap();
    let bg = core.background();
    bg.reindex(&ids);
    assert!(bg.settle_index(WAIT), "the indexer finished");
    core
}

fn first_list(core: &RustCore, lists: &Arc<Lists>, query: &str) -> Vec<SearchHit> {
    assert!(core.run(Command::Search { query: query.into() }).is_ok(), "the engine answers Search");
    wait_until("the first list", || lists.first_for(query).is_some());
    lists.first_for(query).unwrap()
}

fn exact(hits: &[SearchHit]) -> Vec<String> {
    hits[..hits.iter().position(|h| h.matched_in == MatchedIn::MeaningOnly).unwrap_or(hits.len())].iter().map(|h| h.message_id.clone()).collect()
}

/// Each misspelt query's mail stands first in the engine's match group.
/// Broken copy (red): in core/crates/search-text/src/query.rs `forms_of`, `if located.is_empty() && !near.is_empty() {` -> `if false && !near.is_empty() {`.
#[test]
fn a_the_known_answer_set_through_the_engine() {
    let dir = tempfile::tempdir().unwrap();
    let core = production(dir.path());
    let lists = Arc::new(Lists(Mutex::new(vec![])));
    core.subscribe(StreamKind::Search, lists.clone());
    let mut missed = Vec::new();
    for (typed, want) in MISSPELT {
        let group = exact(&first_list(&core, &lists, typed));
        if group.first() != Some(&format!("m-{want}")) {
            missed.push(format!("{want} (match group {group:?})"));
        }
    }
    assert!(missed.is_empty(), "{} of {} misspelt queries did not put their mail first: {missed:?}", missed.len(), MISSPELT.len());
}

/// A right query's match group holds only its own mail: a near word never joins a typed word that has a form.
/// Broken copy (red): in `forms_of`, `if located.is_empty() && !near.is_empty() {` -> `if !near.is_empty() { located.extend(near.drain(..)); } if false {`.
#[test]
fn b_a_right_query_is_answered_as_before() {
    let dir = tempfile::tempdir().unwrap();
    let core = production(dir.path());
    let lists = Arc::new(Lists(Mutex::new(vec![])));
    core.subscribe(StreamKind::Search, lists.clone());
    for w in WORDS {
        assert_eq!(exact(&first_list(&core, &lists, w)), vec![format!("m-{w}")], "{w}: its own mail only");
    }
}

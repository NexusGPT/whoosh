//! unit SA1 on the real engine: with several typed words, every mail that holds the content words is a word match (the small word
//! "in" decides nothing), and a mail near in meaning with none of the words stands after every match, marked related. The owner's
//! query of 29 Nov in made-up words: a 10-letter noun, a 4-letter noun, "in", an 8-letter city.
//! The rig of engine_search_related.rs (the production core of the rig on a fresh data folder, accounts on 127.0.0.1 only, a fake
//! embedder: a text holding the token `cNN` is NN/100 close to every query). Written before the code: red on the base 243f0fb58,
//! where the scattered mail that does not hold "in" as a word is no word match and stands after the related mail. The lead runs
//! `cargo test -p engine --test engine_search_words_order 2>&1`. No test prints a mail's text or a query.
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use contracts::*;
use engine::RustCore;
use store::NewMessage;

const USER: &str = "owner@example.test";
/// A ceiling on waits for background work, never a budget.
const WAIT: Duration = Duration::from_secs(300);
const QUERY: &str = "Quillorben vask in Dravenol";
const T: i64 = 1_700_000_000_000;
/// Thirteen words of filler with no small word of the lists: past SEARCH_NEAR_WINDOW (8).
const FAR: &str = "then one two three four five six seven eight nine ten eleven twelve more words later";

/// The vector of a text: its first `cNN` token sets the closeness to every query (0.30 with none).
fn vector(text: &str) -> Vec<f32> {
    let dim = search_vector::constants::EMBED_DIM;
    let c = text.split(|ch: char| !ch.is_alphanumeric())
        .find_map(|w| w.strip_prefix('c').filter(|d| d.len() == 2 && d.chars().all(|x| x.is_ascii_digit())).and_then(|d| d.parse::<u32>().ok()))
        .map_or(0.30f32, |n| n as f32 / 100.0);
    let mut v = vec![0f32; dim];
    v[0] = c;
    v[1] = (1.0 - c * c).sqrt();
    v
}

struct FakeModel;
impl Embedder for FakeModel {
    fn dimension(&self) -> u32 { search_vector::constants::EMBED_DIM as u32 }
    fn embed(&self, texts: Vec<String>) -> Result<Vec<Vec<f32>>, CoreError> { Ok(texts.iter().map(|t| vector(t)).collect()) }
    fn embed_query(&self, _text: String) -> Result<Vec<f32>, CoreError> {
        let mut v = vec![0f32; search_vector::constants::EMBED_DIM];
        v[0] = 1.0;
        Ok(v)
    }
    fn embed_titled(&self, _title: Option<String>, texts: Vec<String>) -> Result<Vec<Vec<f32>>, CoreError> { self.embed(texts) }
    fn embed_media(&self, _kind: MediaKind, path: String) -> Result<Vec<f32>, CoreError> { Ok(vector(&path)) }
}

/// Every `SearchResults` the core sent, in order.
struct Lists(Mutex<Vec<(String, Vec<SearchHit>)>>);
impl EventSink for Lists {
    fn on_event(&self, e: CoreEvent) { if let CoreEvent::SearchResults { query, hits } = e { self.0.lock().unwrap().push((query, hits)); } }
}

fn wait_until(what: &str, mut ok: impl FnMut() -> bool) {
    let t0 = Instant::now();
    while t0.elapsed() < WAIT {
        if ok() { return; }
        std::thread::sleep(Duration::from_millis(20));
    }
    panic!("never reached within {WAIT:?}: {what}");
}

fn config() -> AccountConfig {
    AccountConfig {
        imap_host: "127.0.0.1".into(), imap_port: 1, imap_security: ConnectionSecurity::Ssl, smtp_host: "127.0.0.1".into(), smtp_port: 1,
        smtp_security: ConnectionSecurity::Starttls, username: USER.into(), smtp_username: USER.into(), auth_method: AuthMethod::Password, source: DetectionSource::Manual,
    }
}

struct Mail { id: String, subject: String, body: String, at: i64 }

fn m(id: &str, subject: &str, body: &str, at: i64) -> Mail {
    Mail { id: id.into(), subject: subject.into(), body: body.into(), at }
}

fn row(account: &str, x: &Mail) -> NewMessage {
    NewMessage {
        message: Message {
            id: x.id.clone(), thread_id: format!("{}:thread", x.id), account_id: account.into(), sender_name: "Sender".into(), from_address: "sender@example.test".into(),
            to: vec![USER.into()], subject: x.subject.clone(), preview: String::new(), received_at_ms: x.at, read: false, archived: false,
            folder: "INBOX".into(), attachment_names: vec![], login_code: None, trackers_blocked: 0,
            list_unsubscribe: vec![], list_unsubscribe_one_click: false, reply_to_name: None, cc: vec![], bcc: vec![], is_outgoing: false,
        },
        remote_id: None, body_text: Some(x.body.clone()), body_html: None, has_list_header: false, size_bytes: None, tab_id: None,
    }
}

/// The rig's production core over `dir` with `mails` stored, the model handed over, every body indexed, the indexer settled.
fn production(dir: &std::path::Path, mails: &[Mail]) -> RustCore {
    let core = RustCore::open_production(dir.to_str().unwrap(), true).expect("the rig core opens");
    let store = core.store();
    let a = store.add_account(USER, "Owner", MailProvider::Imap, "svc\u{1f}acct", false, config(), 1).unwrap();
    store.insert_messages(mails.iter().map(|x| row(&a, x)).collect()).unwrap();
    let bg = core.background();
    bg.set_embedder(Some(Arc::new(FakeModel)));
    bg.reindex(&mails.iter().map(|x| x.id.clone()).collect::<Vec<_>>());
    assert!(bg.settle_index(WAIT), "the indexer finished");
    core
}

fn ids(hits: &[SearchHit]) -> Vec<String> { hits.iter().map(|h| h.message_id.clone()).collect() }
fn at(hits: &[SearchHit], id: &str) -> usize { hits.iter().position(|h| h.message_id == id).unwrap_or_else(|| panic!("{id} is listed: {:?}", ids(hits))) }
fn is_word_match(h: &SearchHit) -> bool { !matches!(h.matched_in, MatchedIn::Related | MatchedIn::MeaningOnly) }

/// The matches (the words together in the subject, together in the text, scattered without the small word), then the related mail.
/// Broken copy (red): in core/crates/engine/src/search_cmd.rs `assemble`, the related rows put first (`for h in exact {` moved after the
/// `for want_related in [true, false] {` loop).
#[test]
fn a_mail_near_in_meaning_stands_after_every_match() {
    let dir = tempfile::tempdir().unwrap();
    let mut mails: Vec<Mail> = (0..24).map(|i| m(&format!("field-{i:03}"), "Weekly notes", "c60 the weekly notes", T - 1_000_000 + i as i64 * 1_000)).collect();
    mails.push(m("a-subject", "Quillorben vask in Dravenol", "c60 plain notes", T + 1_000));
    mails.push(m("b-text", "Hello", "c60 we saw quillorben vask in dravenol today", T + 2_000));
    mails.push(m("c-far", "Hello", &format!("c60 quillorben {FAR} vask {FAR} dravenol"), T + 3_000));
    mails.push(m("d-inside", "Xquillorbenz notes in Dravenol", "c95 the prevaskor met", T + 4_000));
    mails.push(m("e-close", "Budget", "c95 the plan for next week", T + 5_000));
    let core = production(dir.path(), &mails);
    let lists = Arc::new(Lists(Mutex::new(vec![])));
    core.subscribe(StreamKind::Search, lists.clone());
    assert!(core.run(Command::Search { query: QUERY.into() }).is_ok(), "the engine answers Search");
    wait_until("the ranked list", || lists.0.lock().unwrap().len() >= 2);
    assert_eq!(core.state("search/last/stage".into()).as_deref(), Some("\"ranked\""), "the meaning order is in");
    let hits = lists.0.lock().unwrap()[1].1.clone();
    for id in ["a-subject", "b-text", "c-far"] {
        let h = &hits[at(&hits, id)];
        assert!(is_word_match(h), "{id} holds every content word: a word match: {:?}", h.matched_in);
    }
    assert!(!is_word_match(&hits[at(&hits, "d-inside")]), "two content words only inside longer words: no word match");
    assert_eq!(hits[at(&hits, "e-close")].matched_in, MatchedIn::Related, "the close mail with none of the words is related");
    for id in ["a-subject", "b-text", "c-far"] {
        assert!(at(&hits, id) < at(&hits, "e-close"), "{id} stands before the related mail: {:?}", ids(&hits));
    }
    assert!(at(&hits, "a-subject") < at(&hits, "b-text") && at(&hits, "b-text") < at(&hits, "c-far"), "subject, text, scattered: {:?}", ids(&hits));
}

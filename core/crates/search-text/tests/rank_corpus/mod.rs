#![allow(dead_code)]
//! UNIT SR1 (the lead's order of 30 Nov 12:1x): a small corpus written for the search's order with several plain words. Every mail is
//! invented: no real name, no text of the owner's mail. Shared by tests/owner_order.rs (the failing test) and examples/rank_parts.rs
//! (the measuring tool), so the two read the same index.
//!
//! The shape the owner's picture showed, in small: a few SHORT mails truly about the subject (the five words or their plain forms close
//! together, NOT in the typed order; one holds the pair "consulting firm" side by side), and many LONG newsletters that hold all five
//! words somewhere, far apart: some whole, some with a word in the subject or in a sender's name that starts with it ("Newbury"), some
//! with "new" only as the start of a longer word ("newsletter"), some with one word only inside a web address ("renewals"). Four more
//! small groups serve four more queries (a two-word name, a quoted phrase, three words in another order, a small word between).
//! The short mails are inserted FIRST (the oldest), the newsletters LAST (the newest): today, a tie of scores puts the newest first.
use super::common::*;
use search_text::TextIndex;

/// SR3: owner_order's rules, one definition (tests/rank_corpus/rules.rs).
pub mod rules;

/// Filler words for the long newsletters: none holds the letters of any typed word of the queries below (checked by `filler_is_clean`).
pub const FILLER: &[&str] = &["weather", "garden", "market", "river", "coffee", "travel", "season", "harbor", "orchard", "lantern", "meadow", "summit",
                              "pebble", "cotton", "maple", "silver", "tunnel", "valley", "basket", "candle", "museum", "bridge", "violin", "pepper"];

/// The typed words of the five queries, as the analyzer gives them (lower case): the filler must hold none of them, whole or inside.
pub const TYPED: &[&str] = &["consulting", "firm", "client", "new", "project", "marta", "vellani", "quarterly", "review", "budget", "invoice",
                             "approval", "plan", "launch", "falcon", "receipt", "kestrel", "facture", "lavande"];

/// The owner's query, in small: five plain words.
pub const MAIN: &str = "consulting firm client new project";
/// A two-word name.
pub const NAME: &str = "marta vellani";
/// A quoted phrase.
pub const PHRASE: &str = "\"quarterly review\"";
/// Three words typed in another order than the mails hold them.
pub const OTHER_ORDER: &str = "budget invoice approval";
/// Two words with a small word typed between them ("for" is in the English small-word list, small_words.rs EN).
pub const SMALL_BETWEEN: &str = "plan for launch";

/// The short mails about the main query (oldest).
pub const SHORT: &[&str] = &["short-1", "short-2", "short-3", "short-4"];
/// The long newsletters (newest), all of them matches of the main query.
pub fn letters() -> Vec<String> {
    (1..=36).map(|i| format!("letter-{i:02}")).collect()
}
/// SR3 (the lead's addition on the forms): the newsletters that hold one main word or more ONLY through a longer word (a START form:
/// newsletter, news, clients, projects, firms; or an INSIDE form: renewals, renewal, confirm, confirmation, confirmed). Every other match
/// of MAIN (the short mails, the other newsletters) holds the five words whole.
pub fn forms_only() -> Vec<String> {
    (19..=25).chain(31..=36).map(|i| format!("letter-{i:02}")).collect()
}
/// SR5 (rule g): the short mails about the subject that each lack one typed word of MAIN: lack-1 has no "new", lack-2 no "firm",
/// lack-3 no "project", lack-4 no "consulting".
pub const LACK: &[&str] = &["lack-1", "lack-2", "lack-3", "lack-4"];
/// SR7a (rule h): one typed word, the strict form order (the lead's ruling 1): the mails holding "falcon" whole (OLDER; one in a long
/// text), then those holding a word that starts with it, then those holding it inside (NEWER, short).
pub const ONE: &str = "falcon";
pub const H_WHOLE: &[&str] = &["h-whole-long", "h-whole-head"];
pub const H_START: &[&str] = &["h-start-head", "h-start-text"];
pub const H_INSIDE: &[&str] = &["h-inside-head", "h-inside-text"];
/// SR7f (rule i): an attachment's name typed as it reads; its two digits "07" are a small word (SA1): they decide no match but must
/// score. i-match (the OLDEST) holds receipt-2024-07.pdf, i-other-1 and i-other-2 (newer) the same name with another month.
pub const ATTACHED: &str = "receipt-2024-07";
pub const I_MATCH: &[&str] = &["i-match"];
/// SR7g (rule j, the lead's ruling 8): each search typed with and without a function word of the lists ("from" in English, "de" in
/// French): the same order and the same scores. The mails hold the function word in some subjects and texts and not in others; none
/// holds the content words with exactly the room the function word leaves (so the typed order's term is the same with and without it).
pub const J_PAIRS: [(&str, &str); 2] = [("receipt from kestrel", "receipt kestrel"), ("facture de lavande", "facture lavande")];
/// The attachments of rule i's mails: (mail id, file name).
pub const ATTACHMENTS: &[(&str, &str)] = &[("i-match", "receipt-2024-07.pdf"), ("i-other-1", "receipt-2024-08.pdf"), ("i-other-2", "receipt-2024-06.pdf")];
/// The matches of MAIN that hold every typed word whole.
pub fn whole_all() -> Vec<String> {
    let forms = forms_only();
    SHORT.iter().map(|s| s.to_string()).chain(letters().into_iter().filter(|l| !forms.contains(l))).collect()
}
/// SR3: letter-31 to letter-36: the owner's five words through forms only (consulting whole; at most ONE word only INSIDE a longer
/// word, as SA1 refuses a mail with two), far apart, in the order of five_far.
const FORMS_LETTERS: [[&str; 5]; 6] = [
    ["projects", "newsletter", "clients", "confirm", "consulting"],
    ["projects", "news", "clients", "confirmation", "consulting"],
    ["projects", "renewal", "clients", "firms", "consulting"],
    ["projects", "newsletters", "clients", "confirm", "consulting"],
    ["projects", "news", "clients", "confirmed", "consulting"],
    ["projects", "newsletter", "clients", "firms", "consulting"],
];
/// The mails each other query should show in its first three places (any order among the three).
pub const NAME_TOP: &[&str] = &["name-1", "name-2", "name-3"];
pub const PHRASE_TOP: &[&str] = &["phrase-1", "phrase-2", "phrase-3"];
pub const OTHER_ORDER_TOP: &[&str] = &["order-1", "order-2", "order-3"];
pub const SMALL_BETWEEN_TOP: &[&str] = &["small-1", "small-2", "small-3"];

/// The queries the measuring tool prints, with the count of CONTENT words each holds (the small word out), which the score's last term
/// divides by: (name, query, content words).
pub const QUERIES: &[(&str, &str, usize)] = &[("main", MAIN, 5), ("name", NAME, 2), ("phrase", PHRASE, 0), ("other-order", OTHER_ORDER, 3),
                                             ("small-between", SMALL_BETWEEN, 2)];

/// `n` filler words, the same every time.
fn filler(n: usize, start: usize) -> Vec<String> {
    (0..n).map(|i| FILLER[(start + i * 7) % FILLER.len()].to_string()).collect()
}

/// A long newsletter body: about 160 filler words with `words` set at the given places (each place a word index), far apart.
fn long_body(seed: usize, words: &[(usize, &str)]) -> String {
    let mut out = filler(160, seed);
    for (at, w) in words {
        out.insert((*at).min(out.len()), (*w).to_string());
    }
    out.join(" ") + "."
}

/// The five main words, far apart (25 places each), in an order that is NOT the typed one (the last first): no mail reaches
/// the near group by them.
fn five_far() -> Vec<(usize, &'static str)> {
    vec![(10, "project"), (35, "new"), (60, "client"), (85, "firm"), (110, "consulting")]
}

/// The corpus: (id, subject, sender name, body), oldest first.
pub fn mails() -> Vec<(String, String, String, String)> {
    let mut m: Vec<(String, String, String, String)> = Vec::new();
    let mut add = |id: &str, subject: &str, from: &str, body: String| m.push((id.to_string(), subject.to_string(), from.to_string(), body));
    // ---- the short mails about the main query (the oldest): close together, never in the typed order
    add("short-1", "Kickoff next Tuesday", "Lena Ortiz",
        "Our consulting firm has a new client. The project starts Tuesday and the client wants a short outline first.".into());
    add("short-2", "Re: the new client", "Paul Brand",
        "Can the firm take this project? It is consulting work for a new client, about two weeks.".into());
    add("short-3", "Project for a new client", "Rosa Lind", "The client asked our consulting firm for help.".into());
    add("short-4", "Question", "Ivo Stern", "A client of the firm wants a new project. Can your consulting team help?".into());
    // ---- the other queries' mails (older than the newsletters)
    add("name-1", "Notes", "Marta Vellani", "See the attached notes.".into());
    add("name-2", "Dinner", "Marta Vellani", "Friday at eight works for me.".into());
    add("name-3", "Fair", "Tom Reyes", "I met Marta Vellani at the fair and she sends her regards.".into());
    add("phrase-1", "Quarterly review dates", "Ana Field", "Please hold the second week.".into());
    add("phrase-2", "Re: quarterly review", "Ben Holt", "Room booked.".into());
    add("phrase-3", "Slides", "Cara Moss", "Before the quarterly review, send your slides.".into());
    add("order-1", "Today", "Dan Price", "The approval for the invoice budget came in today.".into());
    add("order-2", "Invoice approval", "Eva Park", "The budget is fine.".into());
    add("order-3", "Approval needed", "Finn Hale", "The invoice and the budget are attached.".into());
    add("small-1", "Day one", "Gus Webb", "Here is the plan for launch day.".into());
    add("small-2", "Launch plan", "Hana Cole", "Draft attached.".into());
    add("small-3", "Ready", "Ian Moor", "The launch plan is ready to read.".into());
    // ---- SR5 (rule g): four short mails about the subject that each LACK one of the five typed words (none of its forms either),
    // older than every newsletter: the owner typed a description, and his mail does not hold every word of it
    add("lack-1", "Our consulting firm and the client project", "Vera Lund", "The client project of our consulting firm starts in March; the brief is attached.".into());
    add("lack-2", "New client project", "Omar Diaz", "Our consulting team has a new client and the project starts in the spring.".into());
    add("lack-3", "A new client", "Kai Berg", "Our consulting firm has a new client from Monday.".into());
    add("lack-4", "New project for a client", "Rui Costa", "The firm has a new client and a project for the spring.".into());
    // ---- SR7f (rule i): three mails whose only typed words stand in an attachment's name (ATTACHMENTS), the one asked for the oldest
    add("i-match", "Papers", "Ada Roe", "Attached.".into());
    add("i-other-1", "Papers", "Ada Roe", "Attached.".into());
    add("i-other-2", "Papers", "Ada Roe", "Attached.".into());
    // ---- SR7g (rule j): the content words with the function word ("from", "de") in some subjects and texts, not in others
    add("j-1", "From the shop: receipt kestrel", "Ada Roe", "Attached.".into());
    add("j-2", "Kestrel receipt", "Ada Roe", "Two prints.".into());
    add("j-3", "Notes", "Ada Roe", "The receipt came from far away and then the kestrel flew.".into());
    add("j-4", "Receipt", "Ada Roe", "A kestrel.".into());
    add("jf-1", "Facture lavande de mai", "Ada Roe", "Ci-joint.".into());
    add("jf-2", "Lavande: la facture", "Ada Roe", "Merci.".into());
    add("jf-3", "Notes", "Ada Roe", "la facture de juin et la lavande.".into());
    // ---- SR7a (rule h): "falcon" whole in two OLDER mails, one of them a long text (the word once among 160 filler words)
    add("h-whole-long", "Weekly digest h", "Weekly Digest", long_body(40, &[(80, "falcon")]));
    add("h-whole-head", "Falcon count", "Ada Roe", "Seen at dawn.".into());
    // ---- the long newsletters (the newest): all five main words somewhere, far apart
    for i in 1..=30usize {
        let id = format!("letter-{i:02}");
        let mut words = five_far();
        let mut subject = format!("Weekly digest {i}");
        let mut from = "Weekly Digest".to_string();
        match i {
            // 11 to 15: one main word in the subject as well (the subject counts for the order)
            11..=12 => subject = format!("New this week {i}"),
            13..=15 => subject = format!("Project notes {i}"),
            // 16 to 18: a sender's name that starts with "new"
            16..=18 => from = "Newbury Weekly".to_string(),
            // 19 to 22: "new" only as the start of a longer word: "newsletter" in place of "new"
            19..=22 => words[1] = (35, "newsletter"),
            // 23 to 25: "new" only inside a web address's word ("renewals"), the address split into words by the analyzer
            23..=25 => words[1] = (35, "https://renewals.example.test/offers"),
            // 26: the pair "consulting firm" side by side, the rest far apart
            // SR3: ONE entry, so the two words stand side by side (two entries at 110 and 111 left a filler word between them)
            26 => { words[3] = (110, "consulting firm"); words.remove(4); }
            _ => {}
        }
        // the other queries' words, far apart, in some newsletters (they are long and new, as the owner's)
        match i {
            5 | 7 => { words.push((130, "marta")); words.push((150, "vellani")); }
            8 | 9 => words.push((130, "quarterly review")),   // SR3: one entry, side by side (see 26)
            10 | 27 => { words.push((125, "invoice")); words.push((140, "approval")); words.push((155, "budget")); }
            12 | 28 => { words.push((128, "launch")); words.push((150, "plan")); }
            _ => {}
        }
        words.sort_by_key(|(at, _)| std::cmp::Reverse(*at));   // inserted from the end, so each place counts in the filler's own order
        add(&id, &subject, &from, long_body(i, &words));
    }
    // ---- SR3: six more newsletters (the newest), the main words through forms only (FORMS_LETTERS)
    for (k, forms) in FORMS_LETTERS.iter().enumerate() {
        let i = 31 + k;
        let mut words: Vec<(usize, &str)> = five_far().iter().zip(forms.iter()).map(|((at, _), f)| (*at, *f)).collect();
        words.sort_by_key(|(at, _)| std::cmp::Reverse(*at));
        add(&format!("letter-{i:02}"), &format!("Weekly digest {i}"), "Weekly Digest", long_body(i, &words));
    }
    // ---- SR7a (rule h): the forms of "falcon" in the NEWEST, short mails: a start ("falcons"), then inside ("gyrfalcon")
    add("h-start-head", "Falcons nesting", "Ada Roe", "Two pairs.".into());
    add("h-start-text", "Notes", "Ada Roe", "Two falcons nest here.".into());
    add("h-inside-head", "Gyrfalcon sighting", "Ada Roe", "One bird.".into());
    add("h-inside-text", "Notes", "Ada Roe", "A gyrfalcon flew by.".into());
    m
}

/// The index of the corpus: every mail inserted oldest first (`received_at_ms` 1000, 2000, ...), the index opened on the store.
pub fn corpus(tag: &str) -> (TempDir, TextIndex) {
    let dir = TempDir::new(tag);
    let store = open_store(&dir);
    let batch = mails().iter().enumerate()
        .map(|(i, (id, subject, from, body))| new_msg(msg(id, subject, from, "owner@example.test", 1_000 * (i as i64 + 1)), Some(body.as_str()), None))
        .collect();
    insert(&store, batch);
    // SR7f: rule i's attachments, their names only
    for (id, name) in ATTACHMENTS {
        add_attachment(&store, &format!("att-{id}"), id, name, None);
    }
    let index = TextIndex::open(&store, &dir.index()).unwrap();
    (dir, index)
}

/// The filler holds none of the typed words, whole or inside (a word of the filler that held "new" would make every newsletter
/// match "new" by the filler, not by the word placed on purpose).
pub fn filler_is_clean() -> bool {
    FILLER.iter().all(|f| TYPED.iter().all(|t| !f.contains(t)))
}

/// The rows one answer may list (docs/CONSTANTS.md).
pub fn rows() -> usize {
    constant("SEARCH_RANKED_MAX") as usize
}

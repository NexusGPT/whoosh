#![allow(dead_code)]
//! UNIT SR2 (the lead's order of 30 Nov 12:4x): a wider invented corpus for comparing ranking methods, kept beside tests/rank_corpus.
//! About 300 mails over two years: people who write often (a colleague, a client, a friend, a landlord, a recruiter, a finance
//! colleague), threads, bulk senders (a weekly digest of long newsletters, a shop, a bank, a parcel service, a school), short replies,
//! attachments' names. Every name, address and sentence is invented; nothing comes from the owner's mail. 31 queries in the shapes people
//! type, each with the mails expected first and one line saying why those are the right ones.
//! Read by tests/mail_corpus_check.rs (the corpus is as written) and examples/rank_compare.rs (the candidates and the measures).
use super::common::*;
use search_text::TextIndex;

pub const DAY_MS: i64 = 86_400_000;
/// Day 0 of the corpus (an invented clock); the corpus spans about 730 days.
pub const START_MS: i64 = 1_700_000_000_000;

/// (sender name, sender address).
pub type Who = (&'static str, &'static str);
pub const ILSE: Who = ("Ilse Marbeck", "ilse.marbeck@northwell.example");
pub const MARTA: Who = ("Marta Vellani", "marta.vellani@northwell.example");
pub const TAVI: Who = ("Tavi Quellmann", "tavi.quellmann@brightmoor.example");
pub const NOOR: Who = ("Noor Halvessen", "noor.halvessen@mailbox.example");
pub const BRAM: Who = ("Bram Osterlo", "bram@osterlo-lettings.example");
pub const CELIA: Who = ("Celia Dravenport", "celia.dravenport@kelvane.example");
pub const CIVIC: Who = ("Civic Office", "noreply@civic.example");
pub const SCHOOL: Who = ("Linden School", "office@lindenschool.example");
pub const DIGEST: Who = ("Weekly Digest", "digest@weeklydigest.example");
pub const SHOP: Who = ("Cartwell Shop", "offers@cartwell.example");
pub const BANK: Who = ("Fintory Bank", "statements@fintory.example");
pub const POST: Who = ("Pellwick Post", "notice@pellwick.example");
pub const OWEN: Who = ("Owen Tarrow", "owen.tarrow@mailbox.example");
pub const LIA: Who = ("Lia Brenner", "lia.brenner@mailbox.example");
pub const SAMI: Who = ("Sami Kordell", "sami.kordell@mailbox.example");

pub struct Mail {
    pub id: String,
    pub day: i64,
    pub minute: i64,
    pub name: &'static str,
    pub address: &'static str,
    pub subject: String,
    pub body: String,
    pub thread: String,
    /// (file name, extracted text)
    pub attachment: Option<(String, String)>,
}

impl Mail {
    /// received_at_ms
    pub fn at(&self) -> i64 {
        START_MS + self.day * DAY_MS + self.minute * 60_000
    }
    fn in_thread(mut self, t: &str) -> Mail {
        self.thread = t.to_string();
        self
    }
    fn with_file(mut self, name: &str, text: &str) -> Mail {
        self.attachment = Some((name.to_string(), text.to_string()));
        self
    }
}

fn mail(id: &str, day: i64, who: Who, subject: &str, body: &str) -> Mail {
    let minute = id.bytes().fold(7i64, |h, b| (h * 31 + i64::from(b)) % 1440);
    Mail { id: id.to_string(), day, minute, name: who.0, address: who.1, subject: subject.to_string(), body: body.to_string(), thread: format!("t-{id}"), attachment: None }
}

/// Filler words for the long mails: none holds a typed word of the queries, whole or inside (tests/mail_corpus_check.rs).
pub const FILLER: &[&str] = &["weather", "garden", "market", "river", "coffee", "travel", "season", "harbor", "orchard", "lantern", "meadow",
    "summit", "pebble", "cotton", "maple", "silver", "tunnel", "valley", "basket", "candle", "museum", "bridge", "violin", "pepper", "island",
    "castle", "window", "ladder", "marble", "copper", "saddle", "willow", "canyon", "glacier", "hollow", "jacket", "kettle", "mirror",
    "needle", "pillow", "rocket", "shovel", "timber", "velvet", "wagon", "yogurt", "zipper"];

/// The topics a long mail mentions: (words, side by side). Far topics put their words about 41 words apart.
pub const TOPICS: &[(&[&str], bool)] = &[
    (&["consulting", "firm", "client", "new", "project"], false),
    (&["budget", "review"], false),
    (&["flight", "tickets"], false),
    (&["heating"], false),
    (&["agenda"], false),
    (&["passport"], false),
    (&["contract", "renewal"], false),
    (&["team", "offsite"], false),
    (&["school", "trip", "permission", "form"], false),
    (&["lease", "apartment", "deposit", "return"], false),
    (&["ilse", "marbeck"], true),
    (&["marta", "vellani"], true),
    (&["brightmoor", "consulting"], true),
    (&["kelvane", "logistics"], true),
    (&["quarterly", "report"], true),
    (&["project", "kickoff"], true),
    (&["workshop", "invoice", "payment"], false),
    (&["dinner"], false),
    (&["rent"], false),
];

struct Lcg(u64);
impl Lcg {
    fn next(&mut self, n: usize) -> usize {
        self.0 = self.0.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        ((self.0 >> 33) as usize) % n
    }
}

/// A long body: `n` filler words (the same for the same seed) with the words of the topics `sets` placed in it.
fn long_body(seed: u64, n: usize, sets: &[usize]) -> String {
    let mut r = Lcg(seed);
    let mut words: Vec<String> = (0..n).map(|_| FILLER[r.next(FILLER.len())].to_string()).collect();
    let mut put: Vec<(usize, String)> = Vec::new();
    for (c, s) in sets.iter().enumerate() {
        let (list, together) = TOPICS[*s];
        let start = 12 + 47 * c;
        // SR3: words side by side are ONE entry (two entries at start and start + 1 left a filler word between them)
        if together {
            put.push((start, list.join(" ")));
            continue;
        }
        for (j, w) in list.iter().enumerate() {
            put.push(((start + 41 * j) % n, w.to_string()));
        }
    }
    // inserted from the last place to the first, so each entry lands before the filler word at its place
    put.sort_by(|a, b| b.0.cmp(&a.0));
    for (at, w) in put {
        words.insert(at.min(words.len()), w);
    }
    words.join(" ") + "."
}

/// Each (day, subject, body) of one sender, the id `<prefix>-<day>`, the body followed by `sign`.
fn from_list(out: &mut Vec<Mail>, prefix: &str, who: Who, sign: &str, list: &[(i64, &str, &str)]) {
    for (day, subject, body) in list {
        out.push(mail(&format!("{prefix}-{day}"), *day, who, subject, &format!("{body}{sign}")));
    }
}

/// Change the mail `id` (it must exist).
fn edit(out: &mut Vec<Mail>, id: &str, f: impl FnOnce(Mail) -> Mail) {
    let i = out.iter().position(|m| m.id == id).unwrap_or_else(|| panic!("no mail {id}"));
    let m = out.remove(i);
    out.insert(i, f(m));
}

const MONTHS: [&str; 12] = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

/// The corpus, oldest first.
pub fn mails() -> Vec<Mail> {
    let mut out: Vec<Mail> = Vec::new();
    let o = &mut out;
    from_list(o, "ilse", ILSE, "\n\nIlse Marbeck\nNorthwell", &[
        (30, "Welcome aboard", "Good to have you with us. Your desk is by the window."),
        (80, "Cost sheet template", "Here is the cost sheet template we use every quarter."),
        (150, "Parking passes", "The parking passes are at the front desk."),
        (220, "Budget for the winter party", "The budget for the winter party is small this year; ideas welcome."),
        (300, "Agenda for Monday", "Short agenda: hiring, the move, the coffee machine."),
        (350, "Training dates", "The training dates are in the shared calendar."),
        (400, "Q3 budget review", "Hi, the budget review for Q3 is set for Thursday. Can you bring the cost sheet?"),
        (402, "Re: Q3 budget review", "Moved to Friday morning. The review takes an hour."),
        (405, "Re: Q3 budget review", "Notes from the budget review are attached."),
        (450, "Office move", "We move to the third floor on the 4th."),
        (500, "Holiday rota", "Please add your days to the holiday rota."),
        (560, "Printer on floor three", "The printer on floor three works again."),
        (620, "Budget questions", "Two questions on the budget lines for travel."),
        (650, "Team offsite in October", "We plan the offsite for the whole team at the lake house. Two nights."),
        (690, "Budget for the spring fair", "The budget for the spring fair is approved. Spend it wisely."),
        (700, "Lunch on Thursday?", "Lunch on Thursday at the corner place?"),
        (711, "Marta Vellani joins on Monday", "Marta Vellani joins the finance group on Monday; say hello."),
    ]);
    edit(o, "ilse-400", |m| m.in_thread("t-q3"));
    edit(o, "ilse-402", |m| m.in_thread("t-q3"));
    edit(o, "ilse-405", |m| m.in_thread("t-q3").with_file("budget-review-notes.pdf", "Totals per group and the open questions."));
    from_list(o, "marta", MARTA, "\n\nMarta Vellani\nFinance, Northwell", &[
        (100, "Hello from finance", "I take over the expense claims from next week."),
        (260, "Expense claims", "Claims after the 20th go to the month after."),
        (403, "Re: Q3 budget review", "I can join the review after ten."),
        (480, "Card limits", "The card limits went up for the sales group."),
        (640, "Quarterly report draft", "The draft is attached; comments by Wednesday."),
        (695, "Receipts for October", "Please send the receipts for October by Friday."),
        (699, "Agenda for the board meeting", "The agenda for the board meeting is attached."),
    ]);
    edit(o, "marta-403", |m| m.in_thread("t-q3"));
    edit(o, "marta-640", |m| m.with_file("quarterly-report-draft.docx", "Revenue, costs, outlook."));
    edit(o, "marta-699", |m| m.with_file("board-agenda.pdf", "Minutes, accounts, next steps."));
    from_list(o, "tavi", TAVI, "\n\nTavi Quellmann\nBrightmoor Consulting", &[
        (520, "Call on Tuesday", "Can we move our call to Tuesday at three?"),
        (545, "Slides for the steering group", "The slides for the steering group are in the shared folder."),
        (600, "Invoice 2025-114 for the workshop", "Please find the invoice for the workshop attached. Payment within thirty days."),
        (615, "Thanks for Thursday", "Thanks for Thursday; everyone liked the session."),
        (640, "A new client for us", "Our consulting firm signed a new client this week. The project starts in May and I would like you on it."),
        (655, "Re: A new client for us", "The client wants the project plan by Friday. Our firm can share the template."),
        (665, "Project kickoff on Monday", "Kickoff at nine at our office; coffee from half past eight."),
        (680, "Room for the workshop", "We booked the large room for the workshop."),
        (698, "Invoice 2025-131", "The second invoice, for the review days, is attached."),
        (712, "Call with Ilse", "Ilse Marbeck will join our call on Wednesday."),
    ]);
    edit(o, "tavi-600", |m| m.with_file("invoice-2025-114.pdf", "Workshop, two days, total due."));
    edit(o, "tavi-640", |m| m.in_thread("t-newclient"));
    edit(o, "tavi-655", |m| m.in_thread("t-newclient"));
    edit(o, "tavi-698", |m| m.with_file("invoice-2025-131.pdf", "Review days, total due."));
    from_list(o, "noor", NOOR, "\n\nNoor", &[
        (60, "Coffee soon?", "Free on Sunday for a coffee?"),
        (200, "Dinner on Saturday?", "Dinner on Saturday at eight? I cook."),
        (330, "The book you lent me", "I finally read the book you lent me. Loved it."),
        (470, "Birthday", "Thanks for the flowers!"),
        (520, "Dinner at our place", "Dinner at our place on the 14th, bring nothing."),
        (590, "Lisbon in June?", "Shall we do Lisbon in June? I can look at flights."),
        (610, "Flight tickets for Lisbon", "I booked the flight tickets; yours is attached."),
        (630, "Hotel in Lisbon", "The hotel is near the river; check-in after two."),
        (705, "Dinner next Friday", "Dinner next Friday with the others? My place."),
        (708, "Photos from the weekend", "Here are the photos from the weekend."),
    ]);
    edit(o, "noor-610", |m| m.with_file("tickets-lisbon.pdf", "Two seats, outbound and return flight."));
    let bram_sign = "\n\nBram Osterlo\nOsterlo Lettings";
    for k in 0..8i64 {
        let day = 402 + 40 * k;
        let month = MONTHS[((k + 2) % 12) as usize];
        o.push(mail(&format!("bram-rent-{k}"), day, BRAM, &format!("Rent for {month}"), &format!("A reminder that the rent for {month} is due on the first.{bram_sign}")));
    }
    from_list(o, "bram", BRAM, bram_sign, &[
        (480, "The new layout", "As we discussed, here it is."),
        (560, "Heating repair on Monday", "The plumber comes on Monday morning to fix the heating."),
        (563, "Re: Heating repair on Monday", "The heating works again; tell me if the radiator in the hall stays cold."),
        (660, "Contract renewal", "The lease contract ends in June; the renewal form is attached."),
        (702, "Your deposit", "The deposit for the flat lease will be returned in full by the end of the month."),
    ]);
    edit(o, "bram-480", |m| m.with_file("floorplan-v2.pdf", "Kitchen, living room, two bedrooms."));
    edit(o, "bram-560", |m| m.in_thread("t-heat"));
    edit(o, "bram-563", |m| m.in_thread("t-heat"));
    edit(o, "bram-660", |m| m.with_file("renewal-form.pdf", "Tenant, address, term."));
    from_list(o, "celia", CELIA, "\n\nCelia Dravenport\nKelvane Logistics", &[
        (300, "A role you may like", "We have a planning role open in our harbour office."),
        (330, "Re: A role you may like", "Great, I will send the details on Monday."),
        (420, "Interview slots", "Three interview slots next week; pick one."),
        (480, "Interview feedback", "The panel liked your answers on routing."),
        (560, "Offer letter", "The offer letter is attached."),
        (640, "Still interested?", "A fresh opening came up; still interested?"),
        (685, "Coffee next week", "Coffee next week to catch up?"),
        (694, "Two openings", "Two openings in planning; details attached."),
    ]);
    edit(o, "celia-560", |m| m.with_file("offer-letter.pdf", "Salary, start date, notice period."));
    edit(o, "celia-694", |m| m.with_file("openings.pdf", "Planner, senior planner."));
    o.push(mail("civic-540", 540, CIVIC, "Passport renewal appointment", "Your appointment to renew your passport is on 12 May at the civic office. Bring a photo."));
    o.push(mail("school-600", 600, SCHOOL, "School trip: permission form", "Please sign the permission form for the trip to the coast and return it by Friday."));
    for k in 0..12i64 {
        o.push(mail(&format!("school-letter-{k:02}"), 380 + 28 * k, SCHOOL, &format!("Linden School letter {}", k + 1), &long_body(500 + k as u64, 200, &[8, 4])));
    }
    for k in 0..24i64 {
        let total = 2023 * 12 + 11 + k;
        let (y, m) = (total / 12, total % 12 + 1);
        o.push(mail(&format!("bank-{y}-{m:02}"), 17 + k * 304 / 10, BANK, &format!("Your statement for {} {y}", MONTHS[(m - 1) as usize]),
                    "Your statement is attached. Payments and fees are listed inside.")
            .with_file(&format!("statement-{y}-{m:02}.pdf"), "Balance, payments, fees."));
    }
    for k in 0..104i64 {
        let ku = k as usize;
        let mut sets = vec![ku % 19, (ku * 5 + 3) % 19, (ku * 11 + 7) % 19, (ku * 13 + 1) % 19];
        sets.dedup();
        let mut body = long_body(1000 + k as u64, 260, &sets);
        if k % 3 == 0 {
            body.push_str(" This issue is sponsored by Fintory Bank.");
        }
        o.push(mail(&format!("digest-{k:03}"), 3 + 7 * k, DIGEST, &format!("The weekly digest, issue {}", k + 1), &body));
    }
    let offers: [(&str, &str); 5] = [("New arrivals: bramble jam and more", "Fresh bramble jam, new honey and new teas."),
        ("Heating pads, a fifth off", "Heating pads and warm socks for the cold months."), ("Dinner sets for the season", "Dinner sets, glasses and table linen."),
        ("Passport covers and travel bags", "Passport covers, travel bags and labels."), ("Last days of the sale", "The sale ends on Sunday.")];
    for k in 0..40i64 {
        let (subject, line) = offers[(k % 5) as usize];
        o.push(mail(&format!("shop-{k:02}"), 290 + 11 * k, SHOP, subject,
                    &format!("{line} Browse at https://cartwell.example/offers/{k}. Your invoice and payment details are in your account. To stop these mails, change your settings.")));
    }
    for k in 0..20i64 {
        o.push(mail(&format!("post-{k:02}"), 200 + 26 * k, POST, "Your parcel is on its way", &format!("Parcel {k} arrives tomorrow. Track it at https://pellwick.example/track/{k}.")));
    }
    let people = [OWEN, LIA, SAMI];
    let subjects = ["Quick note", "Re: Saturday", "Question", "Following up", "Small thing"];
    let bodies = ["Thanks, got it.", "Please confirm the time.", "See you then.", "The current plan works for me.", "Sending the information now.", "Can you please call me back?"];
    for k in 0..30usize {
        o.push(mail(&format!("short-{k:02}"), 20 + 23 * k as i64, people[k % 3], subjects[k % 5], bodies[k % 6]));
    }
    out.sort_by(|a, b| a.at().cmp(&b.at()).then(a.id.cmp(&b.id)));
    out
}

/// One query: its shape, the typed text, the mails expected first (any of them counts as the first expected), why, and whether the
/// expected mails lack one typed word (found only when a mail lacking one word is allowed).
pub struct Query {
    pub shape: &'static str,
    pub text: &'static str,
    pub want: Vec<String>,
    pub why: &'static str,
    pub lacks_one: bool,
}

/// The `n` newest mails sent by `who`.
pub fn newest_from(mails: &[Mail], who: Who, n: usize) -> Vec<String> {
    let mut from: Vec<&Mail> = mails.iter().filter(|m| m.address == who.1).collect();
    from.sort_by(|a, b| b.at().cmp(&a.at()));
    from.into_iter().take(n).map(|m| m.id.clone()).collect()
}

fn ids(list: &[&str]) -> Vec<String> {
    list.iter().map(|s| s.to_string()).collect()
}

/// The 31 queries.
pub fn queries(mails: &[Mail]) -> Vec<Query> {
    let q = |shape, text, want: Vec<String>, why| Query { shape, text, want, why, lacks_one: false };
    let mut out = vec![
        q("person", "ilse marbeck", newest_from(mails, ILSE, 2), "a person's name: the mails that person sent, newest first; others only name the person"),
        q("person", "tavi", newest_from(mails, TAVI, 2), "a first name alone: the mails that person sent, newest first"),
        q("person", "noor halvessen", newest_from(mails, NOOR, 2), "a person's name: the mails that person sent, newest first"),
        q("person", "marbeck", newest_from(mails, ILSE, 2), "a family name alone: the mails that person sent, newest first"),
        q("person", "bram", newest_from(mails, BRAM, 2), "a first name: that person's mails; the shop's 'bramble' only starts with it"),
        q("person", "marta vellani", newest_from(mails, MARTA, 2), "the lead's rule (30 Nov): a mail from the person before a mail that names the person"),
        q("company", "brightmoor", newest_from(mails, TAVI, 2), "a company: the mails from its address, newest first; digests only name it"),
        q("company", "kelvane logistics", newest_from(mails, CELIA, 2), "a company: the mails from its people, newest first; digests only name it"),
        q("company", "fintory", newest_from(mails, BANK, 2), "a company: its own mails, newest first; a third of the digests name it as a sponsor"),
        q("name and word", "ilse budget", ids(&["ilse-690"]), "the person's newest mail on that subject (the word in its subject)"),
        q("name and word", "noor dinner", ids(&["noor-705"]), "the person's newest mail on that subject"),
        q("name and word", "bram heating", ids(&["bram-563", "bram-560"]), "the person's thread on that subject"),
        q("one word", "invoice", ids(&["tavi-698", "tavi-600"]), "the mails whose subject is an invoice, newest first; the shop names invoices in a footer only"),
        q("one word", "rent", ids(&["bram-rent-7"]), "the newest rent reminder; 'current' and 'parent' only hold the letters"),
        q("one word", "passport", ids(&["civic-540"]), "the one mail about the owner's passport; the shop and the digests only mention passports"),
        q("one word", "heating", ids(&["bram-563", "bram-560"]), "the heating repair thread; the shop sells heating pads"),
        q("one word", "agenda", ids(&["marta-699"]), "the newest mail whose subject is an agenda"),
        q("two words", "budget review", ids(&["ilse-405", "marta-403", "ilse-402", "ilse-400"]), "the thread named 'Q3 budget review'"),
        q("two words", "flight tickets", ids(&["noor-610"]), "the mail whose subject is the flight tickets"),
        q("two words", "contract renewal", ids(&["bram-660"]), "the mail whose subject is the contract renewal"),
        q("two words", "team offsite", ids(&["ilse-650"]), "the mail whose subject is the team offsite"),
        q("three or more", "consulting firm client new project", ids(&["tavi-640", "tavi-655"]), "the owner's shape: the two short mails about a new client's project; digests hold the five words far apart"),
        q("three or more", "workshop invoice payment", ids(&["tavi-600"]), "the invoice for the workshop with its payment terms"),
        q("three or more", "school trip permission form", ids(&["school-600"]), "the school's mail asking for the trip's permission form; its letters hold the words far apart"),
        Query { shape: "three or more", text: "lease apartment deposit return", want: ids(&["bram-702"]), lacks_one: true,
                why: "the one mail about returning the deposit; it says 'flat', not 'apartment', so it lacks one typed word" },
        q("phrase", "\"quarterly report\"", ids(&["marta-640"]), "the quarterly report's draft; digests hold the phrase inside long texts"),
        q("phrase", "\"project kickoff\"", ids(&["tavi-665"]), "the mail whose subject is the project kickoff"),
        q("attachment", "statement-2025-06", ids(&["bank-2025-06"]), "the attachment's name typed as it reads"),
        q("attachment", "floorplan", ids(&["bram-480"]), "the word stands only in an attachment's name"),
        q("typing fault", "pasport", ids(&["civic-540"]), "'passport' with one letter missing"),
        q("typing fault", "quelmann", newest_from(mails, TAVI, 2), "'Quellmann' with one letter missing: the mails that person sent"),
    ];
    out.retain(|q| !q.want.is_empty());
    out
}

/// The index of the corpus: every mail inserted oldest first, its attachment added, the index opened on the store.
pub fn corpus(tag: &str) -> (TempDir, TextIndex, Vec<Mail>) {
    let dir = TempDir::new(tag);
    let store = open_store(&dir);
    let all = mails();
    let batch = all.iter().map(|m| {
        let mut message = msg(&m.id, &m.subject, m.name, "owner@example.test", m.at());
        message.from_address = m.address.to_string();
        message.thread_id = m.thread.clone();
        new_msg(message, Some(m.body.as_str()), None)
    }).collect();
    insert(&store, batch);
    for m in &all {
        if let Some((name, text)) = &m.attachment {
            add_attachment(&store, &format!("att-{}", m.id), &m.id, name, Some(text));
        }
    }
    let index = TextIndex::open(&store, &dir.index()).unwrap();
    (dir, index, all)
}

/// The rows one answer may list (docs/CONSTANTS.md).
pub fn rows() -> usize {
    constant("SEARCH_RANKED_MAX") as usize
}

/// The typed words of every query: letters and digits, lower case (the analyzer's split).
pub fn typed_words(queries: &[Query]) -> Vec<String> {
    let mut out: Vec<String> = Vec::new();
    for q in queries {
        for w in q.text.split(|c: char| !c.is_alphanumeric()).filter(|w| !w.is_empty()) {
            let w = w.to_lowercase();
            if !out.contains(&w) {
                out.push(w);
            }
        }
    }
    out
}

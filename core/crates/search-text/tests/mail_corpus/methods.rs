#![allow(dead_code)]
//! UNIT SR3 (the lead's order of 30 Nov, after SR2): the ranking candidates and the numbers-only mode for a real index, shared by
//! examples/rank_compare.rs and tests/rank_index_mode.rs (included by path; no product line).
//!
//! - `open_view`: the index folder through `ReadOnlyDir`, a directory wrapper that refuses every write and delete, takes no lock file
//!   (its lock is an object in memory) and watches nothing; the reader reloads by hand only.
//! - `today_mirror`: today's matching and score (query.rs walk_forms, docs_of, meet, SA1's inside rule, together_gaps, score_for),
//!   written again here because a real index comes without its store and `search_ranked` needs one. It knows no small word (the lists
//!   are not exported) and no quoted phrase. tests/rank_index_mode.rs checks it gives the product's scores, mail by mail, on both
//!   invented corpora.
//! - The candidates (SR2's T1 to T3, and SR3's T4, T5 and P): `Cand`, `rank`.
//! - `index_report`: the lead's `--index <folder>` mode: NUMBERS ONLY.
use std::collections::{HashMap, HashSet};
use std::io::Write;
use std::path::{Path, PathBuf};
use std::sync::Arc;
use tantivy::directory::error::{DeleteError, LockError, OpenReadError, OpenWriteError};
use tantivy::directory::{Directory, DirectoryLock, FileHandle, Lock, MmapDirectory, WatchCallback, WatchHandle, WritePtr};
use tantivy::fieldnorm::FieldNormReader;
use tantivy::postings::{Postings, TermInfo};
use tantivy::schema::{Field, FieldType, IndexRecordOption, Value};
use tantivy::tokenizer::{AsciiFoldingFilter, LowerCaser, RemoveLongFilter, SimpleTokenizer, TextAnalyzer, TokenStream};
use tantivy::{DocAddress, DocSet, Index, ReloadPolicy, Searcher, TantivyDocument, Term, TERMINATED};

pub type Doc = (u32, u32);

// ---------------------------------------------------------------- the read-only directory

/// The index folder, read only: no write, no delete, no lock file, no watch.
#[derive(Clone, Debug)]
pub struct ReadOnlyDir(MmapDirectory);

fn refused(path: &Path) -> std::io::Error {
    std::io::Error::new(std::io::ErrorKind::PermissionDenied, format!("read only: {}", path.display()))
}

impl Directory for ReadOnlyDir {
    fn get_file_handle(&self, path: &Path) -> Result<Arc<dyn FileHandle>, OpenReadError> {
        self.0.get_file_handle(path)
    }
    fn delete(&self, path: &Path) -> Result<(), DeleteError> {
        Err(DeleteError::IoError { io_error: Arc::new(refused(path)), filepath: path.to_path_buf() })
    }
    fn exists(&self, path: &Path) -> Result<bool, OpenReadError> {
        self.0.exists(path)
    }
    fn open_write(&self, path: &Path) -> Result<WritePtr, OpenWriteError> {
        Err(OpenWriteError::IoError { io_error: Arc::new(refused(path)), filepath: path.to_path_buf() })
    }
    fn atomic_read(&self, path: &Path) -> Result<Vec<u8>, OpenReadError> {
        self.0.atomic_read(path)
    }
    fn atomic_write(&self, path: &Path, _data: &[u8]) -> std::io::Result<()> {
        Err(refused(path))
    }
    fn sync_directory(&self) -> std::io::Result<()> {
        Ok(())
    }
    /// No lock file: the lock is an object in memory (the reader takes META_LOCK while it opens the segments, tantivy reader/mod.rs:204).
    fn acquire_lock(&self, _lock: &Lock) -> Result<DirectoryLock, LockError> {
        Ok(DirectoryLock::from(Box::new(())))
    }
    fn watch(&self, _watch_callback: WatchCallback) -> tantivy::Result<WatchHandle> {
        Ok(WatchHandle::empty())
    }
}

// ---------------------------------------------------------------- the view

/// The four fields BM25F reads, in this order (FROM, SUBJECT, BODY, ATTACHMENTS).
pub const FROM: usize = 0;
pub const SUBJECT: usize = 1;
pub const BODY: usize = 2;
pub const ATTACHMENTS: usize = 3;
/// The product's searchable fields in its order (schema.rs Fields::searchable): subject, from, to, body, attachments.
const FIVE: [&str; 5] = ["subject", "from", "to", "body", "attachments"];
const TO5: usize = 2;
const BODY5: usize = 3;
/// The fields the lead names for a real index; each must be there.
const NEEDED: [&str; 8] = ["id", "rowid", "stamp", "subject", "from", "to", "body", "attachments"];

pub struct View {
    pub searcher: Searcher,
    pub id: Field,
    pub four: [Field; 4],
    pub five: [Field; 5],
    pub norms: Vec<Vec<FieldNormReader>>,
    pub n: f64,
    pub avg: [f64; 4],
    /// Each live mail's rowid (the store's row, the order mails were stored in).
    pub rowid: HashMap<Doc, u64>,
    /// Every rowid, highest first (the place of a rowid is its rank from the newest stored).
    pub rowids_desc: Vec<u64>,
}

/// The index in `folder`, read only; Err(code) with the code the report prints: 30 the folder does not open as an index, 31 a field the
/// lead names is absent, 32 the body or the subject keeps no positions.
pub fn open_view(folder: &Path) -> Result<View, u32> {
    let Ok(dir) = MmapDirectory::open(folder) else { return Err(30) };
    let Ok(index) = Index::open(ReadOnlyDir(dir)) else { return Err(30) };
    let schema = index.schema();
    let mut fields = HashMap::new();
    for name in NEEDED {
        let Ok(f) = schema.get_field(name) else { return Err(31) };
        fields.insert(name, f);
    }
    for name in ["subject", "body"] {
        let positions = match schema.get_field_entry(fields[name]).field_type() {
            FieldType::Str(o) => o.get_indexing_options().is_some_and(|i| matches!(i.index_option(), IndexRecordOption::WithFreqsAndPositions)),
            _ => false,
        };
        if !positions {
            return Err(32);
        }
    }
    let reader: tantivy::IndexReader = match index.reader_builder().reload_policy(ReloadPolicy::Manual).try_into() {
        Ok(r) => r,
        Err(_) => return Err(30),
    };
    let searcher = reader.searcher();
    let four = [fields["from"], fields["subject"], fields["body"], fields["attachments"]];
    let five = FIVE.map(|name| fields[name]);
    let n = searcher.num_docs() as f64;
    let mut avg = [0.0; 4];
    let mut norms = Vec::new();
    let mut rowid = HashMap::new();
    for (i, f) in four.iter().enumerate() {
        let total: u64 = searcher.segment_readers().iter().map(|s| s.inverted_index(*f).map(|ii| ii.total_num_tokens()).unwrap_or(0)).sum();
        avg[i] = total as f64 / n.max(1.0);
    }
    for (s, seg) in searcher.segment_readers().iter().enumerate() {
        let Ok(list) = four.iter().map(|f| seg.get_fieldnorms_reader(*f)).collect::<Result<Vec<_>, _>>() else { return Err(32) };
        norms.push(list);
        let Ok(col) = seg.fast_fields().u64("rowid") else { return Err(31) };
        for doc in 0..seg.max_doc() {
            if seg.is_deleted(doc) {
                continue;
            }
            if let Some(r) = col.first(doc) {
                rowid.insert((s as u32, doc), r);
            }
        }
    }
    let mut rowids_desc: Vec<u64> = rowid.values().copied().collect();
    rowids_desc.sort_unstable_by(|a, b| b.cmp(a));
    Ok(View { searcher, id: fields["id"], four, five, norms, n, avg, rowid, rowids_desc })
}

impl View {
    pub fn len_of(&self, d: Doc, f: usize) -> f64 {
        f64::from(self.norms[d.0 as usize][f].fieldnorm(d.1))
    }
    /// The place of the mail's rowid from the highest (0: the last stored).
    pub fn rowid_rank(&self, d: Doc) -> usize {
        let r = self.rowid.get(&d).copied().unwrap_or(0);
        self.rowids_desc.partition_point(|x| *x > r)
    }
    /// Every stored id and its mail (the invented corpora only: the report never reads an id).
    pub fn addresses(&self) -> HashMap<String, Doc> {
        let mut out = HashMap::new();
        for (s, seg) in self.searcher.segment_readers().iter().enumerate() {
            for doc in 0..seg.max_doc() {
                if seg.is_deleted(doc) {
                    continue;
                }
                let stored: TantivyDocument = self.searcher.doc(DocAddress::new(s as u32, doc)).unwrap();
                if let Some(v) = stored.get_first(self.id).and_then(|v| v.as_str()) {
                    out.insert(v.to_string(), (s as u32, doc));
                }
            }
        }
        out
    }
}

// ---------------------------------------------------------------- typed words

pub fn analyzer() -> TextAnalyzer {
    // the product's analyzer (schema.rs register_analyzer): split on non-letters and non-digits, words over 40 bytes out, lower case, ASCII
    TextAnalyzer::builder(SimpleTokenizer::default()).filter(RemoveLongFilter::limit(40)).filter(LowerCaser).filter(AsciiFoldingFilter).build()
}

pub fn tokens(text: &str) -> Vec<String> {
    let mut a = analyzer();
    let mut st = a.token_stream(text);
    let mut out = Vec::new();
    while st.advance() {
        out.push(st.token().text.clone());
    }
    out
}

/// The quoted phrases and the text outside them (an unclosed quote runs to the end).
pub fn split(text: &str) -> (Vec<String>, String) {
    let (mut phrases, mut bare, mut cur, mut inside) = (Vec::new(), String::new(), String::new(), false);
    for c in text.chars() {
        if c == '"' {
            if inside {
                phrases.push(std::mem::take(&mut cur));
                bare.push(' ');
            }
            inside = !inside;
            continue;
        }
        if inside {
            cur.push(c);
        } else {
            bare.push(c);
        }
    }
    if inside && !cur.is_empty() {
        phrases.push(cur);
    }
    (phrases, bare)
}

/// The analyzer's words outside quotes, once each, in the typed order.
pub fn bare_words(text: &str) -> Vec<String> {
    let mut out: Vec<String> = Vec::new();
    for t in tokens(&split(text).1) {
        if !out.contains(&t) {
            out.push(t);
        }
    }
    out
}

/// The words a candidate scores: outside quotes and inside, once each.
pub fn scoring_words(text: &str) -> Vec<String> {
    let (phrases, bare) = split(text);
    let mut out: Vec<String> = Vec::new();
    for t in tokens(&bare).into_iter().chain(phrases.iter().flat_map(|p| tokens(p))) {
        if !out.contains(&t) {
            out.push(t);
        }
    }
    out
}

/// Restricted Damerau distance exactly 1 (one letter changed, missing, added, or two neighbours swapped): query.rs near_word's rule.
pub fn one_edit(a: &str, b: &str) -> bool {
    let (x, y): (Vec<char>, Vec<char>) = (a.chars().collect(), b.chars().collect());
    if x == y || x.len().abs_diff(y.len()) > 1 {
        return false;
    }
    if x.len() == y.len() {
        let d: Vec<usize> = (0..x.len()).filter(|&i| x[i] != y[i]).collect();
        return d.len() == 1 || (d.len() == 2 && d[1] == d[0] + 1 && x[d[0]] == y[d[1]] && x[d[1]] == y[d[0]]);
    }
    let (s, l) = if x.len() < y.len() { (&x, &y) } else { (&y, &x) };
    let i = (0..s.len()).find(|&i| s[i] != l[i]).unwrap_or(s.len());
    s[i..] == l[i + 1..]
}

// ---------------------------------------------------------------- today's order, written again (the mirror)

const WHOLE: u8 = 0;
const START: u8 = 1;
const INSIDE: u8 = 2;
const NEAR: u8 = 3;
const HEAD: u8 = 0;
const TEXT: u8 = 1;
/// The subject's and the sender's bits among the five fields.
const HEAD_BITS: u8 = 0b11;

#[derive(Clone)]
struct Form {
    seg: usize,
    field: usize,
    term: String,
    tier: u8,
    info: TermInfo,
}

type Found = HashMap<Doc, ((u8, u8), u8)>;

/// query.rs walk_forms, with the same limits (search_text::limits), allow_near on (run_ranked).
fn mirror_forms(v: &View, word: &str) -> Vec<Form> {
    use search_text::limits::{NEAR_EXPANSIONS_MAX, NEAR_MIN_CHARS, PREFIX_SCAN_MAX, SUBSTRING_EXPANSIONS_MAX, SUBSTRING_MIN_CHARS, SUBSTRING_SCAN_MAX};
    let wide = word.chars().count() >= SUBSTRING_MIN_CHARS;
    let w = word.as_bytes();
    let near_on = word.chars().count() >= NEAR_MIN_CHARS;
    let mut near: Vec<Form> = Vec::new();
    let mut located: Vec<Form> = Vec::new();
    let mut scanned = 0usize;
    for (s, seg) in v.searcher.segment_readers().iter().enumerate() {
        for (f, field) in v.five.iter().enumerate() {
            let inv = seg.inverted_index(*field).unwrap();
            let dict = inv.terms();
            if !wide {
                if let Some(info) = dict.get(w).unwrap() {
                    located.push(Form { seg: s, field: f, term: word.to_string(), tier: WHOLE, info });
                }
                continue;
            }
            let mut starts = dict.range().ge(w).into_stream().unwrap();
            let mut read = 0usize;
            while read < PREFIX_SCAN_MAX && starts.advance() {
                read += 1;
                let key = starts.key();
                if !key.starts_with(w) {
                    break;
                }
                if let Ok(k) = std::str::from_utf8(key) {
                    located.push(Form { seg: s, field: f, term: k.to_string(), tier: if k == word { WHOLE } else { START }, info: starts.value().clone() });
                }
            }
        }
    }
    if !wide {
        return located;
    }
    for (s, seg) in v.searcher.segment_readers().iter().enumerate() {
        for (f, field) in v.five.iter().enumerate() {
            if f == TO5 {
                continue;
            }
            let inv = seg.inverted_index(*field).unwrap();
            let mut all = inv.terms().stream().unwrap();
            while scanned < SUBSTRING_SCAN_MAX && all.advance() {
                scanned += 1;
                let key = all.key();
                if near_on && located.is_empty() && key.len() + 4 >= w.len() && key.len() <= w.len() + 4 {
                    if let Ok(k) = std::str::from_utf8(key) {
                        if one_edit(word, k) {
                            near.push(Form { seg: s, field: f, term: k.to_string(), tier: NEAR, info: all.value().clone() });
                        }
                    }
                }
                if key.len() <= w.len() || key.starts_with(w) || !key.windows(w.len()).any(|x| x == w) {
                    continue;
                }
                if let Ok(k) = std::str::from_utf8(key) {
                    located.push(Form { seg: s, field: f, term: k.to_string(), tier: INSIDE, info: all.value().clone() });
                }
            }
        }
    }
    if located.is_empty() && !near.is_empty() {
        let mut held: HashMap<String, u64> = HashMap::new();
        for l in &near {
            *held.entry(l.term.clone()).or_default() += u64::from(l.info.doc_freq);
        }
        let mut words: Vec<(String, u64)> = held.into_iter().collect();
        words.sort_by(|a, b| b.1.cmp(&a.1).then(a.0.cmp(&b.0)));
        let kept: HashSet<String> = words.into_iter().take(NEAR_EXPANSIONS_MAX).map(|(t, _)| t).collect();
        near.retain(|l| kept.contains(&l.term));
        return near;
    }
    let kept: HashSet<String> = {
        let mut words: Vec<(u8, String)> = located.iter().map(|l| (l.tier, l.term.clone())).collect();
        words.sort_by(|a, b| a.0.cmp(&b.0).then(a.1.len().cmp(&b.1.len())).then(a.1.cmp(&b.1)));
        words.dedup();
        words.into_iter().take(SUBSTRING_EXPANSIONS_MAX).map(|(_, t)| t).collect()
    };
    located.retain(|l| kept.contains(&l.term));
    located
}

/// query.rs docs_of.
fn mirror_docs(v: &View, forms: &[Form]) -> Found {
    let readers = v.searcher.segment_readers();
    let mut out = Found::new();
    for l in forms {
        let seg = &readers[l.seg];
        let place = if l.field <= 1 { HEAD } else { TEXT };
        let inv = seg.inverted_index(v.five[l.field]).unwrap();
        let mut p = inv.read_postings_from_terminfo(&l.info, IndexRecordOption::Basic).unwrap();
        let mut doc = p.doc();
        while doc != TERMINATED {
            if !seg.is_deleted(doc) {
                let e = out.entry((l.seg as u32, doc)).or_insert(((l.tier, place), 0));
                if (l.tier, place) < e.0 {
                    e.0 = (l.tier, place);
                }
                e.1 |= 1u8 << l.field;
            }
            doc = p.advance();
        }
    }
    out
}

/// query.rs meet.
fn meet(found: Found, matched: &mut Option<Found>) {
    *matched = Some(match matched.take() {
        None => found,
        Some(prev) => prev.into_iter().filter_map(|(d, (k, m))| found.get(&d).map(|(k2, m2)| (d, (k.max(*k2), m | *m2)))).collect(),
    });
}

/// query.rs places_in, together_in (with each content word's room `gaps`) and near_in, as together_gaps groups them.
fn mirror_groups(v: &View, per_word: &[Vec<Form>], gaps: &[u32], matched: &Found) -> HashMap<Doc, u8> {
    let mut out: HashMap<Doc, u8> = HashMap::new();
    let n = per_word.len();
    for (field5, together_group, near_group) in [(0usize, 4u8, 2u8), (BODY5, 3u8, 1u8)] {
        let mut places: HashMap<Doc, Vec<Vec<u32>>> = HashMap::new();
        for (w, forms) in per_word.iter().enumerate() {
            for l in forms.iter().filter(|l| l.field == field5) {
                let seg = &v.searcher.segment_readers()[l.seg];
                let inv = seg.inverted_index(v.five[field5]).unwrap();
                let mut p = inv.read_postings_from_terminfo(&l.info, IndexRecordOption::WithFreqsAndPositions).unwrap();
                let mut buf = Vec::new();
                let mut doc = p.doc();
                while doc != TERMINATED {
                    let d = (l.seg as u32, doc);
                    if matched.contains_key(&d) {
                        buf.clear();
                        p.positions(&mut buf);
                        places.entry(d).or_insert_with(|| vec![Vec::new(); n])[w].extend_from_slice(&buf);
                    }
                    doc = p.advance();
                }
            }
        }
        for (d, mut lists) in places {
            for l in lists.iter_mut() {
                l.sort_unstable();
                l.dedup();
            }
            if lists.iter().any(|l| l.is_empty()) {
                continue;
            }
            let together = lists[0].iter().any(|&p| {
                let mut at = vec![p];
                for (l, &gap) in lists.iter().zip(gaps).skip(1) {
                    at = l.iter().copied().filter(|&q| at.iter().any(|&a| q > a && q - a <= gap)).collect();
                    if at.is_empty() {
                        return false;
                    }
                }
                true
            });
            let near = lists[0].iter().any(|&p| {
                let mut at = p;
                for l in &lists[1..] {
                    let next = l.partition_point(|&x| x <= at);
                    let Some(&q) = l.get(next) else { return false };
                    at = q;
                }
                at - p <= search_text::limits::SEARCH_NEAR_WINDOW
            });
            let g = if together { together_group } else if near { near_group } else { continue };
            let e = out.entry(d).or_insert(0);
            if g > *e {
                *e = g;
            }
        }
    }
    out
}

/// query.rs score_for.
pub fn score_for(words: usize, group: u8, heads: u8, (tier, place): (u8, u8)) -> f64 {
    let a149 = f64::from(6 - (i32::from(tier) * 2 + i32::from(place)));
    if words < 2 {
        return a149;
    }
    f64::from(group) * 10.0 + a149 + f64::from(heads.min(words as u8)) / (words as f64 + 1.0)
}

/// Today's matches of `words` (the typed words outside quotes, in the typed order, once each, every one deciding), each with
/// (score, group): run_ranked_paged's matching and score, without small words or phrases.
pub fn today_mirror(v: &View, words: &[String]) -> HashMap<Doc, (f64, u8)> {
    let mut matched: Option<Found> = None;
    let mut heads: HashMap<Doc, u8> = HashMap::new();
    let mut inside_only: HashMap<Doc, u8> = HashMap::new();
    let mut bare_forms: Vec<Vec<Form>> = Vec::new();
    // small_words.rs deciding, by length only (the 14 languages' lists are not exported): a word under SUBSTRING_MIN_CHARS letters
    // decides nothing while a longer word is typed, and widens the room before the next content word by one (together_gaps)
    let content: Vec<bool> = words.iter().map(|w| w.chars().count() >= search_text::limits::SUBSTRING_MIN_CHARS).collect();
    let any_content = content.iter().any(|c| *c);
    let (mut gaps, mut since): (Vec<u32>, u32) = (Vec::new(), 0);
    for (i, w) in words.iter().enumerate() {
        if any_content && !content[i] {
            since += 1;
            continue;
        }
        gaps.push(1 + since);
        since = 0;
        let forms = mirror_forms(v, w);
        let found = if forms.is_empty() { Found::new() } else { mirror_docs(v, &forms) };
        if found.is_empty() {
            return HashMap::new();
        }
        for (d, ((tier, _), bits)) in &found {
            if bits & HEAD_BITS != 0 {
                *heads.entry(*d).or_default() += 1;
            }
            if *tier == INSIDE {
                *inside_only.entry(*d).or_default() += 1;
            }
        }
        bare_forms.push(forms.into_iter().filter(|l| l.tier <= START).collect());
        meet(found, &mut matched);
    }
    let Some(mut matched) = matched else { return HashMap::new() };
    let n = bare_forms.len();
    if n >= 2 {
        matched.retain(|d, _| inside_only.get(d).copied().unwrap_or(0) <= 1);
    }
    let groups = if n >= 2 && bare_forms.iter().all(|f| !f.is_empty()) { mirror_groups(v, &bare_forms, &gaps, &matched) } else { HashMap::new() };
    matched
        .into_iter()
        .map(|(d, (k, _))| {
            let g = groups.get(&d).copied().unwrap_or(0);
            (d, (score_for(n, g, heads.get(&d).copied().unwrap_or(0), k), g))
        })
        .collect()
}

// ---------------------------------------------------------------- the candidates' counts (SR2)

/// One mail's counts for one typed word, per field (FROM, SUBJECT, BODY, ATTACHMENTS): the word itself, the words that start with it,
/// the words one letter away (read only when the word has no whole or start form in the four fields), the words that hold it inside
/// (SR3 addition; read for a word of SUBSTRING_MIN_CHARS letters or more, as the product); the positions in the subject (0) and the
/// body (1) of the whole, start and near forms (an inside form gives no position).
#[derive(Default, Clone)]
pub struct Occ {
    pub whole: [f64; 4],
    pub start: [f64; 4],
    pub near: [f64; 4],
    pub inside: [f64; 4],
    pub pos: Vec<(u8, u32)>,
}

impl Occ {
    /// The best form this mail holds of the word in the four fields: 0 whole, 1 start, 2 inside, 3 near, 4 none.
    pub fn best(&self) -> u8 {
        let any = |a: &[f64; 4]| a.iter().any(|x| *x > 0.0);
        if any(&self.whole) { 0 } else if any(&self.start) { 1 } else if any(&self.inside) { 2 } else if any(&self.near) { 3 } else { 4 }
    }
    /// Any form in the field `f`.
    pub fn any_in(&self, f: usize) -> bool {
        self.whole[f] + self.start[f] + self.near[f] + self.inside[f] > 0.0
    }
}

pub struct Word {
    pub idf: f64,
    pub occ: HashMap<Doc, Occ>,
}

/// The counts of the typed word `w` in every mail: the word itself, the words that start with it and (a word of SUBSTRING_MIN_CHARS
/// letters or more) the words that hold it inside; when it has no whole or start form in the four fields and has NEAR_MIN_CHARS letters
/// or more, the words one letter away. idf counts the mails holding a whole, start or near form (as SR2).
pub fn word(v: &View, w: &str) -> Word {
    word_with(v, w, true)
}

/// `word`, the inside forms read only when `with_inside` (SR5's cost: C1 weighs them 0, C2 reads them for its first key).
pub fn word_with(v: &View, w: &str, with_inside: bool) -> Word {
    const W: u8 = 0;
    const S: u8 = 1;
    const I: u8 = 2;
    const N: u8 = 3;
    let wide = w.chars().count() >= search_text::limits::SUBSTRING_MIN_CHARS;
    let wb = w.as_bytes();
    let mut occ: HashMap<Doc, Occ> = HashMap::new();
    let mut found = false;
    for pass in 0..2 {
        if pass == 1 && (found || w.chars().count() < search_text::limits::NEAR_MIN_CHARS) {
            break;
        }
        for (s, seg) in v.searcher.segment_readers().iter().enumerate() {
            for (fi, f) in v.four.iter().enumerate() {
                let inv = seg.inverted_index(*f).unwrap();
                let mut terms: Vec<(u8, TermInfo)> = Vec::new();
                if pass == 0 {
                    let mut st = inv.terms().range().ge(wb).into_stream().unwrap();
                    while st.advance() {
                        if !st.key().starts_with(wb) {
                            break;
                        }
                        terms.push((if st.key() == wb { W } else { S }, st.value().clone()));
                    }
                    if wide && with_inside {
                        let mut all = inv.terms().stream().unwrap();
                        while all.advance() {
                            let key = all.key();
                            if key.len() > wb.len() && !key.starts_with(wb) && key.windows(wb.len()).any(|x| x == wb) {
                                terms.push((I, all.value().clone()));
                            }
                        }
                    }
                } else {
                    let mut st = inv.terms().stream().unwrap();
                    while st.advance() {
                        if let Ok(k) = std::str::from_utf8(st.key()) {
                            if one_edit(w, k) {
                                terms.push((N, st.value().clone()));
                            }
                        }
                    }
                }
                for (kind, info) in terms {
                    if kind != I {
                        found = true;
                    }
                    let mut p = inv.read_postings_from_terminfo(&info, IndexRecordOption::WithFreqsAndPositions).unwrap();
                    let mut buf: Vec<u32> = Vec::new();
                    let mut doc = p.doc();
                    while doc != TERMINATED {
                        if !seg.is_deleted(doc) {
                            let o = occ.entry((s as u32, doc)).or_default();
                            let tf = f64::from(p.term_freq());
                            match kind {
                                W => o.whole[fi] += tf,
                                S => o.start[fi] += tf,
                                I => o.inside[fi] += tf,
                                _ => o.near[fi] += tf,
                            }
                            if kind != I && (fi == SUBJECT || fi == BODY) {
                                buf.clear();
                                p.positions(&mut buf);
                                let tag: u8 = if fi == SUBJECT { 0 } else { 1 };
                                o.pos.extend(buf.iter().map(|q| (tag, *q)));
                            }
                        }
                        doc = p.advance();
                    }
                }
            }
        }
    }
    let df = occ.values().filter(|o| o.whole.iter().chain(&o.start).chain(&o.near).any(|x| *x > 0.0)).count() as f64;
    let idf = (1.0 + (v.n - df + 0.5) / (df + 0.5)).ln();
    Word { idf, occ }
}

/// A candidate's parameters (SR2).
#[derive(Clone, Copy)]
pub struct P {
    pub k1: f64,
    pub b: f64,
    pub w: [f64; 4],
    /// the weight of a START form (and of a near form)
    pub start: f64,
    /// the weight of an INSIDE form (SR3 addition; 0: it admits the mail and adds nothing, SR2's rule)
    pub inside: f64,
    pub prox: bool,
    pub fresh: f64,
    pub lambda: f64,
    /// SR7e: the typed order's term: [side by side in the typed order, within SEARCH_NEAR_WINDOW in the typed order]; 0: none
    pub order: [f64; 2],
}

pub const T1: P = P { k1: 1.2, b: 0.75, w: [4.0, 4.0, 1.0, 2.0], start: 0.5, inside: 0.0, prox: false, fresh: 0.0, lambda: 30.0, order: [0.0, 0.0] };
pub const T2: P = P { prox: true, ..T1 };
pub const T3: P = P { fresh: 1.0, ..T2 };

/// The parts of one mail's score: (BM25F summed over the words, the proximity term, the freshness term).
pub fn parts(v: &View, words: &[Word], d: Doc, p: &P, age: f64) -> (f64, f64, f64) {
    let mut bm = 0.0;
    for w in words {
        let Some(o) = w.occ.get(&d) else { continue };
        let mut t = 0.0;
        for f in 0..4 {
            let tf = o.whole[f] + p.start * (o.start[f] + o.near[f]) + p.inside * o.inside[f];
            if tf > 0.0 {
                t += p.w[f] * tf / ((1.0 - p.b) + p.b * v.len_of(d, f) / v.avg[f].max(1e-9));
            }
        }
        bm += w.idf * t * (p.k1 + 1.0) / (p.k1 + t);
    }
    let prox = (if p.prox { proximity(v, words, d, p) } else { 0.0 }) + order_bonus(words, d, p);
    let fresh = if p.fresh > 0.0 { p.fresh * p.lambda / (p.lambda + age) } else { 0.0 };
    (bm, prox, fresh)
}

pub fn score(v: &View, words: &[Word], d: Doc, p: &P, age: f64) -> f64 {
    let (a, b, c) = parts(v, words, d, p, age);
    a + b + c
}

/// SR7e: the product's typed-order term (rank_score.rs order_bonus): p.order[0] when every scored word stands side by side in the
/// typed order in the subject or the body, else p.order[1] when they stand in the typed order within SEARCH_NEAR_WINDOW words; under
/// two words, or with p.order 0, nothing. The example's words are every analyzer word typed (it knows no small-word list), each by its
/// whole, start and near forms' places.
fn order_bonus(words: &[Word], d: Doc, p: &P) -> f64 {
    if words.len() < 2 || (p.order[0] == 0.0 && p.order[1] == 0.0) {
        return 0.0;
    }
    let mut best = 0.0f64;
    for tag in 0..2u8 {
        let mut lists: Vec<Vec<u32>> = Vec::new();
        for w in words {
            let mut l: Vec<u32> = w.occ.get(&d).map_or(Vec::new(), |o| o.pos.iter().filter(|(t, _)| *t == tag).map(|(_, q)| *q).collect());
            l.sort_unstable();
            l.dedup();
            lists.push(l);
        }
        if lists.iter().any(|l| l.is_empty()) {
            continue;
        }
        let together = lists[0].iter().any(|&p0| lists.iter().enumerate().skip(1).all(|(i, l)| l.contains(&(p0 + i as u32))));
        let near = lists[0].iter().any(|&p0| {
            let mut at = p0;
            for l in &lists[1..] {
                let next = l.partition_point(|&x| x <= at);
                let Some(&q) = l.get(next) else { return false };
                at = q;
            }
            at - p0 <= search_text::limits::SEARCH_NEAR_WINDOW
        });
        let b = if together { p.order[0] } else if near { p.order[1] } else { 0.0 };
        best = best.max(b);
    }
    best
}

/// Buettcher, Clarke and Lushman 2006 (SR2).
fn proximity(v: &View, words: &[Word], d: Doc, p: &P) -> f64 {
    let mut acc = vec![0.0f64; words.len()];
    for tag in 0..2u8 {
        let mut list: Vec<(u32, usize)> = Vec::new();
        for (i, w) in words.iter().enumerate() {
            if let Some(o) = w.occ.get(&d) {
                list.extend(o.pos.iter().filter(|(t, _)| *t == tag).map(|(_, q)| (*q, i)));
            }
        }
        list.sort_unstable();
        for pair in list.windows(2) {
            let ((a, i), (b, j)) = (pair[0], pair[1]);
            if i != j && b > a {
                let dist = f64::from(b - a);
                acc[i] += words[j].idf / (dist * dist);
                acc[j] += words[i].idf / (dist * dist);
            }
        }
    }
    let k = p.k1 * ((1.0 - p.b) + p.b * v.len_of(d, BODY) / v.avg[BODY].max(1e-9));
    words.iter().enumerate().map(|(i, w)| w.idf.min(1.0) * acc[i] * (p.k1 + 1.0) / (acc[i] + k)).sum()
}

// ---------------------------------------------------------------- the pool and the candidates

/// One mail a candidate may list. `holds_all`: today's match (every typed word); else it lacks one typed word. `today`: today's score
/// (0 when not today's match); `group`: today's (a)/(b) group (score_for); `age`: days (the corpora) or rowid places / 10 (a real
/// index: the index holds no date); `when`: higher is newer.
#[derive(Clone)]
pub struct Item {
    pub doc: Doc,
    pub holds_all: bool,
    pub today: f64,
    pub group: u8,
    pub age: f64,
    pub when: f64,
}

#[derive(Clone, Copy)]
pub enum Cand {
    /// today's score
    T0,
    /// BM25F (T1), with proximity (T2), with freshness (T3): every typed word
    All(P),
    /// SR2's "one may lack" (T3): with four typed words or more, a mail lacking one ranked under every full match
    Forced(P),
    /// T4: T3 where a search of three typed words or more may lack one word; ranked by its own score
    Soft,
    /// T4 scaled: the same, the score times (words found / words typed)
    SoftScaled,
    /// T5: today's group first, then T3's score
    GroupFirst,
    /// P on T3: when every typed word stands whole in the sender field of a mail, the mails so sent first, newest first
    PersonT3,
    /// P on T5
    PersonT5,
    /// SR5 C1 to C4: T4plain (a search of three typed words or more may lack one word, ranked by its own score) with the parameters
    /// given, and the person rule on top; `form_first`: before the score, a mail whose found words are all WHOLE, then one with a START
    /// (or near) form, then one with an INSIDE form (C2)
    Combined(P, bool),
}

/// SR5: C1's parameters: T3 with a START weight 0.25 and an INSIDE weight 0.
pub const C1P: P = P { start: 0.25, inside: 0.0, ..T3 };
/// SR7e: C3's parameters (C1 with freshness weight 0.5), and C5 = C3 plus the typed order's term at the product's size (SR7f: 4 and 2).
pub const C3P: P = P { fresh: 0.5, ..C1P };
pub const C5P: P = P { order: [4.0, 2.0], ..C3P };

/// SR5 (C2's first key): 2 when every found typed word is whole, 1 when the weakest is a START or near form, 0 when one is only inside.
pub fn form_class(words: &[Word], d: Doc) -> u8 {
    let bests: Vec<u8> = words.iter().map(|w| w.occ.get(&d).map_or(4, |o| o.best())).filter(|b| *b < 4).collect();
    if bests.iter().any(|b| *b == 2) { 0 } else if bests.iter().any(|b| *b == 1 || *b == 3) { 1 } else { 2 }
}

/// The parameters a candidate scores with (None: T0).
pub fn params(c: Cand) -> Option<P> {
    match c {
        Cand::T0 => None,
        Cand::All(p) | Cand::Forced(p) | Cand::Combined(p, _) => Some(p),
        _ => Some(T3),
    }
}

/// SR5: the person rule's test: every typed word stands whole in the mail's sender field.
pub fn sent_by_all(words: &[Word], d: Doc) -> bool {
    !words.is_empty() && words.iter().all(|w| w.occ.get(&d).is_some_and(|o| o.whole[FROM] > 0.0))
}

/// The candidates, each with its label (a label is letters and digits only: the report prints it).
pub fn candidates() -> Vec<(&'static str, Cand)> {
    vec![("T0", Cand::T0), ("T1", Cand::All(T1)), ("T2", Cand::All(T2)), ("T3", Cand::All(T3)), ("T3forced", Cand::Forced(T3)),
         ("T4plain", Cand::Soft), ("T4scaled", Cand::SoftScaled), ("T5", Cand::GroupFirst), ("PT3", Cand::PersonT3), ("PT5", Cand::PersonT5),
         ("C1", Cand::Combined(C1P, false)), ("C2", Cand::Combined(C1P, true)), ("C3", Cand::Combined(P { fresh: 0.5, ..C1P }, false)),
         ("C4", Cand::Combined(P { k1: 2.0, ..C1P }, false)), ("C5", Cand::Combined(C5P, false))]
}

/// The pool's items a candidate lists, each with its key, best first (ties: newest, then the mail's address); `typed`: the typed
/// words outside quotes.
pub fn rank(v: &View, words: &[Word], typed: usize, pool: &[Item], c: Cand) -> Vec<(usize, f64)> {
    let t3 = |it: &Item| score(v, words, it.doc, &T3, it.age);
    let sent = |it: &Item| !words.is_empty() && words.iter().all(|w| w.occ.get(&it.doc).is_some_and(|o| o.whole[FROM] > 0.0));
    let any_sent = pool.iter().any(|it| it.holds_all && sent(it));
    let mut list: Vec<(usize, f64)> = Vec::new();
    for (i, it) in pool.iter().enumerate() {
        let key = match c {
            Cand::T0 if it.holds_all => it.today,
            Cand::All(p) if it.holds_all => score(v, words, it.doc, &p, it.age),
            Cand::Forced(p) if it.holds_all || typed >= 4 => (if it.holds_all { 1.0e6 } else { 0.0 }) + score(v, words, it.doc, &p, it.age),
            Cand::Soft if it.holds_all || typed >= 3 => t3(it),
            Cand::SoftScaled if it.holds_all || typed >= 3 => t3(it) * (typed as f64 - if it.holds_all { 0.0 } else { 1.0 }) / typed.max(1) as f64,
            Cand::GroupFirst if it.holds_all => f64::from(it.group) * 1.0e4 + t3(it),
            Cand::PersonT3 if it.holds_all => if any_sent && sent(it) { 2.0e13 + it.when } else { t3(it) },
            Cand::PersonT5 if it.holds_all => if any_sent && sent(it) { 2.0e13 + it.when } else { f64::from(it.group) * 1.0e4 + t3(it) },
            Cand::Combined(p, form_first) if it.holds_all || typed >= 3 => {
                if any_sent && sent(it) {
                    2.0e13 + it.when
                } else {
                    let s = score(v, words, it.doc, &p, it.age);
                    if form_first { f64::from(form_class(words, it.doc)) * 1.0e4 + s } else { s }
                }
            }
            _ => continue,
        };
        list.push((i, key));
    }
    list.sort_by(|a, b| b.1.total_cmp(&a.1).then(pool[b.0].when.total_cmp(&pool[a.0].when)).then(pool[a.0].doc.cmp(&pool[b.0].doc)));
    list
}

// ---------------------------------------------------------------- the numbers-only report for a real index

/// Every label the report prints; any other token it prints is a number (tests/rank_index_mode.rs checks each line).
pub const LABELS: &[&str] = &["code", "index", "documents", "segments", "word", "letters", "pool", "all", "lacking", "candidate", "place",
    "body", "subject", "rowid", "rank", "sender", "mails", "words", "window", "segment", "doc", "summary", "median", "big", "senders", "in",
    "T0", "T1", "T2", "T3", "T3forced", "T4plain", "T4scaled", "T5", "PT3", "PT5", "first", "of", "forms", "whole", "C1", "C2", "C3", "C4", "C5", "order", "before", "change"];

/// The lead's `--index <folder>` mode, RANK_QUERY's text: per candidate its first 10 mails as NUMBERS ONLY (never a term, a name, an
/// address, an id or a typed word). Returns the exit code: 0 done; 2 no typed word; 3 the folder is no index of this schema (code 30),
/// a field is absent (31), the subject or the body keeps no positions (32); 4 a quoted phrase (code 34: the mirror has no phrase).
pub fn index_report(folder: &Path, query: &str, out: &mut dyn Write) -> i32 {
    let v = match open_view(folder) {
        Ok(v) => v,
        Err(code) => {
            let _ = writeln!(out, "code {code}");
            return 3;
        }
    };
    // SR7c (the lead's ruling 4): the T0 column is the mirror of the order BEFORE the change of 30 Nov 2026 (C3 since SR7b)
    let _ = writeln!(out, "T0 order before change 2026 11 30");
    let _ = writeln!(out, "index documents {} segments {}", v.n, v.searcher.segment_readers().len());
    let (phrases, _) = split(query);
    if !phrases.is_empty() {
        let _ = writeln!(out, "code 34");
        return 4;
    }
    let typed = bare_words(query);
    if typed.is_empty() {
        let _ = writeln!(out, "code 35");
        return 2;
    }
    for (i, w) in typed.iter().enumerate() {
        let _ = writeln!(out, "word {} letters {}", i + 1, w.chars().count());
    }
    let today = today_mirror(&v, &typed);
    let mut lacking: HashSet<Doc> = HashSet::new();
    if typed.len() >= 3 {
        for i in 0..typed.len() {
            let sub: Vec<String> = typed.iter().enumerate().filter(|(j, _)| *j != i).map(|(_, t)| t.clone()).collect();
            lacking.extend(today_mirror(&v, &sub).into_keys().filter(|d| !today.contains_key(d)));
        }
    }
    let _ = writeln!(out, "pool all {} lacking {}", today.len(), lacking.len());
    let mut pool: Vec<Item> = Vec::new();
    for (d, (s, g)) in &today {
        pool.push(Item { doc: *d, holds_all: true, today: *s, group: *g, age: v.rowid_rank(*d) as f64 / 10.0, when: v.rowid.get(d).copied().unwrap_or(0) as f64 });
    }
    for d in &lacking {
        pool.push(Item { doc: *d, holds_all: false, today: 0.0, group: 0, age: v.rowid_rank(*d) as f64 / 10.0, when: v.rowid.get(d).copied().unwrap_or(0) as f64 });
    }
    let words: Vec<Word> = typed.iter().map(|w| word(&v, w)).collect();
    let cands = candidates();
    let firsts: Vec<Vec<Doc>> = cands.iter().map(|(_, c)| rank(&v, &words, typed.len(), &pool, *c).into_iter().take(10).map(|(i, _)| pool[i].doc).collect()).collect();
    let shown: HashSet<Doc> = firsts.iter().flatten().copied().collect();
    let senders = sender_mails(&v, &shown);
    let t0: HashSet<Doc> = firsts[0].iter().copied().collect();
    for ((name, _), list) in cands.iter().zip(&firsts) {
        let _ = writeln!(out, "candidate {name}");
        let mut bodies: Vec<f64> = Vec::new();
        let mut big = 0;
        let mut all_whole = 0;
        for (place, d) in list.iter().enumerate() {
            let body = v.len_of(*d, BODY);
            bodies.push(body);
            let sm = senders.get(d).copied().unwrap_or(0);
            if sm >= 20 {
                big += 1;
            }
            let subject_words = words.iter().filter(|w| w.occ.get(d).is_some_and(|o| o.any_in(SUBJECT))).count();
            // SR3 addition: per typed word, the best form this mail holds (0 whole, 1 start, 2 inside, 3 near, 4 none)
            let forms: Vec<u8> = words.iter().map(|w| w.occ.get(d).map_or(4, |o| o.best())).collect();
            if forms.iter().all(|f| *f == 0) {
                all_whole += 1;
            }
            let _ = writeln!(out, "place {} body {} subject {} rowid rank {} sender mails {} subject words {} window {} segment {} doc {} forms {}",
                             place + 1, body, v.len_of(*d, SUBJECT), v.rowid_rank(*d), sm, subject_words, window(&words, *d), d.0, d.1,
                             forms.iter().map(|f| f.to_string()).collect::<Vec<_>>().join(" "));
        }
        bodies.sort_by(|a, b| a.total_cmp(b));
        let median = if bodies.is_empty() { -1.0 } else { bodies[bodies.len() / 2] };
        let in_t0 = list.iter().filter(|d| t0.contains(*d)).count();
        let _ = writeln!(out, "summary {name} median body {median} big senders {big} in T0 first {in_t0} of {} all whole {all_whole}", list.len());
    }
    0
}

/// The smallest run of body words that holds every typed word (by its counted forms), or -1.
pub fn window(words: &[Word], d: Doc) -> i64 {
    let mut list: Vec<(u32, usize)> = Vec::new();
    for (i, w) in words.iter().enumerate() {
        let Some(o) = w.occ.get(&d) else { return -1 };
        let before = list.len();
        list.extend(o.pos.iter().filter(|(t, _)| *t == 1).map(|(_, q)| (*q, i)));
        if list.len() == before {
            return -1;
        }
    }
    list.sort_unstable();
    let n = words.len();
    let mut count = vec![0usize; n];
    let (mut have, mut best, mut lo) = (0usize, i64::MAX, 0usize);
    for hi in 0..list.len() {
        if count[list[hi].1] == 0 {
            have += 1;
        }
        count[list[hi].1] += 1;
        while have == n {
            best = best.min(i64::from(list[hi].0) - i64::from(list[lo].0) + 1);
            count[list[lo].1] -= 1;
            if count[list[lo].1] == 0 {
                have -= 1;
            }
            lo += 1;
        }
    }
    if best == i64::MAX { -1 } else { best }
}

/// Per mail of `docs`: the number of mails in the index holding the rarest word of its sender field (the document frequency of the
/// from field's rarest token): one walk of the from field's word list.
pub fn sender_mails(v: &View, docs: &HashSet<Doc>) -> HashMap<Doc, u64> {
    let mut out: HashMap<Doc, u64> = HashMap::new();
    let from = v.four[FROM];
    for (s, seg) in v.searcher.segment_readers().iter().enumerate() {
        if !docs.iter().any(|d| d.0 as usize == s) {
            continue;
        }
        let inv = seg.inverted_index(from).unwrap();
        let mut st = inv.terms().stream().unwrap();
        while st.advance() {
            let info = st.value().clone();
            let mut p = inv.read_postings_from_terminfo(&info, IndexRecordOption::Basic).unwrap();
            let mut df: Option<u64> = None;
            let mut doc = p.doc();
            while doc != TERMINATED {
                let d = (s as u32, doc);
                if docs.contains(&d) {
                    let n = *df.get_or_insert_with(|| v.searcher.doc_freq(&Term::from_field_bytes(from, st.key())).unwrap_or(0));
                    let e = out.entry(d).or_insert(u64::MAX);
                    if n < *e {
                        *e = n;
                    }
                }
                doc = p.advance();
            }
        }
    }
    out
}

/// The folder's files with their sizes (the test's proof that the report writes nothing).
pub fn listing(folder: &Path) -> Vec<(PathBuf, u64)> {
    let mut out: Vec<(PathBuf, u64)> = std::fs::read_dir(folder).unwrap().filter_map(|e| e.ok()).map(|e| (e.path(), e.metadata().map(|m| m.len()).unwrap_or(0))).collect();
    out.sort();
    out
}

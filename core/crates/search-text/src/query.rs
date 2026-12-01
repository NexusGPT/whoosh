//! Turning the owner's words into a query, and a query into hits.
//!
//! A bare word must appear somewhere in the message (subject, people, body or attachments); several
//! words must all appear. A phrase in double quotes is an EXACT phrase: its words, in that order, with
//! nothing between them, inside one field.
use crate::error::Error;
use crate::limits::SNIPPET_CHARS;
use crate::schema::Fields;
use contracts::{MatchedIn, SearchHit, TextRange};
use tantivy::collector::TopDocs;
use tantivy::query::{Query, QueryParser};
use tantivy::schema::Field;
use tantivy::snippet::SnippetGenerator;
use tantivy::{Index, IndexReader};

pub fn parse(index: &Index, fields: &Fields, text: &str) -> Box<dyn Query> {
    let mut parser = QueryParser::for_index(index, fields.searchable());
    parser.set_conjunction_by_default();
    // Lenient: a stray quote or colon in a typed query must narrow nothing and break nothing.
    let (query, _errors) = parser.parse_query_lenient(text);
    query
}

/// Run `text` and return up to `limit` hits, best first. `body_of` supplies the text each snippet is cut from.
pub fn run(index: &Index, fields: &Fields, reader: &IndexReader, text: &str, limit: usize, body_of: &dyn Fn(&str) -> Option<String>) -> Result<Vec<SearchHit>, Error> {
    if text.trim().is_empty() || limit == 0 {
        return Ok(Vec::new());
    }
    let query = parse(index, fields, text);
    let searcher = reader.searcher();
    let top = searcher.search(&query, &TopDocs::with_limit(limit).order_by_score())?;
    let mut snippets = SnippetGenerator::create(&searcher, &*query, fields.body)?;
    snippets.set_max_num_chars(SNIPPET_CHARS);
    let mut hits = Vec::with_capacity(top.len());
    for (score, address) in top {
        let doc: tantivy::TantivyDocument = searcher.doc(address)?;
        let Some(id) = crate::engine::text_of(&doc, fields.id) else { continue };
        // The table is the truth: a hit whose message is gone (deleted, index not yet reconciled) is dropped.
        let Some(body) = body_of(&id) else { continue };
        let snippet = {
            let s = snippets.snippet(&body);
            if s.is_empty() {
                body.chars().take(SNIPPET_CHARS).collect()
            } else {
                s.fragment().to_string()
            }
        };
        // matched_in is a placeholder until this lane reads the matching field (delta 8, mechanical edit by contracts)
        hits.push(SearchHit { message_id: id, score: score as f64, snippet, matched_in: contracts::MatchedIn::MeaningOnly, attachment_name: None, attachment_note: None });
    }
    Ok(hits)
}

// ---- match-inside (SPEC A149): the owner's search on the real engine ----
//
// A typed word matches every mail that HOLDS its letters: a typed word of SUBSTRING_MIN_CHARS letters or more stands for every
// index word that is it, starts with it, or holds it inside ("consultant" finds "consultants" and the "brightconsultants" of
// brightconsultants.example; "consultancy" does not hold those letters); a shorter word stands only for itself. The index's analyzer
// splits on anything that is not a letter or digit, lower-cases and folds accents, so a run of typed letters inside a stored
// word is a run inside one index word: reading the index's word lists finds exactly the mails whose subject, sender (name and
// address), text (body, attachment names and text) hold the letters, case and accent blind. The recipients keep the rule before
// A149 (the word and the words that start with it): A149 names no recipient, and an address the owner shares with every mail would
// make every mail match a few letters of it. Several typed words: every one must be held (the conjunction of `run`); a quoted
// phrase stays an exact phrase. No query is re-indexed: the index and its schema are unchanged.
//
// Order (SPEC A149), first to last: the typed word itself, a word that starts with it, a word that holds it inside; in each, a
// match in the subject or the sender before a match in the text only. With several typed words a mail ranks by its weakest word
// (each word at its best place). The score says that rank (6 the best, 1 the least), so the engine's sort (score, then newest)
// gives the owner's order.
// search-rank (unit T2.1): with two typed words or more the order is, first to last: (a) TOGETHER, the typed words side by side
// in the typed order, in the subject, then in the text; (b) NEAR, all of them in the typed order within SEARCH_NEAR_WINDOW words of
// the first, in the subject, then in the text; (c) A149's rank above; (d) more of the typed words in the subject or the sender; then
// newest. In (a) and (b) a word counts by itself or by a word that starts with it (the last word is often unfinished); the word
// positions are the index's own. The score carries the whole order: 10 x the (a)/(b) group (4 together in the subject, 3 together
// in the text, 2 near in the subject, 1 near in the text, 0) + A149's score + (d)/(n + 1), n the typed words. One typed word: the
// score and order of A149 alone, as before. The engine's sort (score, then newest) gives the owner's order. Each hit says where it
// matched, with the letters to show in bold: `SubjectWords` (byte ranges in the
// subject), `SenderWords` (byte ranges in the sender's name and address), an attachment's name or text, else `TextWords` (byte
// ranges in `snippet`, the passage of the text around the first occurrence). A word matched whole or by its start is shown whole
// (the rule before A149: "Consultants" for "consultant"); letters inside a longer word are shown alone.
// unit SA1 (the owner's query of 29 Nov): a SMALL typed word (small_words.rs: under SUBSTRING_MIN_CHARS letters, or in the 14 languages'
// lists) decides no match, takes no rank and is never marked while the query holds a content word; in (a) its typed place stays free
// (the next content word may stand one place further). With two content words or more, a mail that holds two of them or more only inside
// longer words is no match. The text's passage stands around the first place where every content word stands within SEARCH_NEAR_WINDOW
// words, and marks each content word it shows. One content word: the order, scores, marks and passage of before, to the byte.
// unit SR7b (the lead's grant of 30 Nov, his choice C3): THE ORDER ABOVE IS REPLACED by rank_score.rs (BM25F with proximity and
// freshness, the form first for one typed word, the person rule first, a mail may lack one word when three or more are typed), in two
// stages; the matching, the marks and the passage stay. score_for and the (a)/(b) group pass below are kept for forms_count.rs and the
// measures in rank_split_tests.rs; the search no longer calls them.

/// What a ranked hit's `matched_in` and snippet are read from: `body` is the text the passage is cut from (the mail's text when a
/// typed word was found in it, else its preview), the subject, the sender, and each attachment (file name, extracted text).
pub struct HitFacts {
    pub body: String,
    pub subject: String,
    pub sender_name: String,
    pub from_address: String,
    pub attachments: Vec<(String, String)>,
}

/// Where an index word sits in the mail: the subject or the sender, else the text (body, attachments, recipients).
const HEAD: u8 = 0;
const TEXT: u8 = 1;

/// Per indexed mail (segment, doc): its best (tier, place) for one typed word, and a bit per searchable field the word was found in.
type Found = std::collections::HashMap<(u32, u32), ((u8, u8), u8)>;

/// The mails holding one typed word through any of its stored words, each at its best (tier, place).
fn docs_of(searcher: &tantivy::Searcher, fields: &Fields, located: &[Located]) -> Result<Found, Error> {
    use tantivy::schema::IndexRecordOption;
    use tantivy::{DocSet, TERMINATED};
    let searchable: Vec<Field> = fields.searchable();
    let readers = searcher.segment_readers();
    let mut out: Found = Found::new();
    for l in located {
        let seg = &readers[l.seg];
        let field = searchable[l.field];
        let place = if field == fields.subject || field == fields.from { HEAD } else { TEXT };
        let inverted = seg.inverted_index(field)?;
        let mut postings = inverted.read_postings_from_terminfo(&l.info, IndexRecordOption::Basic)?;
        let mut doc = postings.doc();
        while doc != TERMINATED {
            if !seg.is_deleted(doc) {
                let e = out.entry((l.seg as u32, doc)).or_insert(((l.tier, place), 0));
                if (l.tier, place) < e.0 {
                    e.0 = (l.tier, place);
                }
                e.1 |= 1u8 << l.field;
            }
            doc = postings.advance();
        }
    }
    Ok(out)
}

/// Keeps the mails both lists hold, each at the weaker of its two ranks, with the fields of both.
fn meet(found: Found, matched: &mut Option<Found>) {
    *matched = Some(match matched.take() {
        None => found,
        Some(prev) => prev.into_iter().filter_map(|(d, (k, m))| found.get(&d).map(|(k2, m2)| (d, (k.max(*k2), m | *m2)))).collect(),
    });
}

/// The analyzer's words of `text` with their byte ranges in `text`.
fn words_of(index: &Index, text: &str) -> Vec<(String, usize, usize)> {
    use tantivy::tokenizer::TokenStream;
    let Some(mut analyzer) = index.tokenizers().get(crate::schema::ANALYZER) else { return Vec::new() };
    let mut stream = analyzer.token_stream(text);
    let mut out = Vec::new();
    while stream.advance() {
        let t = stream.token();
        out.push((t.text.clone(), t.offset_from, t.offset_to));
    }
    out
}

/// The quoted phrases of `text` and the text outside them (an unclosed quote runs to the end).
fn split_phrases(text: &str) -> (Vec<String>, String) {
    let mut phrases = Vec::new();
    let mut bare = String::new();
    let mut inside: Option<String> = None;
    for c in text.chars() {
        if c == '"' {
            match inside.take() {
                None => inside = Some(String::new()),
                Some(p) => { if !p.trim().is_empty() { phrases.push(p); } bare.push(' '); }
            }
        } else if let Some(p) = inside.as_mut() {
            p.push(c);
        } else {
            bare.push(c);
        }
    }
    if let Some(p) = inside { if !p.trim().is_empty() { phrases.push(p); } }
    (phrases, bare)
}

/// The mails holding a quoted phrase (exact, as `run`), each as the typed word itself, in the subject or sender when the phrase is
/// there, with every field bit set (the text is read for the passage).
fn docs_of_phrase(index: &Index, fields: &Fields, searcher: &tantivy::Searcher, phrase: &str) -> Result<Found, Error> {
    use tantivy::collector::DocSetCollector;
    let quoted = format!("\"{}\"", phrase.replace('"', " "));
    let all = searcher.search(&*parse(index, fields, &quoted), &DocSetCollector)?;
    let head = {
        let mut parser = QueryParser::for_index(index, vec![fields.subject, fields.from]);
        parser.set_conjunction_by_default();
        let (query, _errors) = parser.parse_query_lenient(&quoted);
        searcher.search(&*query, &DocSetCollector)?
    };
    Ok(all.iter().map(|a| ((a.segment_ord, a.doc_id), ((WHOLE, if head.contains(a) { HEAD } else { TEXT }), u8::MAX))).collect())
}

/// One char through the index's analyzer (lower case, accents folded); empty when the analyzer keeps nothing of it.
fn fold_char(analyzer: &mut tantivy::tokenizer::TextAnalyzer, ch: char) -> String {
    use tantivy::tokenizer::TokenStream;
    let one = ch.to_string();
    let mut stream = analyzer.token_stream(&one);
    let mut out = String::new();
    while stream.advance() {
        out.push_str(&stream.token().text);
    }
    out
}

/// The byte range in `s` to show in bold for a stored word at `from..to` (analyzed as `folded`) that stands for `word` at `tier`:
/// the whole word for the word itself or a word that starts with it; the letters alone for a word that holds it inside (the
/// whole word when its chars do not fold one by one to the same letters).
fn bold_range(folder: &mut tantivy::tokenizer::TextAnalyzer, s: &str, folded: &str, from: usize, to: usize, word: &str, tier: u8) -> (usize, usize) {
    if tier != INSIDE {
        return (from, to);
    }
    let Some(at) = folded.find(word) else { return (from, to) };
    let mut concat = String::new();
    let mut pieces: Vec<(usize, usize)> = Vec::new(); // (start in `concat`, start in `s`)
    for (i, ch) in s[from..to].char_indices() {
        pieces.push((concat.len(), from + i));
        concat.push_str(&fold_char(folder, ch));
    }
    if concat != folded {
        return (from, to);
    }
    let end_at = at + word.len();
    let start = pieces.iter().rev().find(|p| p.0 <= at).map(|p| p.1).unwrap_or(from);
    let end = pieces.iter().find(|p| p.0 >= end_at).map(|p| p.1).unwrap_or(to);
    (start, end)
}

/// The byte ranges in `s` of the stored words that stand for a typed word (`typed`: the word, and whether it is wide), in order,
/// at most `max`; each range as `bold_range` says.
fn occurrences(index: &Index, s: &str, typed: &[(String, bool)], max: usize) -> Vec<(usize, usize)> {
    use tantivy::tokenizer::TokenStream;
    let mut out = Vec::new();
    if s.is_empty() || max == 0 {
        return out;
    }
    let (Some(mut analyzer), Some(mut folder)) = (index.tokenizers().get(crate::schema::ANALYZER), index.tokenizers().get(crate::schema::ANALYZER)) else { return out };
    let mut stream = analyzer.token_stream(s);
    while stream.advance() {
        let t = stream.token();
        if let Some((word, tier)) = typed.iter().find_map(|(w, wide)| token_tier(&t.text, w, *wide).map(|tier| (w, tier))) {
            out.push(bold_range(&mut folder, s, &t.text, t.offset_from, t.offset_to, word, tier));
            if out.len() >= max {
                break;
            }
        }
    }
    out
}

/// SA1 (ruling 2): the occurrences in `s` of the stored words that stand for the typed words, in order, each with its word place, the
/// typed word it stands for (`owner[i]` for the typed entry i: the near words of one typed word share it) and its byte range as
/// `bold_range` says; and the ANCHOR: the first occurrence from which every one of the `n` typed words stands within SEARCH_NEAR_WINDOW
/// words (together or near). The text is read until the anchor and SEARCH_PASSAGE_CHARS x 4 bytes after it (a passage holds no more).
#[allow(clippy::type_complexity)]
fn occurrences_at(index: &Index, s: &str, typed: &[(String, bool)], owner: &[usize], n: usize) -> (Vec<(u32, usize, usize, usize)>, Option<(usize, usize)>) {
    use tantivy::tokenizer::TokenStream;
    let mut out: Vec<(u32, usize, usize, usize)> = Vec::new();
    let (Some(mut analyzer), Some(mut folder)) = (index.tokenizers().get(crate::schema::ANALYZER), index.tokenizers().get(crate::schema::ANALYZER)) else { return (out, None) };
    let window = crate::limits::SEARCH_NEAR_WINDOW;
    let mut stream = analyzer.token_stream(s);
    let mut place = 0u32;
    // the occurrences of the last `window` places (from `front` in `out`), with how many stand for each typed word
    let (mut front, mut counts, mut held) = (0usize, vec![0usize; n], 0usize);
    let mut found: Option<(usize, usize)> = None;
    while stream.advance() {
        let t = stream.token();
        if found.is_some_and(|(a, _)| t.offset_from > a + crate::limits::SEARCH_PASSAGE_CHARS * 4) {
            break;
        }
        if let Some((i, (word, tier))) = typed.iter().enumerate().find_map(|(i, (w, wide))| token_tier(&t.text, w, *wide).map(|tier| (i, (w, tier)))) {
            let (a, b) = bold_range(&mut folder, s, &t.text, t.offset_from, t.offset_to, word, tier);
            let who = owner.get(i).copied().unwrap_or(i);
            out.push((place, who, a, b));
            if found.is_none() && who < n {
                while out[front].0 + window < place {
                    let w = out[front].1;
                    if w < n {
                        counts[w] -= 1;
                        held -= usize::from(counts[w] == 0);
                    }
                    front += 1;
                }
                counts[who] += 1;
                held += usize::from(counts[who] == 1);
                if held == n {
                    found = Some((out[front].2, out[front].3));
                }
            }
        }
        place += 1;
    }
    (out, found)
}

fn ranges(found: Vec<(usize, usize)>) -> Vec<TextRange> {
    found.into_iter().map(|(a, b)| TextRange { start: a as u32, end: b as u32 }).collect()
}

/// The passage of `text` around the first occurrence of a typed word: about SEARCH_PASSAGE_CHARS characters, a third of the room
/// before the occurrence, cut at word boundaries, runs of white space (line breaks included) as one space; with the occurrence's
/// byte range in the passage. No occurrence: the start of the text, cut the same way, and no range.
/// SA1 (ruling 2): with two typed words or more (`owner` names the typed word of each entry of `typed`), the passage stands around the
/// first place where they all stand within SEARCH_NEAR_WINDOW words, else around the first occurrence; it marks every occurrence it shows.
/// One typed word: as before, to the byte.
fn passage(index: &Index, text: &str, typed: &[(String, bool)], owner: &[usize]) -> (String, Vec<TextRange>) {
    use crate::limits::SEARCH_PASSAGE_CHARS;
    // the typed words numbered 0..n (a phrase's number and a near word's are its typed word's)
    let mut words: Vec<usize> = owner.to_vec();
    words.sort_unstable();
    words.dedup();
    let n = words.len();
    let dense: Vec<usize> = owner.iter().map(|o| words.binary_search(o).unwrap_or(0)).collect();
    let (all, anchored) = if n >= 2 { occurrences_at(index, text, typed, &dense, n) } else { (Vec::new(), None) };
    let first = if n >= 2 { anchored.or_else(|| all.first().map(|o| (o.2, o.3))) } else { occurrences(index, text, typed, 1).into_iter().next() };
    let (os, oe) = first.unwrap_or((0, 0));
    let lead = SEARCH_PASSAGE_CHARS.saturating_sub(text[os..oe].chars().count()) / 3;
    let mut start = if lead == 0 { os } else { text[..os].char_indices().rev().take(lead).last().map(|(i, _)| i).unwrap_or(os) };
    if start > 0 && !text[..start].ends_with(char::is_whitespace) {
        if let Some((p, c)) = text[start..os].char_indices().find(|(_, c)| c.is_whitespace()) {
            start += p + c.len_utf8();
        }
    }
    let mut end = text[start..].char_indices().nth(SEARCH_PASSAGE_CHARS).map(|(i, _)| start + i).unwrap_or(text.len()).max(oe);
    if end < text.len() && !text[end..].starts_with(char::is_whitespace) {
        if let Some((p, _)) = text[oe..end].char_indices().rev().find(|(_, c)| c.is_whitespace()) {
            end = oe + p;
        }
    }
    let mut out = String::with_capacity(end - start);
    let (mut ns, mut ne) = (None, None);
    let mut gap = false;
    // SA1: where each char of the text starts and ends in the passage (several typed words: every occurrence shown is marked)
    let (mut from, mut upto): (std::collections::HashMap<usize, usize>, std::collections::HashMap<usize, usize>) = Default::default();
    for (i, c) in text[start..end].char_indices() {
        let at = start + i;
        if at == oe {
            ne = Some(out.len());
        }
        if c.is_whitespace() {
            gap = true;
            continue;
        }
        if gap && !out.is_empty() {
            out.push(' ');
        }
        gap = false;
        if at == os {
            ns = Some(out.len());
        }
        if n >= 2 {
            from.insert(at, out.len());
        }
        out.push(c);
        if n >= 2 {
            upto.insert(at + c.len_utf8(), out.len());
        }
    }
    let found = match (first, ns) {
        (Some(_), Some(_)) if n >= 2 => all.iter().filter_map(|o| Some(TextRange { start: *from.get(&o.2)? as u32, end: *upto.get(&o.3)? as u32 })).collect(),
        (Some(_), Some(a)) => vec![TextRange { start: a as u32, end: ne.unwrap_or(out.len()).min(out.len()) as u32 }],
        _ => Vec::new(),
    };
    (out, found)
}

/// Where a hit matched, its attachment's name, and its snippet (the passage). The subject first, then the sender, then an
/// attachment's name, then an attachment's text, else the text.
fn evidence(index: &Index, typed: &[(String, bool)], facts: &HitFacts) -> (MatchedIn, Option<String>, String) {
    let owner: Vec<usize> = (0..typed.len()).collect();
    evidence_of(index, typed, &owner, facts)
}

/// `evidence` with the typed word of each entry of `typed` (SA1: the near words of one typed word are one word for the passage).
fn evidence_of(index: &Index, typed: &[(String, bool)], owner: &[usize], facts: &HitFacts) -> (MatchedIn, Option<String>, String) {
    let (snippet, text_ranges) = passage(index, &facts.body, typed, owner);
    let subject = occurrences(index, &facts.subject, typed, usize::MAX);
    if !subject.is_empty() {
        return (MatchedIn::SubjectWords { ranges: ranges(subject) }, None, snippet);
    }
    let (name, address) = (occurrences(index, &facts.sender_name, typed, usize::MAX), occurrences(index, &facts.from_address, typed, usize::MAX));
    if !name.is_empty() || !address.is_empty() {
        return (MatchedIn::SenderWords { name_ranges: ranges(name), address_ranges: ranges(address) }, None, snippet);
    }
    if let Some((file, _)) = facts.attachments.iter().find(|(file, _)| !occurrences(index, file, typed, 1).is_empty()) {
        return (MatchedIn::AttachmentName, Some(file.clone()), snippet);
    }
    if let Some((file, _)) = facts.attachments.iter().find(|(_, text)| !occurrences(index, text, typed, 1).is_empty()) {
        return (MatchedIn::AttachmentContent, Some(file.clone()), snippet);
    }
    // the body, or the recipients (no letters to show there: the passage is the start of the text)
    (MatchedIn::TextWords { ranges: text_ranges }, None, snippet)
}

/// The owner's search on the word index: up to `limit` hits in the order of SPEC A149 (module note above), each with where it
/// matched and its passage. Empty when a typed word is held by no message. `facts_of(id, with_text)` reads a hit's message (its
/// text only when a typed word was found in the text); a hit whose message is gone is dropped. When more than `limit` mails match,
/// the kept ones are the best ranks, ties by the index's own order (the newest indexed first), and the caller sorts them by date.
pub fn run_ranked(index: &Index, fields: &Fields, reader: &IndexReader, text: &str, limit: usize, facts_of: &dyn Fn(&str, bool) -> Option<HitFacts>) -> Result<Vec<SearchHit>, Error> {
    run_ranked_near(index, fields, reader, text, limit, facts_of, true)
}

/// `run_ranked` with the near rule on or off (near-words, unit T1: off only for the tests that compare the two and the bench).
#[allow(clippy::too_many_arguments)]
pub fn run_ranked_near(index: &Index, fields: &Fields, reader: &IndexReader, text: &str, limit: usize, facts_of: &dyn Fn(&str, bool) -> Option<HitFacts>, near: bool) -> Result<Vec<SearchHit>, Error> {
    run_ranked_paged(index, fields, reader, text, limit, facts_of, near, None)
}

/// search-rank (unit T2.3): `run_ranked_near` that hands its first page to `first`'s callback: with more than `first`'s size of hits,
/// the first that many hits (their evidence read) go out before any evidence is read for the hits after them; then the whole list
/// is returned, the page its head. Fewer hits than the page: nothing is handed (the whole list is the first).
#[allow(clippy::too_many_arguments)]
pub fn run_ranked_paged(index: &Index, fields: &Fields, reader: &IndexReader, text: &str, limit: usize, facts_of: &dyn Fn(&str, bool) -> Option<HitFacts>, near: bool, first: Option<(usize, &mut dyn FnMut(&[SearchHit]))>) -> Result<Vec<SearchHit>, Error> {
    // unit SR7b: the order C3 in two stages (rank_score.rs)
    rank_score::run_two_stages(index, fields, reader, text, limit, facts_of, near, first)
}

/// search-rank (T2.1): a hit's score, which carries the whole order: one typed word (`words` < 2), A149's score alone (6 the best);
/// else 10 x its (a)/(b) `group` + A149's score + `heads` (its typed words in the subject or sender) / (words + 1).
fn score_for(words: usize, group: u8, heads: u8, (tier, place): (u8, u8)) -> f64 {
    let a149 = f64::from(6 - (i32::from(tier) * 2 + i32::from(place)));
    if words < 2 {
        return a149;
    }
    f64::from(group) * 10.0 + a149 + f64::from(heads.min(words as u8)) / (words as f64 + 1.0)
}

/// search-rank (T2.1): per matched mail, its (a)/(b) group: 4 the typed words together in the subject, 3 together in the text, 2 near
/// in the subject, 1 near in the text; a mail in none is absent.
type Groups = std::collections::HashMap<(u32, u32), u8>;

/// The (a)/(b) group of every matched mail, from the index's word positions in the subject and in the body: `per_word[i]` is the typed
/// word i's own and start forms (any field; only the subject's and the body's are read), in the typed order.
fn together(searcher: &tantivy::Searcher, fields: &Fields, per_word: &[Vec<Located>], matched: &Found) -> Result<Groups, Error> {
    together_gaps(searcher, fields, per_word, &vec![1; per_word.len()], matched)
}

/// `together` with the room before each typed word in (a): `gaps[i]` places at most after the word before it (SA1: 1 and one more per
/// small word typed between them).
fn together_gaps(searcher: &tantivy::Searcher, fields: &Fields, per_word: &[Vec<Located>], gaps: &[u32], matched: &Found) -> Result<Groups, Error> {
    let mut out = Groups::new();
    for (field, together_group, near_group) in [(fields.subject, 4u8, 2u8), (fields.body, 3u8, 1u8)] {
        let places = places_in(searcher, fields, field, per_word, matched)?;
        for (d, lists) in places {
            if lists.iter().any(|l| l.is_empty()) {
                continue;
            }
            let g = if together_in(&lists, gaps) { together_group } else if near_in(&lists, crate::limits::SEARCH_NEAR_WINDOW) { near_group } else { continue };
            let e = out.entry(d).or_insert(0);
            if g > *e {
                *e = g;
            }
        }
    }
    Ok(out)
}

/// Per matched mail, the positions in `field` of each typed word (by any of its forms in `per_word`), sorted, in the typed order. Each
/// form's posting list is read once with its positions and only the matched mails are visited (a seek per mail, in doc order).
fn places_in(searcher: &tantivy::Searcher, fields: &Fields, field: Field, per_word: &[Vec<Located>], matched: &Found) -> Result<std::collections::HashMap<(u32, u32), Vec<Vec<u32>>>, Error> {
    use tantivy::postings::Postings;
    use tantivy::schema::IndexRecordOption;
    use tantivy::{DocSet, TERMINATED};
    let searchable: Vec<Field> = fields.searchable();
    let readers = searcher.segment_readers();
    let mut docs: Vec<(u32, u32)> = matched.keys().copied().collect();
    docs.sort_unstable();
    let n = per_word.len();
    let mut out: std::collections::HashMap<(u32, u32), Vec<Vec<u32>>> = std::collections::HashMap::new();
    let mut buf: Vec<u32> = Vec::new();
    for (w, forms) in per_word.iter().enumerate() {
        for l in forms.iter().filter(|l| searchable[l.field] == field) {
            let seg = &readers[l.seg];
            let inverted = seg.inverted_index(field)?;
            let mut postings = inverted.read_postings_from_terminfo(&l.info, IndexRecordOption::WithFreqsAndPositions)?;
            for &(s, doc) in docs.iter().filter(|(s, _)| *s as usize == l.seg) {
                let at = postings.doc();
                if at == TERMINATED {
                    break;
                }
                if at > doc || postings.seek(doc) != doc {
                    continue;
                }
                buf.clear();
                postings.positions(&mut buf);
                out.entry((s, doc)).or_insert_with(|| vec![Vec::new(); n])[w].extend_from_slice(&buf);
            }
        }
    }
    for lists in out.values_mut() {
        for l in lists.iter_mut() {
            l.sort_unstable();
            l.dedup();
        }
    }
    Ok(out)
}

/// (a) the typed words side by side in the typed order: a position p of the first word, then each next word i after the one before it
/// and at most `gaps[i]` places after it (1 for every word when no small word was typed: p + i for word i, as before SA1).
fn together_in(lists: &[Vec<u32>], gaps: &[u32]) -> bool {
    lists[0].iter().any(|&p| {
        let mut at: Vec<u32> = vec![p];
        for (l, &gap) in lists.iter().zip(gaps).skip(1) {
            at = l.iter().copied().filter(|&q| at.iter().any(|&a| q > a && q - a <= gap)).collect();
            if at.is_empty() {
                return false;
            }
        }
        true
    })
}

/// (b) the typed words in the typed order, the last within `window` words of the first: from each position of the first word, the
/// nearest later position of each next word (the earliest end for that start).
fn near_in(lists: &[Vec<u32>], window: u32) -> bool {
    lists[0].iter().any(|&p| {
        let mut at = p;
        for l in &lists[1..] {
            let next = l.partition_point(|&x| x <= at);
            let Some(&q) = l.get(next) else { return false };
            at = q;
        }
        at - p <= window
    })
}

#[cfg(test)]
#[path = "rank_split_tests.rs"]
mod rank_split_tests;

#[path = "forms_count.rs"]
pub mod forms_count;

#[path = "small_words.rs"]
pub mod small_words;

#[path = "forms_cache.rs"]
mod forms_cache;

/// unit SR7b: the order C3, in two stages (the scorer, the stage times, the engine's live test).
#[path = "rank_score.rs"]
pub mod rank_score;

/// unit SR6: the forms of a typed word (moved from this file, step 1).
#[path = "forms_walk.rs"]
mod forms_walk;
use forms_walk::*;

#[cfg(test)]
#[path = "first_page_tests.rs"]
mod first_page_tests;

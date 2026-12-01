//! search-rank (unit T2.2): the lead's measure of a query on a real index, NUMBERS ONLY (never a stored word, never an id): per typed
//! word the stored forms per tier and the mails per (tier, field); the mails a word reaches only through the recipients; the query's
//! match count; the rank of the first mail of (a) TOGETHER and of (b) NEAR today (A149's order) and under T2.1. Read by
//! `examples/forms_count.rs`; the app never calls it. It opens the index folder read only and writes nothing.
use super::*;
use std::collections::{HashMap, HashSet};

/// The tiers' names, in the order of their numbers (WHOLE, START, INSIDE, NEAR).
pub const TIERS: [&str; 4] = ["whole", "start", "inside", "near"];
/// The searchable fields' names, in the order of `Fields::searchable`.
pub const FIELDS: [&str; 5] = ["subject", "sender", "recipients", "body", "attachments"];

/// One typed word's counts.
pub struct WordCount {
    pub letters: usize,
    /// Distinct stored forms per tier.
    pub forms: [usize; 4],
    /// Mails per (tier, field): a mail is counted under a tier and a field when a form of that tier stands in that field.
    pub mails: [[usize; 5]; 4],
    /// Mails the word reaches only through the recipients (no other field holds a form of it).
    pub only_recipients: usize,
}

/// The counts of one query.
pub struct FormsCount {
    pub words: Vec<WordCount>,
    pub phrases: usize,
    pub matches: usize,
    /// The 1-based rank today (A149's order) and under T2.1 of the first mail of (a), and of (b); None: no such mail.
    pub together_first: Option<(usize, usize)>,
    pub near_first: Option<(usize, usize)>,
}

/// Count `query` on the index in `folder` (opened read only; its schema must be this crate's).
pub fn forms_count(folder: &std::path::Path, query: &str) -> Result<FormsCount, Error> {
    let (schema, fields) = crate::schema::build();
    let index = Index::open_in_dir(folder).map_err(|e| Error::Index(e.to_string()))?;
    if index.schema() != schema {
        return Err(Error::Io("the index's schema is not this crate's".into()));
    }
    crate::schema::register_analyzer(&index);
    let reader = index.reader()?;
    let searcher = reader.searcher();
    let searchable = fields.searchable();
    let to_bit: u8 = 1u8 << searchable.iter().position(|f| *f == fields.to).unwrap_or(0);
    let head_bits: u8 = searchable.iter().enumerate().filter(|(_, f)| **f == fields.subject || **f == fields.from).fold(0u8, |b, (i, _)| b | (1u8 << i));
    let (phrases, bare) = split_phrases(query);
    let mut out = FormsCount { words: Vec::new(), phrases: phrases.len(), matches: 0, together_first: None, near_first: None };
    let mut matched: Option<Found> = None;
    let mut bare_forms: Vec<Vec<Located>> = Vec::new();
    let mut heads: HashMap<(u32, u32), u8> = HashMap::new();
    let mut seen: Vec<String> = Vec::new();
    for (word, _, _) in words_of(&index, &bare) {
        if seen.contains(&word) {
            continue;
        }
        seen.push(word.clone());
        let forms = forms_of(&searcher, &fields, &word, true)?;
        let mut count = WordCount { letters: word.chars().count(), forms: [0; 4], mails: [[0; 5]; 4], only_recipients: 0 };
        let mut terms: [HashSet<&str>; 4] = Default::default();
        let mut by: HashMap<(u8, usize), HashSet<(u32, u32)>> = HashMap::new();
        for l in &forms {
            terms[l.tier as usize].insert(l.term.as_str());
            let one = docs_of(&searcher, &fields, std::slice::from_ref(l))?;
            by.entry((l.tier, l.field)).or_default().extend(one.keys().copied());
        }
        for t in 0..4 {
            count.forms[t] = terms[t].len();
            for f in 0..5 {
                count.mails[t][f] = by.get(&(t as u8, f)).map_or(0, |s| s.len());
            }
        }
        let found = if forms.is_empty() { Found::new() } else { docs_of(&searcher, &fields, &forms)? };
        count.only_recipients = found.values().filter(|(_, bits)| *bits == to_bit).count();
        out.words.push(count);
        for (d, (_, bits)) in &found {
            if bits & head_bits != 0 {
                *heads.entry(*d).or_default() += 1;
            }
        }
        bare_forms.push(forms.into_iter().filter(|l| l.tier <= START).collect());
        meet(found, &mut matched);
    }
    for phrase in &phrases {
        meet(docs_of_phrase(&index, &fields, &searcher, phrase)?, &mut matched);
    }
    let Some(matched) = matched else { return Ok(out) };
    out.matches = matched.len();
    let words = bare_forms.len();
    let groups = if words >= 2 && bare_forms.iter().all(|f| !f.is_empty()) { together(&searcher, &fields, &bare_forms, &matched)? } else { Groups::new() };
    let mut today: Vec<((u32, u32), (u8, u8))> = matched.iter().map(|(d, (k, _))| (*d, *k)).collect();
    today.sort_by(|a, b| a.1.cmp(&b.1).then(b.0.cmp(&a.0)));
    let mut next: Vec<((u32, u32), f64)> = matched.iter()
        .map(|(d, (k, _))| (*d, score_for(words, groups.get(d).copied().unwrap_or(0), heads.get(d).copied().unwrap_or(0), *k)))
        .collect();
    next.sort_by(|a, b| b.1.total_cmp(&a.1).then(b.0.cmp(&a.0)));
    let rank_in = |list: &[(u32, u32)], d: &(u32, u32)| list.iter().position(|x| x == d).map(|i| i + 1);
    let today_ids: Vec<(u32, u32)> = today.iter().map(|x| x.0).collect();
    let next_ids: Vec<(u32, u32)> = next.iter().map(|x| x.0).collect();
    let first_of = |want: &[u8]| today_ids.iter().find(|d| groups.get(d).is_some_and(|g| want.contains(g))).copied();
    out.together_first = first_of(&[3, 4]).and_then(|d| Some((rank_in(&today_ids, &d)?, rank_in(&next_ids, &d)?)));
    out.near_first = first_of(&[1, 2]).and_then(|d| Some((rank_in(&today_ids, &d)?, rank_in(&next_ids, &d)?)));
    Ok(out)
}

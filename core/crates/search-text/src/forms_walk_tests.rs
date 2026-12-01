//! unit SR6: the two-stage forms (step 2) and one walk for all typed words with the kept forms (step 3) give, word by word, the list
//! the walk before SR6 (`walk_forms`, unchanged) gives: the same index words, tiers, segments, fields and word-list entries, in the
//! same order. On indexes of 1, 12 and 40 segments (no merge), with the inside walk's limit (SUBSTRING_SCAN_MAX) cutting and not
//! cutting, the near rule on and off, words under SUBSTRING_MIN_CHARS letters, a word held by nothing, near-word cases (a word with
//! no form; a word whose near word is read before its first inside form; a near word that is also an inside form).
use super::*;
use tantivy::{Index, IndexReader, TantivyDocument};

type Row = (usize, usize, String, u8, tantivy::postings::TermInfo);

fn rows(v: &[Located]) -> Vec<Row> {
    v.iter().map(|l| (l.seg, l.field, l.term.clone(), l.tier, l.info.clone())).collect()
}

/// The typed words, one per case of the walk (comments: what the invented mails hold for it).
const WORDS: [&str; 10] = [
    "ab",      // under SUBSTRING_MIN_CHARS letters: the word itself only ("ab" is held)
    "zq",      // under SUBSTRING_MIN_CHARS letters, held by nothing
    "new",     // 3 letters: whole, start (news, newsletter) and inside (renew, renewal)
    "budget",  // whole, start (budgets) and inside (xbudgety)
    "rojec",   // no whole or start form; "rojc" in a subject (near, read before any inside form), then "project" and "xrojec" (inside;
               // "xrojec" also near): today's walk keeps the inside forms only
    "reviw",   // no form at all: "review" one letter away (near)
    "projetc", // no form at all: "project" by two neighbouring letters swapped (near)
    "qqqqqqq", // held by nothing, no near word
    "client",  // whole in the subject and the sender's address, start (clients) in the body
    "firm",    // whole, inside (confirm, affirm), start (firmware) in an attachment
];

/// The invented mails' texts: (subject, from, to, body, attachments).
const MAILS: [(&str, &str, &str, &str, &str); 8] = [
    ("Budget review", "Ann Client ann@client.test", "owner@example.test", "the budget of the week and the review of it ab", ""),
    ("News", "Bob bob@news.test", "owner@example.test", "newsletter renew renewal budgets xbudgety", "plan.pdf firmware notes"),
    ("Rojc plan", "Cy cy@firm.test", "owner@example.test", "the project and xrojec", ""),
    ("Clients", "Di di@ext.test", "owner@example.test", "clients confirm affirm firm", ""),
    ("Weekly", "Ed ed@ext.test", "owner@example.test", "previews of the reviews new", "review.pdf the review"),
    ("Client call", "Fay fay@client.test", "owner@example.test", "a call with the client about the new project", ""),
    ("Renewal", "Gil gil@ext.test", "owner@example.test", "renewal of the firm contract", ""),
    ("Note", "Hal hal@ext.test", "owner@example.test", "a short note", ""),
];

/// An index in a temp folder: the invented mails spread over `segments` commits (one writer thread, no merge), each commit also
/// holding `filler` words found once (in the body) so the inside walk's limit can be reached. The folder is removed at the end of
/// the test by the caller.
fn build(segments: usize, filler: usize) -> (std::path::PathBuf, Index, Fields, IndexReader) {
    // SR7h: a number per folder of this program beside the clock (two tests with the same sizes on two threads drew one name)
    static NEXT: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
    let n = NEXT.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
    let dir = std::env::temp_dir().join(format!("whoosh-sr6-{}-{}-{}-{n}-{}", segments, filler, std::process::id(), std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    let (schema, fields) = crate::schema::build();
    let index = Index::create_in_dir(&dir, schema).unwrap();
    crate::schema::register_analyzer(&index);
    let mut writer = index.writer_with_num_threads::<TantivyDocument>(1, crate::limits::WRITER_HEAP_BYTES).unwrap();
    writer.set_merge_policy(Box::new(tantivy::indexer::NoMergePolicy));
    let per_segment = filler / segments.max(1);
    let mut n = 0u64;
    for s in 0..segments {
        // each segment holds some of the mails (all of them in the last), so the forms stand in several segments
        for (i, (subject, from, to, body, attachments)) in MAILS.iter().enumerate() {
            if s + 1 != segments && (i + s) % 3 != 0 {
                continue;
            }
            let mut d = TantivyDocument::default();
            d.add_text(fields.id, format!("m{n}"));
            d.add_u64(fields.rowid, n + 1);
            d.add_u64(fields.stamp, 1);
            d.add_text(fields.subject, subject);
            d.add_text(fields.from, from);
            d.add_text(fields.to, to);
            d.add_text(fields.body, body);
            d.add_text(fields.attachments, attachments);
            writer.add_document(d).unwrap();
            n += 1;
        }
        // the filler: words found once, 1,000 to a mail
        let mut left = per_segment;
        while left > 0 {
            let take = left.min(1_000);
            let words: Vec<String> = (0..take).map(|k| format!("k{s:02}x{k:04}y{left}")).collect();
            let mut d = TantivyDocument::default();
            d.add_text(fields.id, format!("f{n}"));
            d.add_u64(fields.rowid, n + 1);
            d.add_u64(fields.stamp, 1);
            d.add_text(fields.body, words.join(" "));
            writer.add_document(d).unwrap();
            n += 1;
            left -= take;
        }
        writer.commit().unwrap();
    }
    writer.wait_merging_threads().unwrap();
    let reader: IndexReader = index.reader_builder().reload_policy(tantivy::ReloadPolicy::Manual).try_into().unwrap();
    (dir, index, fields, reader)
}

/// The index words the inside walk would read with no limit (every entry of the fields it reads, over the segments).
fn walked_words(searcher: &tantivy::Searcher, fields: &Fields) -> usize {
    let mut all = 0;
    for seg in searcher.segment_readers() {
        for field in fields.searchable() {
            if field != fields.to {
                all += seg.inverted_index(field).map(|i| i.terms().num_terms()).unwrap_or(0);
            }
        }
    }
    all
}

/// Every check of one index: per word and in one batch, the near rule on and off, the two stages and the kept forms.
fn check(segments: usize, filler: usize, cuts: bool) {
    let (dir, _index, fields, reader) = build(segments, filler);
    let searcher = reader.searcher();
    assert_eq!(searcher.segment_readers().len(), segments, "the index holds the planned segments");
    let all = walked_words(&searcher, &fields);
    assert_eq!(all > crate::limits::SUBSTRING_SCAN_MAX, cuts, "the inside walk's limit cuts ({all} words) as planned");
    for near in [true, false] {
        let before: Vec<Vec<Row>> = WORDS.iter().map(|w| rows(&walk_forms(&searcher, &fields, w, near).unwrap())).collect();
        // the cases are really there (on the index with no filler cut): forms of each tier and near words
        if !cuts && near {
            let tiers: Vec<std::collections::HashSet<u8>> = before.iter().map(|r| r.iter().map(|x| x.3).collect()).collect();
            assert!(tiers[2].contains(&WHOLE) && tiers[2].contains(&START) && tiers[2].contains(&INSIDE), "new: whole, start and inside");
            assert!(tiers[4] == [INSIDE].into_iter().collect::<std::collections::HashSet<u8>>(), "rojec: its inside form only (the near words read before it are dropped)");
            assert!(tiers[5] == [NEAR].into_iter().collect::<std::collections::HashSet<u8>>() && tiers[6] == [NEAR].into_iter().collect::<std::collections::HashSet<u8>>(), "reviw and projetc: near words");
            assert!(before[1].is_empty() && before[7].is_empty(), "zq and qqqqqqq: nothing");
        }
        // step 2: one word at a time through the two stages
        for (i, w) in WORDS.iter().enumerate() {
            let fast = forms_fast(&searcher, &fields, w).unwrap();
            assert!(fast.iter().all(|l| l.tier == WHOLE || l.tier == START), "{w}: the first stage holds whole and start forms only");
            let slow = forms_slow_many(&searcher, &fields, &[(*w, fast.as_slice())], near, &|| true).unwrap().expect("never stopped").pop().unwrap();
            assert!(slow.iter().all(|l| l.tier == INSIDE || l.tier == NEAR), "{w}: the second stage holds inside and near forms only");
            assert_eq!(rows(&forms_join(w, fast, slow)), before[i], "{w}: the two stages joined, near {near}, {segments} segments");
            assert_eq!(rows(&walk_forms_many(&searcher, &fields, &[*w], near).unwrap()[0]), before[i], "{w}: one word's walk");
        }
        // step 2: all the words by ONE stream, and again in the reverse order
        let batch = walk_forms_many(&searcher, &fields, &WORDS, near).unwrap();
        for (i, w) in WORDS.iter().enumerate() {
            assert_eq!(rows(&batch[i]), before[i], "{w}: in one walk for all, near {near}, {segments} segments");
        }
        let reversed: Vec<&str> = WORDS.iter().rev().copied().collect();
        let batch = walk_forms_many(&searcher, &fields, &reversed, near).unwrap();
        for (i, w) in reversed.iter().enumerate() {
            assert_eq!(rows(&batch[i]), before[WORDS.len() - 1 - i], "{w}: in one walk for all, reverse order");
        }
        // SR6b ruling 3: the two stages with per-segment kept forms (walked, then kept): the same lists when the limit is not
        // reached; when it is, every form of today's list is still there, and the forms it adds are counted (printed, numbers only)
        for round in 0..2 {
            let (two, walk) = forms_two_stage(&searcher, &fields, &WORDS, near, &|| true).unwrap().expect("never stopped");
            assert_eq!(walk.walked + walk.kept, segments, "round {round}: every segment read or kept");
            if round == 1 {
                assert_eq!(walk.walked, 0, "the second time every segment is kept");
            }
            if !cuts {
                assert_eq!(walk.guard_hits, 0, "no segment and field holds SUBSTRING_SCAN_MAX words here");
            } else if round == 0 {
                println!("sr6b {segments} segments, near {near}: guard hits {}", walk.guard_hits);
            }
            for (i, w) in WORDS.iter().enumerate() {
                let now = rows(&two[i]);
                if cuts {
                    assert!(before[i].iter().all(|r| now.contains(r)), "{w}: every form of today's list stays (limit reached)");
                    if round == 0 {
                        println!("sr6b {segments} segments, near {near}, word {}: today {} forms, per segment {} forms, added {}", i + 1, before[i].len(), now.len(), now.iter().filter(|r| !before[i].contains(r)).count());
                    }
                } else {
                    assert_eq!(now, before[i], "{w}: two stages with per-segment kept forms, round {round}, near {near}");
                }
            }
        }
        // step 3: the kept forms, walked once then read from the map, and forms_of
        let words: Vec<String> = WORDS.iter().map(|w| w.to_string()).collect();
        for round in 0..2 {
            let many = forms_many(&searcher, &fields, &words, near).unwrap();
            for (i, w) in WORDS.iter().enumerate() {
                assert_eq!(rows(&many[i]), before[i], "{w}: forms_many round {round}, near {near}");
                assert_eq!(rows(&forms_of(&searcher, &fields, w, near).unwrap()), before[i], "{w}: forms_of round {round}");
            }
        }
    }
    drop(searcher);
    drop(reader);
    std::fs::remove_dir_all(&dir).unwrap();
}

#[test]
fn sr6_forms_one_segment_limit_not_reached() {
    check(1, 0, false);
}

#[test]
fn sr6_forms_12_segments_limit_not_reached() {
    check(12, 0, false);
}

#[test]
fn sr6_forms_40_segments_limit_not_reached() {
    check(40, 0, false);
}

#[test]
fn sr6_forms_one_segment_limit_cuts() {
    check(1, crate::limits::SUBSTRING_SCAN_MAX + 20_000, true);
}

#[test]
fn sr6_forms_12_segments_limit_cuts() {
    check(12, crate::limits::SUBSTRING_SCAN_MAX + 24_000, true);
}

#[test]
fn sr6_forms_40_segments_limit_cuts() {
    check(40, crate::limits::SUBSTRING_SCAN_MAX + 40_000, true);
}

// ---- unit SR6b ----

/// Ruling 1: a word whose first stage holds SUBSTRING_EXPANSIONS_MAX distinct words or more takes no second stage, and its list is
/// today's, element by element. The word "budget" gets 1,100 start forms ("budget0000" ...) and inside forms ("xbudgety",
/// "zbudget0001"), so today's walk reads inside forms that the cut then drops.
#[test]
fn sr6b_a_full_first_stage_takes_no_second_stage_and_gives_the_same_list() {
    let (dir, index, fields, _reader) = build(3, 0);
    {
        let mut writer = index.writer_with_num_threads::<TantivyDocument>(1, crate::limits::WRITER_HEAP_BYTES).unwrap();
        writer.set_merge_policy(Box::new(tantivy::indexer::NoMergePolicy));
        let starts: Vec<String> = (0..crate::limits::SUBSTRING_EXPANSIONS_MAX + 100).map(|k| format!("budget{k:04}")).collect();
        let mut d = TantivyDocument::default();
        d.add_text(fields.id, "full");
        d.add_u64(fields.rowid, 999_999);
        d.add_u64(fields.stamp, 1);
        d.add_text(fields.body, format!("{} xbudgety zbudget0001", starts.join(" ")));
        writer.add_document(d).unwrap();
        writer.commit().unwrap();
        writer.wait_merging_threads().unwrap();
    }
    let reader: IndexReader = index.reader_builder().reload_policy(tantivy::ReloadPolicy::Manual).try_into().unwrap();
    let searcher = reader.searcher();
    for near in [true, false] {
        let before = rows(&walk_forms(&searcher, &fields, "budget", near).unwrap());
        let fast = forms_fast(&searcher, &fields, "budget").unwrap();
        assert!(fast_is_full(&fast), "the first stage is full");
        let slow = forms_slow_many(&searcher, &fields, &[("budget", fast.as_slice())], near, &|| true).unwrap().expect("never stopped");
        assert!(slow[0].is_empty(), "a full first stage takes no second stage");
        let (kept, walk) = forms_slow_kept(&searcher, &fields, &[("budget", fast.as_slice())], near, &|| true).unwrap().expect("never stopped");
        assert!(kept[0].is_empty() && walk.walked == 0 && walk.kept == 0, "the per-segment stage reads nothing for it: {walk:?}");
        assert_eq!(rows(&walk_forms_many(&searcher, &fields, &["budget"], near).unwrap()[0]), before, "the same list, near {near}");
        assert_eq!(rows(&forms_two_stage(&searcher, &fields, &["budget"], near, &|| true).unwrap().unwrap().0[0]), before, "two stages: the same list");
        // the list is today's: the whole word and 999 start forms, no inside form
        assert!(before.iter().all(|r| r.3 != INSIDE), "today's list holds no inside form either");
    }
    drop(searcher);
    drop(reader);
    std::fs::remove_dir_all(&dir).unwrap();
}

/// Ruling 2: the second stage asks `go_on` before each segment and field; a "no" ends it with None, and nothing it read is kept:
/// the next full call reads every segment. A "yes" every time gives the lists of `walk_forms`.
#[test]
fn sr6b_the_second_stage_stops_when_asked_and_keeps_nothing() {
    let (dir, _index, fields, reader) = build(12, 0);
    let searcher = reader.searcher();
    let fast: Vec<Vec<Located>> = WORDS.iter().map(|w| forms_fast(&searcher, &fields, w).unwrap()).collect();
    let asks: Vec<(&str, &[Located])> = WORDS.iter().zip(&fast).map(|(w, f)| (*w, f.as_slice())).collect();
    // no at once, and no after some reads
    for allowed in [0usize, 1, 5, 17] {
        let asked = std::cell::Cell::new(0usize);
        let go_on = || {
            asked.set(asked.get() + 1);
            asked.get() <= allowed
        };
        assert!(forms_slow_many(&searcher, &fields, &asks, true, &go_on).unwrap().is_none(), "today's second stage stops after {allowed} reads");
        assert_eq!(asked.get(), allowed + 1, "go_on is asked before each read until its no");
        asked.set(0);
        assert!(forms_slow_kept(&searcher, &fields, &asks, true, &go_on).unwrap().is_none(), "the per-segment stage stops after {allowed} reads");
        assert_eq!(asked.get(), allowed + 1, "go_on is asked before each read until its no (per segment)");
    }
    // nothing was kept by the stopped walks: every segment is read now
    let (lists, walk) = forms_slow_kept(&searcher, &fields, &asks, true, &|| true).unwrap().expect("never stopped");
    assert_eq!(walk.walked, 12, "a stopped walk keeps nothing: every segment is read: {walk:?}");
    // go_on asked once per segment and field read (4 fields: the recipients are not read); a yes each time gives today's lists
    let asked = std::cell::Cell::new(0usize);
    let count = || {
        asked.set(asked.get() + 1);
        true
    };
    let today = forms_slow_many(&searcher, &fields, &asks, true, &count).unwrap().expect("never stopped");
    assert_eq!(asked.get(), 12 * 4, "asked before each of the 48 segment and field reads");
    for (i, w) in WORDS.iter().enumerate() {
        let before = rows(&walk_forms(&searcher, &fields, w, true).unwrap());
        assert_eq!(rows(&forms_join(w, fast[i].clone(), today[i].clone())), before, "{w}: today's second stage, go_on yes");
        assert_eq!(rows(&forms_join(w, fast[i].clone(), lists[i].clone())), before, "{w}: the per-segment second stage, go_on yes");
    }
    drop(searcher);
    drop(reader);
    std::fs::remove_dir_all(&dir).unwrap();
}

/// Ruling 3: after a commit only the new segment is read; after a merge only the merged segment; the lists stay `walk_forms`' (the
/// limit is not reached here).
#[test]
fn sr6b_a_commit_reads_one_segment_and_a_merge_reads_the_merged_one() {
    let (dir, index, fields, reader) = build(12, 0);
    let words: Vec<&str> = WORDS.to_vec();
    let check_lists = |searcher: &tantivy::Searcher, two: &[Vec<Located>]| {
        for (i, w) in WORDS.iter().enumerate() {
            assert_eq!(rows(&two[i]), rows(&walk_forms(searcher, &fields, w, true).unwrap()), "{w}: the same list");
        }
    };
    let (two, walk) = forms_two_stage(&reader.searcher(), &fields, &words, true, &|| true).unwrap().unwrap();
    assert_eq!((walk.walked, walk.kept), (12, 0), "the first search reads the 12 segments");
    check_lists(&reader.searcher(), &two);
    let mut writer = index.writer_with_num_threads::<TantivyDocument>(1, crate::limits::WRITER_HEAP_BYTES).unwrap();
    writer.set_merge_policy(Box::new(tantivy::indexer::NoMergePolicy));
    // one more mail, committed: 13 segments, one read
    let mut d = TantivyDocument::default();
    d.add_text(fields.id, "late");
    d.add_u64(fields.rowid, 999_999);
    d.add_u64(fields.stamp, 1);
    d.add_text(fields.body, "a late note about the new client project and a renewal");
    writer.add_document(d).unwrap();
    writer.commit().unwrap();
    reader.reload().unwrap();
    assert_eq!(reader.searcher().segment_readers().len(), 13);
    let (two, walk) = forms_two_stage(&reader.searcher(), &fields, &words, true, &|| true).unwrap().unwrap();
    assert_eq!((walk.walked, walk.kept), (1, 12), "after a commit only the new segment is read");
    check_lists(&reader.searcher(), &two);
    // a merge of three segments: 11 segments, the merged one read
    let ids: Vec<tantivy::index::SegmentId> = reader.searcher().segment_readers().iter().take(3).map(|s| s.segment_id()).collect();
    writer.merge(&ids).wait().unwrap();
    reader.reload().unwrap();
    assert_eq!(reader.searcher().segment_readers().len(), 11, "the merge made one segment of three");
    let (two, walk) = forms_two_stage(&reader.searcher(), &fields, &words, true, &|| true).unwrap().unwrap();
    assert_eq!((walk.walked, walk.kept), (1, 10), "after a merge only the merged segment is read");
    check_lists(&reader.searcher(), &two);
    writer.wait_merging_threads().unwrap();
    drop(reader);
    std::fs::remove_dir_all(&dir).unwrap();
}

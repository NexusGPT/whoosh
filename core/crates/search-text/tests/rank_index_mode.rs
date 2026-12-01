//! UNIT SR3: the numbers-only mode for a real index (tests/mail_corpus/methods.rs `index_report`, run by examples/rank_compare.rs
//! `--index <folder>`), tested on the invented corpora only. The lead runs `cargo test -p search-text --test rank_index_mode 2>&1`.
//! - every line the mode prints is labels from `LABELS` and numbers (digits, a dot, a minus sign), separated by spaces;
//! - the mode writes nothing in the index folder (no lock file, no other file);
//! - a folder whose index lacks a field, or keeps no positions in the body, gives ONE code line and exit 3, without a panic;
//! - SR7c (the lead's ruling 4 of 30 Nov): the mirror (`today_mirror`) is the order BEFORE 30 Nov (the product follows C3 since SR7b);
//!   its equality test with the product is removed; the mode's first line says its T0 column is that order. The PRODUCT is not a
//!   candidate of the mode: a real index comes without its store and the product's search needs one (it would cost a product line).
mod common;
mod mail_corpus;
#[path = "mail_corpus/methods.rs"]
mod methods;

use common::*;

const SEARCHES: [&str; 6] = ["consulting firm client new project", "ilse marbeck", "invoice", "budget review", "lease apartment deposit return", "pasport"];

fn is_number(t: &str) -> bool {
    let t = t.strip_prefix('-').unwrap_or(t);
    let mut parts = t.splitn(2, '.');
    let a = parts.next().unwrap_or("");
    let b = parts.next();
    !a.is_empty() && a.chars().all(|c| c.is_ascii_digit()) && b.is_none_or(|b| !b.is_empty() && b.chars().all(|c| c.is_ascii_digit()))
}

#[test]
fn the_index_mode_prints_labels_and_numbers_only() {
    let (dir, _index, all) = mail_corpus::corpus("sr3-mode");
    let ids: Vec<String> = all.iter().map(|m| m.id.clone()).collect();
    for q in SEARCHES {
        let mut buf: Vec<u8> = Vec::new();
        let code = methods::index_report(&dir.index(), q, &mut buf);
        let text = String::from_utf8(buf).unwrap();
        assert_eq!(code, 0, "search {q:?}: exit {code}; output:\n{text}");
        assert!(text.lines().count() > 10, "search {q:?}: too few lines:\n{text}");
        for line in text.lines() {
            for t in line.split(' ') {
                assert!(methods::LABELS.contains(&t) || is_number(t), "search {q:?}: the token {t:?} is neither a label nor a number, in the line {line:?}");
            }
        }
        for w in methods::bare_words(q) {
            assert!(!text.split_whitespace().any(|t| t == w), "search {q:?}: a typed word is printed");
        }
        assert!(!ids.iter().any(|id| text.contains(id.as_str())), "search {q:?}: an id is printed");
    }
}

#[test]
fn the_index_mode_writes_nothing_in_the_folder() {
    let (dir, index, _all) = mail_corpus::corpus("sr3-nowrite");
    // the product's own worker is idle before the listing (its first build is done when `open` returns)
    let mut waited = 0;
    while (index.busy() || index.pending() > 0) && waited < 100 {
        std::thread::sleep(std::time::Duration::from_millis(50));
        waited += 1;
    }
    let before = methods::listing(&dir.index());
    let mut buf: Vec<u8> = Vec::new();
    let code = methods::index_report(&dir.index(), SEARCHES[0], &mut buf);
    let after = methods::listing(&dir.index());
    assert_eq!(code, 0, "exit {code}");
    assert_eq!(before, after, "the index folder changed during the report");
}

fn report_on_schema(tag: &str, body_positions: bool, with_rowid: bool) -> (i32, String) {
    use tantivy::schema::{IndexRecordOption, NumericOptions, Schema, TextFieldIndexing, TextOptions, STORED, STRING};
    let dir = TempDir::new(tag);
    let folder = dir.index();
    std::fs::create_dir_all(&folder).unwrap();
    let full = TextOptions::default().set_indexing_options(TextFieldIndexing::default().set_index_option(IndexRecordOption::WithFreqsAndPositions));
    let freqs = TextOptions::default().set_indexing_options(TextFieldIndexing::default().set_index_option(IndexRecordOption::WithFreqs));
    let mut b = Schema::builder();
    b.add_text_field("id", STRING | STORED);
    if with_rowid {
        b.add_u64_field("rowid", NumericOptions::default().set_indexed().set_fast());
    }
    b.add_u64_field("stamp", NumericOptions::default().set_fast());
    for name in ["subject", "from", "to", "attachments"] {
        b.add_text_field(name, full.clone());
    }
    b.add_text_field("body", if body_positions { full } else { freqs });
    let index = tantivy::Index::create_in_dir(&folder, b.build()).unwrap();
    drop(index);
    let mut buf: Vec<u8> = Vec::new();
    let code = methods::index_report(&folder, "invoice", &mut buf);
    (code, String::from_utf8(buf).unwrap())
}

#[test]
fn a_missing_field_gives_one_code_line_and_exit_3() {
    let (code, text) = report_on_schema("sr3-nofield", true, false);
    assert_eq!((code, text.as_str()), (3, "code 31\n"));
}

#[test]
fn a_body_without_positions_gives_one_code_line_and_exit_3() {
    let (code, text) = report_on_schema("sr3-nopos", false, true);
    assert_eq!((code, text.as_str()), (3, "code 32\n"));
}

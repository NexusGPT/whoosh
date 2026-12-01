//! UNIT SR1 (the lead's order of 30 Nov 12:1x): the measuring tool. For each query of tests/rank_corpus (invented mails only), each hit's
//! place, id, date (the mail's received_at_ms in the corpus: higher is newer), score, and the score's parts as score_for (query.rs
//! :714-720) builds them: with `n` content words (n >= 2) score = 10 x group + (6 - (tier x 2 + place)) + min(heads, n) / (n + 1);
//! with n < 2 the score is 6 - (tier x 2 + place) alone (group and heads print "-"). tier: 0 whole, 1 start, 2 inside, 3 near; place:
//! 0 the subject or the sender, 1 the text. The parts are DECODED from the score the search returns (the ranking code is not opened).
//! Usage: `cargo run -p search-text --example rank_parts 2>&1`
#[path = "../tests/common/mod.rs"]
mod common;
#[path = "../tests/rank_corpus/mod.rs"]
mod rank_corpus;

/// (group, tier, place, heads) of `score` for `n` content words; group and heads None when n < 2.
fn parts(score: f64, n: usize) -> (Option<u32>, u32, u32, Option<u32>) {
    let (group, rest) = if n >= 2 { let g = (score / 10.0).floor(); (Some(g as u32), score - g * 10.0) } else { (None, score) };
    let a149 = rest.floor();
    let heads = if n >= 2 { Some(((rest - a149) * (n as f64 + 1.0)).round() as u32) } else { None };
    let k = (6.0 - a149) as u32;
    (group, k / 2, k % 2, heads)
}

fn main() {
    let (_dir, index) = rank_corpus::corpus("sr1-parts");
    let dates: Vec<(String, i64)> = rank_corpus::mails().iter().enumerate().map(|(i, m)| (m.0.clone(), 1_000 * (i as i64 + 1))).collect();
    let show = |o: Option<u32>| o.map_or("-".to_string(), |v| v.to_string());
    for (name, q, n) in rank_corpus::QUERIES {
        let hits = index.search_ranked(q, rank_corpus::rows()).unwrap();
        println!("query {name} {q:?}: content words {n}, hits {}", hits.len());
        println!("place\tid\tdate\tscore\tgroup\ttier\tplace_in\theads\tmatched_in");
        for (i, h) in hits.iter().enumerate() {
            let (g, tier, at, heads) = parts(h.score, *n);
            let date = dates.iter().find(|(id, _)| *id == h.message_id).map_or(-1, |(_, d)| *d);
            println!("{}\t{}\t{}\t{:.4}\t{}\t{}\t{}\t{}\t{:?}", i + 1, h.message_id, date, h.score, show(g), tier, at, show(heads), h.matched_in);
        }
        println!();
    }
}

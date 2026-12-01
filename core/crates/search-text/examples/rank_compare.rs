//! UNIT SR2 then SR3 (the lead's orders of 30 Nov): a comparison of ranking methods on the invented corpora. NO line of the product's
//! ranking changes. The candidates, the read-only index view and the numbers-only mode live in tests/mail_corpus/methods.rs.
//!
//! Default run (both invented corpora):
//! - tests/mail_corpus (297 mails, 31 searches): per search and candidate, (1) the average precision over ALL expected mails, (2) the
//!   share of the expected mails in the first 6, (3) the count of mails not expected that stand above the last expected mail (all the
//!   listed ones not expected when an expected mail is not listed, counted in "missing"); the means per candidate and per shape; per
//!   candidate against T0 by average precision: better, same, worse, the worse searches named; for each one-word search where T3 is
//!   worse than T1, the two mails and each part of their scores.
//! - tests/rank_corpus (62 mails since SR7a): per candidate, the broken pairs of owner_order's rules a, b, d, e, f, g and h (h: one
//!   typed word, whole before start before inside, whatever the age and length; f: a mail
//!   holding every typed word whole above every mail holding one only as a START or INSIDE form; g: a short mail lacking one typed word
//!   above every newsletter;
//!   tests/rank_corpus/rules.rs, the same functions owner_order.rs runs); 0 = the owner's order holds. Dates there: one day per mail,
//!   oldest first (the stored dates are one second apart).
//! - The direction tables (both corpora): T3 with one parameter changed at a time, among them a START weight 0.5 with an INSIDE weight
//!   0.1, and T3 itself (START 0.5, INSIDE 0: an inside form admits the mail and adds nothing).
//! The candidates (methods.rs `candidates`): T0 today; T1 BM25F; T2 T1 + proximity; T3 T2 + freshness; T3forced SR2's "one may lack"
//! (four words or more, under every full match); T4plain (three words or more, a mail may lack one word, ranked by its own T3 score);
//! T4scaled (T4 x words found / words typed); T5 (today's group first, then T3); PT3 and PT5 (the person rule on T3 and on T5).
//! The pool of a search: today's matches (the product's `search_ranked`) and, for three typed words or more, the product's matches with
//! one typed word left out.
//!
//! `--index <folder>` (the lead's run on a real index; the search text from RANK_QUERY): NUMBERS ONLY (methods.rs `index_report`).
//! Usage: `cargo run -p search-text --release --example rank_compare 2>&1`
//!        `RANK_QUERY='<words>' cargo run -p search-text --release --example rank_compare -- --index <folder> 2>&1`
#[path = "../tests/common/mod.rs"]
mod common;
#[path = "../tests/mail_corpus/mod.rs"]
mod mail_corpus;
#[path = "../tests/mail_corpus/methods.rs"]
mod methods;
#[path = "../tests/rank_corpus/mod.rs"]
mod rank_corpus;

use mail_corpus::DAY_MS;
use methods::{Doc, Item, View, Word};
use search_text::TextIndex;
use std::collections::{HashMap, HashSet};

/// One search's measures for one candidate.
#[derive(Clone, Copy)]
struct M {
    ap: f64,
    share6: f64,
    above: usize,
    missing: usize,
}

fn measures(order: &[String], want: &[String]) -> M {
    let (mut hits, mut sum, mut last) = (0usize, 0.0f64, None);
    for (k, id) in order.iter().enumerate() {
        if want.contains(id) {
            hits += 1;
            sum += hits as f64 / (k + 1) as f64;
            last = Some(k);
        }
    }
    let n = want.len().max(1) as f64;
    let missing = want.len() - hits;
    let above = if missing > 0 { order.iter().filter(|id| !want.contains(id)).count() } else { last.map_or(0, |l| l + 1 - hits) };
    M { ap: sum / n, share6: order.iter().take(6).filter(|id| want.contains(id)).count() as f64 / n, above, missing }
}

/// The pool of a search from the product: today's matches, then (three typed words or more) the matches with one word left out.
/// `at`: a mail's (age in days, when). Returns the pool, the ids parallel to it, and the typed words outside quotes.
fn pool_for(index: &TextIndex, addr: &HashMap<String, Doc>, text: &str, rows: usize, at: &dyn Fn(&str) -> (f64, f64)) -> (Vec<Item>, Vec<String>, usize) {
    let typed = methods::bare_words(text);
    let (mut pool, mut ids, mut seen) = (Vec::new(), Vec::new(), HashSet::new());
    for h in index.search_ranked(text, rows).unwrap() {
        let Some(d) = addr.get(&h.message_id) else { continue };
        let (age, when) = at(&h.message_id);
        let group = if h.score >= 10.0 { (h.score / 10.0).floor() as u8 } else { 0 };
        pool.push(Item { doc: *d, holds_all: true, today: h.score, group, age, when });
        seen.insert(h.message_id.clone());
        ids.push(h.message_id);
    }
    if typed.len() >= 3 {
        let (phrases, _) = methods::split(text);
        for i in 0..typed.len() {
            let mut sub: Vec<String> = typed.iter().enumerate().filter(|(j, _)| *j != i).map(|(_, t)| t.clone()).collect();
            sub.extend(phrases.iter().map(|p| format!("\"{p}\"")));
            for h in index.search_ranked(&sub.join(" "), rows).unwrap() {
                if seen.contains(&h.message_id) {
                    continue;
                }
                let Some(d) = addr.get(&h.message_id) else { continue };
                let (age, when) = at(&h.message_id);
                pool.push(Item { doc: *d, holds_all: false, today: 0.0, group: 0, age, when });
                seen.insert(h.message_id.clone());
                ids.push(h.message_id);
            }
        }
    }
    (pool, ids, typed.len())
}

/// SR7b: the label shown for a candidate: T0 reads the product's own search, which is C3 since SR7b: PRODUCT.
fn shown(name: &str) -> &str {
    if name == "T0" { "PRODUCT" } else { name }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.get(1).map(String::as_str) == Some("--index") {
        let Some(folder) = args.get(2) else {
            println!("code 36");
            std::process::exit(2);
        };
        let query = std::env::var("RANK_QUERY").unwrap_or_default();
        let code = methods::index_report(std::path::Path::new(folder), &query, &mut std::io::stdout());
        std::process::exit(code);
    }
    mail_corpus_tables();
    rank_corpus_rules();
}

fn mail_corpus_tables() {
    let (dir, index, all) = mail_corpus::corpus("sr3-compare");
    let qs = mail_corpus::queries(&all);
    let v: View = methods::open_view(&dir.index()).unwrap_or_else(|c| panic!("the corpus index does not open: code {c}"));
    let addr = v.addresses();
    let at_of: HashMap<String, i64> = all.iter().map(|m| (m.id.clone(), m.at())).collect();
    let now = all.iter().map(|m| m.at()).max().unwrap() + DAY_MS;
    let at = |id: &str| {
        let t = at_of.get(id).copied().unwrap_or(0);
        ((now - t) as f64 / DAY_MS as f64, t as f64)
    };
    let cands = methods::candidates();
    let rows = mail_corpus::rows();
    println!("tests/mail_corpus: {} mails, {} searches; index documents {}; segments {}", all.len(), qs.len(), v.n, v.searcher.segment_readers().len());
    let mut m: Vec<Vec<M>> = vec![Vec::new(); cands.len()];
    let mut orders: Vec<Vec<Vec<String>>> = vec![Vec::new(); cands.len()];
    let mut kept: Vec<(Vec<Item>, Vec<String>, Vec<Word>)> = Vec::new();
    for q in &qs {
        let (pool, ids, typed) = pool_for(&index, &addr, q.text, rows, &at);
        let words: Vec<Word> = methods::scoring_words(q.text).iter().map(|w| methods::word(&v, w)).collect();
        for (c, (_, cand)) in cands.iter().enumerate() {
            let order: Vec<String> = methods::rank(&v, &words, typed, &pool, *cand).into_iter().map(|(i, _)| ids[i].clone()).collect();
            m[c].push(measures(&order, &q.want));
            orders[c].push(order);
        }
        kept.push((pool, ids, words));
    }
    // SR7b: column 0 is the product's own order (search_ranked), C3 since SR7b: shown as PRODUCT
    let names: Vec<&str> = cands.iter().map(|(n, _)| shown(n)).collect();
    println!();
    println!("average precision per search (columns: {}):", names.join(" "));
    for (i, q) in qs.iter().enumerate() {
        println!("  {:<14} {:<36} {}", q.shape, q.text, (0..cands.len()).map(|c| format!("{:.2}", m[c][i].ap)).collect::<Vec<_>>().join(" "));
    }
    let mean = |c: usize, keep: &dyn Fn(usize) -> bool| {
        let sel: Vec<M> = (0..qs.len()).filter(|i| keep(*i)).map(|i| m[c][i]).collect();
        let k = sel.len().max(1) as f64;
        (sel.iter().map(|x| x.ap).sum::<f64>() / k, sel.iter().map(|x| x.share6).sum::<f64>() / k,
         sel.iter().map(|x| x.above as f64).sum::<f64>() / k, sel.iter().filter(|x| x.missing > 0).count(), sel.len())
    };
    println!();
    println!("per candidate: mean average precision; mean share of the expected mails in the first 6; mean count of mails not expected above the last expected; searches with an expected mail not listed:");
    for (c, name) in names.iter().enumerate() {
        let (ap, s6, above, missing, n) = mean(c, &|_| true);
        println!("  {name:<9} AP {ap:.3}  first6 {s6:.3}  above {above:.2}  missing {missing} of {n}");
    }
    let mut shapes: Vec<&str> = Vec::new();
    for q in &qs {
        if !shapes.contains(&q.shape) {
            shapes.push(q.shape);
        }
    }
    println!();
    println!("per shape (AP / first6 / above), columns: {}:", names.join(" "));
    for shape in &shapes {
        let line: Vec<String> = (0..cands.len()).map(|c| {
            let (ap, s6, above, _, _) = mean(c, &|i| qs[i].shape == *shape);
            format!("{ap:.2}/{s6:.2}/{above:.1}")
        }).collect();
        println!("  {shape:<14} {}", line.join(" "));
    }
    println!();
    println!("per candidate against PRODUCT (column 0, the product's own order) by average precision (better, same, worse; the worse searches):");
    for (c, name) in names.iter().enumerate().skip(1) {
        let (mut better, mut same, mut worse) = (0, 0, Vec::new());
        for (i, q) in qs.iter().enumerate() {
            let d = m[c][i].ap - m[0][i].ap;
            if d > 1e-9 {
                better += 1;
            } else if d < -1e-9 {
                worse.push(format!("{:?} {:.2}<{:.2}", q.text, m[c][i].ap, m[0][i].ap));
            } else {
                same += 1;
            }
        }
        println!("  {name:<9} better {better} same {same} worse {}: {}", worse.len(), worse.join("; "));
    }
    // the one-word searches where T3 is worse than T1
    let (c1, c3) = (names.iter().position(|n| *n == "T1").unwrap(), names.iter().position(|n| *n == "T3").unwrap());
    println!();
    println!("one-word searches where T3 is worse than T1 (AP). The freshness term: fresh = 1.0 x 30 / (30 + age in days), added to T3's score;");
    println!("  it is 1.0 for a mail of today, 0.5 at 30 days, 0.04 at 724 days. One word's BM25F part: idf x t x 2.2 / (1.2 + t), t the fields' weighted counts.");
    for (i, q) in qs.iter().enumerate() {
        if methods::scoring_words(q.text).len() != 1 || m[c3][i].ap >= m[c1][i].ap - 1e-9 {
            continue;
        }
        let (pool, ids, words) = &kept[i];
        let o3 = &orders[c3][i];
        let first_want = o3.iter().position(|id| q.want.contains(id));
        let first_other = o3.iter().position(|id| !q.want.contains(id));
        println!("  {:?}: AP T1 {:.2}, T3 {:.2}", q.text, m[c1][i].ap, m[c3][i].ap);
        for (label, place) in [("expected", first_want), ("other", first_other)] {
            let Some(p3) = place else { continue };
            let id = &o3[p3];
            let Some(k) = ids.iter().position(|x| x == id) else { continue };
            let it = &pool[k];
            let p1 = orders[c1][i].iter().position(|x| x == id).map_or(0, |p| p + 1);
            let (b1, x1, f1) = methods::parts(&v, words, it.doc, &methods::T1, it.age);
            let (b3, x3, f3) = methods::parts(&v, words, it.doc, &methods::T3, it.age);
            println!("    {label:<8} {id:<16} place T1 {p1} T3 {}; age {:.0} days; T1: bm25f {b1:.3} prox {x1:.3} fresh {f1:.3} = {:.3}; T3: bm25f {b3:.3} prox {x3:.3} fresh {f3:.3} = {:.3}",
                     p3 + 1, it.age, b1 + x1 + f1, b3 + x3 + f3);
        }
    }
    direction_on_mail_corpus(&v, &qs, &kept);
    // SR7g: per search holding a small word (the product's rule, small_words.rs): which of its words score (ruling 8)
    println!();
    println!("the small words of the searches (the product's rule): each small word typed beside a content word, and whether it scores");
    for q in &qs {
        let words = methods::bare_words(q.text);
        let small: Vec<&String> = words.iter().filter(|w| search_text::small_words::is_small(w)).collect();
        if small.is_empty() || small.len() == words.len() {
            continue;
        }
        let said: Vec<String> = small.iter().map(|w| format!("{w} {}", if search_text::small_words::small_word_scores(w) { "scores" } else { "does not score" })).collect();
        println!("  {:?}: {}", q.text, said.join(", "));
    }
    // SR5 C: "ilse budget" under the C candidates: the mail placed first and the first expected mail, each part of their keys
    println!();
    println!("SR5: \"ilse budget\" under C1 to C4: the first mail listed and the first expected mail, the parts of their keys");
    if let Some(i) = qs.iter().position(|q| q.text == "ilse budget") {
        let (pool, ids, words) = &kept[i];
        let typed = methods::bare_words(qs[i].text).len();
        for (name, cand) in cands.iter().filter(|(n, _)| n.starts_with('C')) {
            let p = methods::params(*cand).unwrap();
            let keyed: Vec<(String, f64)> = methods::rank(&v, words, typed, pool, *cand).into_iter().map(|(k, key)| (ids[k].clone(), key)).collect();
            let pw = keyed.iter().position(|(id, _)| qs[i].want.contains(id));
            println!("  {name}: the first expected mail at place {}", pw.map_or("-".to_string(), |x| (x + 1).to_string()));
            if let Some((id, key)) = keyed.first() {
                println!("    first:    {}", show_parts(&v, words, pool, ids, id, &p, Some(*key)));
            }
            if let Some(x) = pw {
                println!("    expected: {}", show_parts(&v, words, pool, ids, &keyed[x].0, &p, Some(keyed[x].1)));
            }
        }
    }
}

/// One mail's key and its parts under the parameters `p`: BM25F, proximity, freshness (age in days), C2's form class, the person rule.
fn show_parts(v: &View, words: &[Word], pool: &[Item], ids: &[String], id: &str, p: &methods::P, key: Option<f64>) -> String {
    let Some(k) = ids.iter().position(|x| x == id) else { return format!("{id}: not in the pool") };
    let it = &pool[k];
    let (b, x, f) = methods::parts(v, words, it.doc, p, it.age);
    format!("{id:<12} key {} = bm25f {b:.3} + prox {x:.3} + fresh {f:.3} (age {:.0} days); form class {}; sent by every typed word {}; holds all {}",
            key.map_or("-".to_string(), |k| format!("{k:.3}")), it.age, methods::form_class(words, it.doc), methods::sent_by_all(words, it.doc), it.holds_all)
}

/// The direction table on tests/mail_corpus: per variant of T3, the mean AP, first6 and above.
fn direction_on_mail_corpus(v: &View, qs: &[mail_corpus::Query], kept: &[(Vec<Item>, Vec<String>, Vec<Word>)]) {
    println!();
    println!("the direction of each parameter on tests/mail_corpus (T3, every typed word; one parameter changed at a time; NOT a tuning):");
    for (name, p) in variants() {
        let ms: Vec<M> = qs.iter().zip(kept).map(|(q, (pool, ids, words))| {
            let order: Vec<String> = methods::rank(v, words, methods::bare_words(q.text).len(), pool, methods::Cand::All(p)).into_iter().map(|(k, _)| ids[k].clone()).collect();
            measures(&order, &q.want)
        }).collect();
        let k = ms.len().max(1) as f64;
        println!("  {name:<36} AP {:.3}  first6 {:.3}  above {:.2}", ms.iter().map(|x| x.ap).sum::<f64>() / k,
                 ms.iter().map(|x| x.share6).sum::<f64>() / k, ms.iter().map(|x| x.above as f64).sum::<f64>() / k);
    }
    // SR7e: C5 (C3 plus the typed order's term) at three sizes of its two bonuses
    println!();
    println!("C5 = C3 plus the typed order's term, three sizes (side by side / within the window), on tests/mail_corpus:");
    for (name, p) in c5_sizes() {
        let ms: Vec<M> = qs.iter().zip(kept).map(|(q, (pool, ids, words))| {
            let order: Vec<String> = methods::rank(v, words, methods::bare_words(q.text).len(), pool, methods::Cand::Combined(p, false)).into_iter().map(|(k, _)| ids[k].clone()).collect();
            measures(&order, &q.want)
        }).collect();
        let k = ms.len().max(1) as f64;
        println!("  {name:<36} AP {:.3}  first6 {:.3}  above {:.2}", ms.iter().map(|x| x.ap).sum::<f64>() / k,
                 ms.iter().map(|x| x.share6).sum::<f64>() / k, ms.iter().map(|x| x.above as f64).sum::<f64>() / k);
    }
}

/// SR7e: the three sizes of C5's two bonuses (the product: 2 and 1 in SR7e, 4 and 2 since SR7f).
fn c5_sizes() -> Vec<(&'static str, methods::P)> {
    use methods::{P, C3P, C5P};
    vec![("C5 order 0.5 and 0.25", P { order: [0.5, 0.25], ..C3P }), ("C5 order 2 and 1", P { order: [2.0, 1.0], ..C3P }), ("C5 order 4 and 2 (the product)", C5P)]
}

fn rank_corpus_rules() {
    let (dir, index) = rank_corpus::corpus("sr3-rules");
    let v: View = methods::open_view(&dir.index()).unwrap_or_else(|c| panic!("the corpus index does not open: code {c}"));
    let addr = v.addresses();
    let mails = rank_corpus::mails();
    let n = mails.len();
    let pos: HashMap<String, usize> = mails.iter().enumerate().map(|(i, m)| (m.0.clone(), i)).collect();
    let at = |id: &str| {
        let i = pos.get(id).copied().unwrap_or(0);
        ((n - 1 - i) as f64, i as f64)
    };
    let cands = methods::candidates();
    println!();
    println!("tests/rank_corpus: {n} mails; broken pairs of owner_order's rules per candidate (0 = the owner's order holds)");
    println!("  rule  {}", cands.iter().map(|(name, _)| format!("{:>9}", shown(name))).collect::<Vec<_>>().join(""));
    let mut totals = vec![0usize; cands.len()];
    let mut per_rule = Vec::new();
    for (rule_name, query, rule) in rank_corpus::rules::RULES {
        let (pool, ids, typed) = pool_for(&index, &addr, query, rank_corpus::rows(), &at);
        let words: Vec<Word> = methods::scoring_words(query).iter().map(|w| methods::word(&v, w)).collect();
        let mut line = format!("  {rule_name:<5}");
        for (c, (_, cand)) in cands.iter().enumerate() {
            let got: Vec<(String, f64)> = methods::rank(&v, &words, typed, &pool, *cand).into_iter().map(|(i, key)| (ids[i].clone(), key)).collect();
            let broken = rule(&got).len();
            totals[c] += broken;
            line.push_str(&format!("{broken:>9}"));
        }
        println!("{line}");
        per_rule.push((rule_name, rule, pool, ids, typed, words));
    }
    println!("  total{}", totals.iter().map(|t| format!("{t:>9}")).collect::<Vec<_>>().join(""));
    // SR7g (rule j): the same search with and without a function word: the differences per candidate (0: the same answer)
    let mut line = "  j    ".to_string();
    for (_, cand) in cands.iter() {
        let mut broken = 0;
        for (with, without) in rank_corpus::J_PAIRS {
            let list = |q: &str| -> Vec<(String, f64)> {
                let (pool, ids, typed) = pool_for(&index, &addr, q, rank_corpus::rows(), &at);
                let words: Vec<Word> = methods::scoring_words(q).iter().map(|w| methods::word(&v, w)).collect();
                methods::rank(&v, &words, typed, &pool, *cand).into_iter().map(|(i, key)| (ids[i].clone(), key)).collect()
            };
            broken += rank_corpus::rules::j_same(&list(with), &list(without)).len();
        }
        line.push_str(&format!("{broken:>9}"));
    }
    println!("{line}   (the example's candidates score every typed word: a function word moves them; the PRODUCT column reads the product)");
    println!();
    println!("the direction of each parameter on tests/rank_corpus (T3, every typed word; one parameter changed at a time): broken pairs per rule");
    println!("  {:<36}{}", "variant", per_rule.iter().map(|r| format!("{:>6}", r.0)).collect::<Vec<_>>().join(""));
    for (name, p) in variants() {
        let mut line = format!("  {name:<36}");
        for (_, rule, pool, ids, typed, words) in &per_rule {
            let got: Vec<(String, f64)> =
                methods::rank(&v, words, *typed, pool, methods::Cand::All(p)).into_iter().map(|(i, key)| (ids[i].clone(), key)).collect();
            line.push_str(&format!("{:>6}", rule(&got).len()));
        }
        println!("{line}");
    }
    // SR5 C: every pair of rule f or g a C candidate breaks: the two mails and each part of their keys
    let cands = methods::candidates();
    println!();
    println!("SR5: the pairs of rules f and g that C1 to C4 break (the upper mail first, then the mail at or above it)");
    for (rule_name, _, pool, ids, typed, words) in &per_rule {
        let (upper, lower): (Vec<String>, Vec<String>) = match *rule_name {
            "f" => (rank_corpus::whole_all(), rank_corpus::forms_only()),
            "g" => (rank_corpus::LACK.iter().map(|s| s.to_string()).collect(), rank_corpus::letters()),
            _ => continue,
        };
        for (name, cand) in cands.iter().filter(|(n, _)| n.starts_with('C')) {
            let p = methods::params(*cand).unwrap();
            let keyed: Vec<(String, f64)> = methods::rank(&v, words, *typed, pool, *cand).into_iter().map(|(k, key)| (ids[k].clone(), key)).collect();
            let key_of = |id: &str| keyed.iter().find(|(x, _)| x == id).map(|x| x.1);
            let mut n = 0;
            for u in &upper {
                let ku = key_of(u);
                if ku.is_none() {
                    n += 1;
                    println!("  {rule_name} {name}: {u} is not listed");
                    continue;
                }
                for o in &lower {
                    if let (Some(ku), Some(ko)) = (ku, key_of(o)) {
                        if ko >= ku {
                            n += 1;
                            println!("  {rule_name} {name}:");
                            println!("    upper: {}", show_parts(&v, words, pool, ids, u, &p, Some(ku)));
                            println!("    lower: {}", show_parts(&v, words, pool, ids, o, &p, Some(ko)));
                        }
                    }
                }
            }
            println!("  {rule_name} {name}: {n} pairs broken");
        }
    }
    // SR7e: the rules per size of C5's term (a to h must stay 0)
    println!();
    println!("C5 = C3 plus the typed order's term, three sizes, on tests/rank_corpus: broken pairs per rule");
    println!("  {:<36}{}", "size", per_rule.iter().map(|r| format!("{:>6}", r.0)).collect::<Vec<_>>().join(""));
    for (name, p) in c5_sizes() {
        let mut line = format!("  {name:<36}");
        for (_, rule, pool, ids, typed, words) in &per_rule {
            let got: Vec<(String, f64)> =
                methods::rank(&v, words, *typed, pool, methods::Cand::Combined(p, false)).into_iter().map(|(i, key)| (ids[i].clone(), key)).collect();
            line.push_str(&format!("{:>6}", rule(&got).len()));
        }
        println!("{line}");
    }
}

/// The direction table's variants of T3, one parameter changed at a time from the sources' value (SR2), and the SR3 addition's two
/// inside weights. T3 itself counts a START form 0.5 and an INSIDE form 0 (it admits the mail and adds nothing).
fn variants() -> Vec<(&'static str, methods::P)> {
    use methods::{P, T3};
    vec![("T3 = start 0.5, inside 0", T3), ("k1 2.0", P { k1: 2.0, ..T3 }), ("b 0.5", P { b: 0.5, ..T3 }),
         ("sender and subject weight 2", P { w: [2.0, 2.0, 1.0, 2.0], ..T3 }), ("start 0.25", P { start: 0.25, ..T3 }),
         ("start 0.5, inside 0.1", P { inside: 0.1, ..T3 }), ("freshness weight 3", P { fresh: 3.0, ..T3 })]
}

//! near-words (unit T1.2): a query whose words all have a form is answered the same with the near rule as without it: the same mails,
//! in the same order, with the same scores. `search_ranked_without_near` is the ranked search with the near rule off (the bench's
//! and this test's door; the app never calls it). Written with the tests, before the code: it builds only once the code is in.
mod common;
use common::*;
use search_text::TextIndex;

/// Broken copy (red): in `forms_of`, `if located.is_empty() && !near.is_empty() {` -> `if !near.is_empty() { located.extend(near.drain(..)); }
/// if false {` (near words join every typed word: "budget" also takes "badget").
#[test]
fn a_a_right_query_is_answered_the_same_with_and_without_the_near_rule() {
    let dir = TempDir::new("near-same");
    let store = open_store(&dir);
    insert(&store, vec![
        new_msg(msg("budget", "Budget review", "Ops", "owner@example.test", 1_000), Some("The budget for the quarter."), None),
        new_msg(msg("badget", "Badget review", "Ops", "owner@example.test", 2_000), Some("The badget."), None),
        new_msg(msg("budgets", "Hello", "Ops", "owner@example.test", 3_000), Some("All budgets and the quarter."), None),
        new_msg(msg("plain", "Lunch", "Ops", "owner@example.test", 4_000), Some("Salmon and rice."), None),
    ]);
    let index = TextIndex::open(&store, &dir.index()).unwrap();
    let rows = constant("SEARCH_RANKED_MAX") as usize;
    for q in ["budget", "budget quarter", "quarter", "review", "salmon", "\"the budget\""] {
        let with = index.search_ranked(q, rows).unwrap();
        let without = index.search_ranked_without_near(q, rows).unwrap();
        let pairs = |h: &[contracts::SearchHit]| h.iter().map(|x| (x.message_id.clone(), x.score)).collect::<Vec<_>>();
        assert_eq!(pairs(&with), pairs(&without), "{q}: the same mails, order and scores");
    }
}

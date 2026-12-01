//! UNIT SR3: owner_order's rules, written ONCE and read by tests/owner_order.rs and examples/rank_compare.rs (the lead's order B).
//! Each rule reads a list of (mail id, key) where the key is what the list is ordered by (today: the search's score; a candidate: its
//! own key). A rule holds when every mail it wants above scores STRICTLY above the mails it names below: a tie is a broken pair named
//! "EQUAL" (a tie does not put a mail first, whatever the writer's split; SR2 notes). The result is the broken pairs, empty when the
//! rule holds.
use super::*;

/// The pairs where a mail of `upper` does NOT score strictly above a listed mail that `other` selects: "<upper> <key> EQUAL to|below
/// <other> <key>"; a mail of `upper` not listed is named too.
pub fn not_above(got: &[(String, f64)], upper: &[&str], other: &dyn Fn(&str) -> bool) -> Vec<String> {
    let mut bad = Vec::new();
    for u in upper {
        let Some(su) = got.iter().find(|(id, _)| id.as_str() == *u).map(|x| x.1) else {
            bad.push(format!("{u} is not listed"));
            continue;
        };
        for (id, s) in got.iter().filter(|(id, _)| other(id.as_str())) {
            if *s >= su {
                bad.push(format!("{u} {su:.3} {} {id} {s:.3}", if *s == su { "EQUAL to" } else { "below" }));
            }
        }
    }
    bad
}

/// The mails of `want` score strictly above every other listed mail.
pub fn first_by_score(got: &[(String, f64)], want: &[&str]) -> Vec<String> {
    not_above(got, want, &|id| !want.contains(&id))
}

/// a: every short mail about the subject above every long newsletter (query MAIN).
pub fn a_short_before_letters(got: &[(String, f64)]) -> Vec<String> {
    not_above(got, SHORT, &|id| id.starts_with("letter-"))
}

/// b: the mails the person SENT (name-1, name-2) above every other; the mail naming the person (name-3) above every other but those
/// (query NAME; the lead's rule of 30 Nov 12:4x).
pub fn b_sent_first(got: &[(String, f64)]) -> Vec<String> {
    let sent = ["name-1", "name-2"];
    let mut bad = not_above(got, &sent, &|id| !sent.contains(&id));
    bad.extend(not_above(got, &["name-3"], &|id| !sent.contains(&id) && id != "name-3"));
    bad
}

/// c: the three mails holding the quoted phrase in their subject or text first (query PHRASE).
pub fn c_phrase(got: &[(String, f64)]) -> Vec<String> {
    first_by_score(got, PHRASE_TOP)
}

/// d: the three short mails holding the three words in another order first (query OTHER_ORDER).
pub fn d_other_order(got: &[(String, f64)]) -> Vec<String> {
    first_by_score(got, OTHER_ORDER_TOP)
}

/// e: the three short mails holding the two words first, a small word typed between them (query SMALL_BETWEEN).
pub fn e_small_between(got: &[(String, f64)]) -> Vec<String> {
    first_by_score(got, SMALL_BETWEEN_TOP)
}

/// f (the lead's addition on the forms): a mail holding every typed word WHOLE above every mail that holds a typed word only as the
/// start of a longer word or inside one (query MAIN; the two sets: `whole_all`, `forms_only`).
pub fn f_whole_before_forms(got: &[(String, f64)]) -> Vec<String> {
    let (whole, forms) = (whole_all(), forms_only());
    let upper: Vec<&str> = whole.iter().map(String::as_str).collect();
    not_above(got, &upper, &|id| forms.iter().any(|f| f.as_str() == id))
}

/// g (SR5): every short mail about the subject that lacks one typed word (LACK) above every newsletter (all of them hold the five
/// words, scattered, whole or through forms) (query MAIN). A mail of LACK not listed is a broken pair ("is not listed").
pub fn g_lacking_short_before_letters(got: &[(String, f64)]) -> Vec<String> {
    not_above(got, LACK, &|id| id.starts_with("letter-"))
}

/// h (SR7a, the lead's ruling 1): one typed word: every mail holding it whole above every mail holding it only as the start of a longer
/// word or inside one, and every start above every inside (query ONE), whatever the mails' age and length.
pub fn h_one_word_strict_forms(got: &[(String, f64)]) -> Vec<String> {
    let mut bad = not_above(got, H_WHOLE, &|id| H_START.contains(&id) || H_INSIDE.contains(&id));
    bad.extend(not_above(got, H_START, &|id| H_INSIDE.contains(&id)));
    bad
}

/// i (SR7f): the mail whose attachment's name holds every typed word, the small "07" included, above the mails whose attachment's name
/// holds the others only (query ATTACHED), as C3 ranks it.
pub fn i_attachment_name_as_typed(got: &[(String, f64)]) -> Vec<String> {
    not_above(got, I_MATCH, &|id| id.starts_with("i-other"))
}

/// j (SR7g, ruling 8): the same search typed with a function word (`with`) and without it (`without`): the same mails in the same
/// order with the same scores. The differences, each named.
pub fn j_same(with: &[(String, f64)], without: &[(String, f64)]) -> Vec<String> {
    let mut bad = Vec::new();
    if with.len() != without.len() {
        bad.push(format!("{} hits with the function word, {} without", with.len(), without.len()));
    }
    for (i, (a, b)) in with.iter().zip(without).enumerate() {
        if a.0 != b.0 || (a.1 - b.1).abs() > 1e-9 {
            bad.push(format!("place {}: {} {:.4} with, {} {:.4} without", i + 1, a.0, a.1, b.0, b.1));
        }
    }
    bad
}

pub type Rule = fn(&[(String, f64)]) -> Vec<String>;

/// The rules the lead's order B counts per candidate: (name, query, rule).
pub const RULES: [(&str, &str, Rule); 8] = [("a", MAIN, a_short_before_letters), ("b", NAME, b_sent_first), ("d", OTHER_ORDER, d_other_order),
    ("e", SMALL_BETWEEN, e_small_between), ("f", MAIN, f_whole_before_forms), ("g", MAIN, g_lacking_short_before_letters), ("h", ONE, h_one_word_strict_forms), ("i", ATTACHED, i_attachment_name_as_typed)];

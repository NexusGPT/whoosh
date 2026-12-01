//! Sizes this crate needs that have no row in docs/CONSTANTS.md yet. They are the contract delta
//! "constants to add" in docs/lanes/core-search-text.md; each is named here once and nowhere else.
//! INDEX_LAG_MS, the only number the brief gives, is read from the ledger by the tests.

/// Memory the tantivy writer may use across its threads while it builds segments.
pub const WRITER_HEAP_BYTES: usize = 200_000_000;
/// Indexing threads of the tantivy writer.
pub const WRITER_THREADS: usize = 2;
/// Rows read from SQLite per round while the writer catches up or rebuilds.
pub const BATCH_ROWS: usize = 5_000;
/// After an update of a message or attachment row, this many of the newest rows are re-checked at once
/// (the store's change feed names the table, not the row; see the finding in docs/lanes/core-search-text.md).
pub const RECHECK_TAIL_ROWS: i64 = 2_000;
/// Hits returned when the caller does not say.
pub const DEFAULT_HITS: usize = 50;
/// Characters of a result snippet.
pub const SNIPPET_CHARS: usize = 160;
/// Rowids compared per window while the index is reconciled with the table; new mail is served between windows.
pub const RECONCILE_WINDOW_ROWIDS: i64 = 50_000;
/// search-forms: index words read per field and segment while one typed word is widened (a bound on the walk). docs/CONSTANTS.md row of the same name.
pub const PREFIX_SCAN_MAX: usize = contracts::constants::PREFIX_SCAN_MAX as usize;
/// search-forms: the weight of the typed word itself over a word that only starts with it, so "consultant" ranks a mail holding
/// "consultant" above one holding only "consultants" at the same strength. docs/CONSTANTS.md row of the same name.
pub const EXACT_WORD_BOOST: f32 = contracts::constants::EXACT_WORD_BOOST as f32;
/// match-inside (SPEC A149): a typed word of at least this many letters matches every index word that HOLDS those letters (the
/// word itself, a word that starts with it, a word that holds it inside: "consultant" finds "brightconsultants" of
/// brightconsultants.example); a shorter word matches only itself. Replaces PREFIX_MIN_CHARS for the owner's search. Row to add to
/// docs/CONSTANTS.md (docs/lanes/match-inside.md); depends on how many index words hold a short run of letters.
pub const SUBSTRING_MIN_CHARS: usize = contracts::constants::SUBSTRING_MIN_CHARS as usize;
/// match-inside: index words read per typed word, across fields and segments, while looking for the words that hold its letters
/// inside (the word list cannot be walked from a start for that, so it is read whole up to this bound). The word itself and the
/// words that start with it are found by a lookup and a ranged walk before this scan, so they are never cut by it. Row to add;
/// depends on the 50 ms answer budget and the size of the word lists (docs/lanes/match-inside.md).
pub const SUBSTRING_SCAN_MAX: usize = contracts::constants::SUBSTRING_SCAN_MAX as usize;
/// match-inside: the most index words one typed word stands for (the word itself first, then the words that start with it, then
/// the words that hold it, each group shortest first). Replaces PREFIX_EXPANSIONS_MAX for the owner's search. Row to add; depends
/// on the 50 ms answer budget (one dictionary lookup and one posting list per word, field and segment).
pub const SUBSTRING_EXPANSIONS_MAX: usize = contracts::constants::SUBSTRING_EXPANSIONS_MAX as usize;
/// match-inside: characters of the passage a text match shows, cut at word boundaries around the first occurrence. Row to add;
/// depends on one line of the search row (SPEC A149 "one line of the text around them").
pub const SEARCH_PASSAGE_CHARS: usize = contracts::constants::SEARCH_PASSAGE_CHARS as usize;
/// near-words (unit T1): a typed word of at least this many letters that has no form stands for the index words one letter away.
pub const NEAR_MIN_CHARS: usize = contracts::constants::NEAR_MIN_CHARS as usize;
/// near-words: the most index words one typed word stands for by the near rule, the words held by the most mails first.
pub const NEAR_EXPANSIONS_MAX: usize = contracts::constants::NEAR_EXPANSIONS_MAX as usize;
/// search-rank (unit T2.1): with two typed words or more, words in the typed order within this many words of the first are NEAR.
pub const SEARCH_NEAR_WINDOW: u32 = contracts::constants::SEARCH_NEAR_WINDOW as u32;
/// search-rank (unit T2.3): the ranked hits a search publishes first, with their evidence, before the whole list.
pub const SEARCH_FIRST_PAGE: usize = contracts::constants::SEARCH_FIRST_PAGE as usize;
/// unit SA1 (ruling 5 b): the stored forms kept across the typed words of the process, per index generation (src/forms_cache.rs): the
/// least recently used word's forms dropped first; about 120 bytes a form, so about 6 MB at the bound, whatever the size of the word lists.
pub const SEARCH_FORMS_CACHE_MAX: usize = contracts::constants::SEARCH_FORMS_CACHE_MAX as usize;
/// unit SR7b (C3, docs/CONSTANTS.md): BM25F's saturation and length normalisation.
pub const SEARCH_BM25_K1: f64 = contracts::constants::SEARCH_BM25_K1;
pub const SEARCH_BM25_B: f64 = contracts::constants::SEARCH_BM25_B;
/// unit SR7b: the four scored fields' weights, in the order of rank_score.rs (sender, subject, body, attachments).
pub const SEARCH_WEIGHTS: [f64; 4] = [contracts::constants::SEARCH_WEIGHT_SENDER, contracts::constants::SEARCH_WEIGHT_SUBJECT,
    contracts::constants::SEARCH_WEIGHT_BODY, contracts::constants::SEARCH_WEIGHT_ATTACHMENTS];
/// unit SR7b: the share a START form (and a near word) and an INSIDE form count of the word itself.
pub const SEARCH_START_WEIGHT: f64 = contracts::constants::SEARCH_START_WEIGHT;
pub const SEARCH_INSIDE_WEIGHT: f64 = contracts::constants::SEARCH_INSIDE_WEIGHT;
/// unit SR7b: the freshness term, weight x days / (days + age in days).
pub const SEARCH_FRESH_WEIGHT: f64 = contracts::constants::SEARCH_FRESH_WEIGHT;
pub const SEARCH_FRESH_DAYS: f64 = contracts::constants::SEARCH_FRESH_DAYS;
/// unit SR7b: the mails whose positions are read for the proximity term.
pub const SEARCH_POSITIONS_TOP: usize = contracts::constants::SEARCH_POSITIONS_TOP as usize;
/// unit SR7b: the score's layout: one typed word's form step (ruling 1), and the person rule's base.
pub const SEARCH_SCORE_FORM_STEP: f64 = contracts::constants::SEARCH_SCORE_FORM_STEP;
pub const SEARCH_SCORE_PERSON_BASE: f64 = contracts::constants::SEARCH_SCORE_PERSON_BASE;
/// unit SR7e: the typed order's term: side by side in the typed order, and within SEARCH_NEAR_WINDOW words in the typed order.
pub const SEARCH_ORDER_TOGETHER_BONUS: f64 = contracts::constants::SEARCH_ORDER_TOGETHER_BONUS;
pub const SEARCH_ORDER_NEAR_BONUS: f64 = contracts::constants::SEARCH_ORDER_NEAR_BONUS;

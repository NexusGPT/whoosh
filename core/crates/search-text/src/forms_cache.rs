//! unit SA1 ruling 5 (b): the stored forms of a typed word (the walk of the word lists `forms_of` makes: the word itself, the words that
//! start with it, the words that hold it inside, or its near words) kept per word and index generation, so a word typed again (the next
//! letter of the query, the same search sent again) walks no word list. The generation is the list of the searcher's segments in their
//! order: a segment's word lists never change (a deletion only marks documents, which `docs_of` reads live), a commit or a merge gives
//! a new list, so a kept entry is never read for another generation. Segment ids are unique across indexes, so one map serves every
//! index of the process.
//! The bound (docs/CONSTANTS.md SEARCH_FORMS_CACHE_MAX): at most that many forms kept across all entries, the least recently used entry
//! dropped first (an entry counts its forms and one for itself); an entry larger than the bound is not kept. A form is a segment, a field, a word and its word-list entry (88
//! bytes, the word's letters on top), about 120 bytes with a word of 12 letters, so the map holds at most about SEARCH_FORMS_CACHE_MAX x
//! 120 bytes (50,000 forms: about 6 MB) whatever the size of the word lists (400,000 words or more only lengthen the walk the map saves,
//! never the map).
//! unit SR6b (ruling 3 b): a second map, keyed per SEGMENT, keeps the second stage's raw forms of one segment (forms_walk.rs
//! forms_slow_kept): a segment's word lists never change, so its entry serves every generation that holds the segment; a commit adds a
//! segment (only it is walked), a merge gives a new one (walked once). Same bound, same order of dropping.
use std::collections::HashMap;
use std::hash::Hash;
use std::sync::{Mutex, OnceLock};

/// What one entry is found by: the segments of the searcher in order, the typed word, the near rule on or off.
pub(crate) type Key = (Vec<tantivy::index::SegmentId>, String, bool);
/// SR6b: what one per-segment entry is found by: the segment, the typed word, the near rule on or off.
pub(crate) type SegKey = (tantivy::index::SegmentId, String, bool);

struct Entry<T> {
    forms: Vec<T>,
    used: u64,
}

pub(crate) struct FormsCache<T, K = Key> {
    entries: HashMap<K, Entry<T>>,
    held: usize,
    clock: u64,
    bound: usize,
}

impl<T: Clone, K: Eq + Hash + Clone> FormsCache<T, K> {
    pub(crate) fn new(bound: usize) -> FormsCache<T, K> {
        FormsCache { entries: HashMap::new(), held: 0, clock: 0, bound }
    }

    /// The kept forms of `key`, marked used now; None when not kept.
    pub(crate) fn get(&mut self, key: &K) -> Option<Vec<T>> {
        self.clock += 1;
        let now = self.clock;
        self.entries.get_mut(key).map(|e| {
            e.used = now;
            e.forms.clone()
        })
    }

    /// Keeps `forms` for `key`, dropping the least recently used entries while more than the bound is held.
    pub(crate) fn put(&mut self, key: K, forms: Vec<T>) {
        if cost(&forms) > self.bound {
            return;
        }
        self.clock += 1;
        if let Some(old) = self.entries.remove(&key) {
            self.held -= cost(&old.forms);
        }
        self.held += cost(&forms);
        self.entries.insert(key, Entry { forms, used: self.clock });
        while self.held > self.bound {
            let Some(oldest) = self.entries.iter().min_by_key(|(_, e)| e.used).map(|(k, _)| k.clone()) else { break };
            if let Some(e) = self.entries.remove(&oldest) {
                self.held -= cost(&e.forms);
            }
        }
    }
}

/// What an entry counts against the bound: its forms, and one for the entry itself (a word with no form is kept too, and counted).
fn cost<T>(forms: &[T]) -> usize {
    forms.len() + 1
}

/// The key of `word` on `searcher`'s generation.
pub(crate) fn key_of(searcher: &tantivy::Searcher, word: &str, near: bool) -> Key {
    (searcher.segment_readers().iter().map(|s| s.segment_id()).collect(), word.to_string(), near)
}

/// SR6b: the key of `word` in the segment `segment`.
#[cfg_attr(not(test), allow(dead_code))]
pub(crate) fn seg_key_of(segment: tantivy::index::SegmentId, word: &str, near: bool) -> SegKey {
    (segment, word.to_string(), near)
}

/// The one map of the process for a forms type `T` and a key type `K` (forms_walk.rs: one per generation, one per segment).
pub(crate) fn shared<T: Clone + Send + 'static, K: Eq + Hash + Clone + Send + 'static>(slot: &'static OnceLock<Mutex<FormsCache<T, K>>>) -> &'static Mutex<FormsCache<T, K>> {
    slot.get_or_init(|| Mutex::new(FormsCache::new(crate::limits::SEARCH_FORMS_CACHE_MAX)))
}

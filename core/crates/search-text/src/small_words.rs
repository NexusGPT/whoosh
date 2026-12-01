//! The small words (unit SA1, ruling 3; docs/CONSTANTS.md row SEARCH_SMALL_WORDS). A typed word is SMALL when it has fewer than
//! SUBSTRING_MIN_CHARS letters or is in one of the lists below, and the rule holds only while the query also holds a content word
//! (a word that is not small): then a small word decides no match, is never matched inside a longer word and is never marked. A
//! query of small words alone is run as before SA1 (every word must be held).
//! One list per language of the catalogue (the 14 of checks/i18n-check.py LANGS), at most 40 function words each, written as the
//! index's analyzer gives them (lower case, accents folded by tantivy's AsciiFoldingFilter: "fur" for "für", "pa" for "på").
//! The English list is SearchEngine.stopWords of the Swift app, word for word (checks/framelook-check.py holds the two equal).

/// English: SearchEngine.stopWords (Sources/Features/SearchMac/SearchEngine.swift), the same words.
pub const EN: &[&str] = &["what", "which", "who", "when", "where", "how", "did", "does", "do", "is", "are", "was", "were", "me", "my", "i", "you", "we",
                          "this", "that", "the", "a", "an", "of", "to", "in", "on", "for", "and", "or", "with", "about", "any", "all", "last", "from"];
pub const FR: &[&str] = &["le", "la", "les", "un", "une", "des", "du", "de", "et", "ou", "en", "dans", "sur", "pour", "par", "avec", "sans", "au", "aux",
                          "ce", "cet", "cette", "ces", "qui", "que", "quoi", "quand", "comment", "mon", "ma", "mes", "je", "il", "elle", "nous", "vous", "est", "sont", "a"];
pub const NL: &[&str] = &["de", "het", "een", "en", "of", "in", "op", "voor", "met", "van", "aan", "bij", "uit", "naar", "over", "wat", "wie", "waar",
                          "wanneer", "hoe", "ik", "jij", "je", "we", "wij", "mijn", "is", "zijn", "was", "dit", "dat", "die", "deze", "er", "om", "te", "tot", "als"];
pub const DE: &[&str] = &["der", "die", "das", "den", "dem", "des", "ein", "eine", "einen", "und", "oder", "in", "im", "auf", "fur", "mit", "von", "vom",
                          "zu", "zum", "zur", "an", "am", "aus", "bei", "uber", "was", "wer", "wo", "wann", "wie", "ich", "du", "wir", "mein", "ist", "sind", "war", "dass"];
pub const ES: &[&str] = &["el", "la", "los", "las", "un", "una", "unos", "unas", "y", "o", "de", "del", "en", "con", "sin", "por", "para", "al", "que",
                          "quien", "cuando", "donde", "como", "mi", "mis", "yo", "tu", "es", "son", "fue", "este", "esta", "ese", "esa", "lo", "se", "su", "sobre"];
pub const IT: &[&str] = &["il", "lo", "la", "i", "gli", "le", "un", "uno", "una", "e", "o", "di", "del", "della", "in", "nel", "nella", "con", "per",
                          "su", "da", "al", "che", "chi", "quando", "dove", "come", "mio", "mia", "io", "tu", "noi", "sono", "era", "questo", "questa", "quello"];
pub const PT: &[&str] = &["o", "a", "os", "as", "um", "uma", "e", "ou", "de", "do", "da", "dos", "das", "em", "no", "na", "com", "sem", "por", "para",
                          "ao", "que", "quem", "quando", "onde", "como", "meu", "minha", "eu", "voce", "nos", "sao", "foi", "este", "esta", "isso", "sobre"];
pub const PL: &[&str] = &["i", "w", "z", "na", "do", "od", "o", "u", "za", "po", "dla", "ze", "we", "oraz", "lub", "czy", "co", "kto", "kiedy", "gdzie",
                          "jak", "moj", "moja", "ja", "ty", "my", "jest", "sa", "byl", "to", "ten", "ta", "sie", "nie", "ale", "jego"];
pub const SV: &[&str] = &["en", "ett", "och", "eller", "i", "pa", "av", "for", "med", "till", "fran", "om", "vid", "den", "det", "de", "vad", "vem",
                          "nar", "var", "hur", "jag", "du", "vi", "min", "mitt", "ar", "detta", "som", "att", "har", "inte", "sin"];
pub const DA: &[&str] = &["en", "et", "og", "eller", "i", "pa", "af", "for", "med", "til", "fra", "om", "ved", "den", "det", "de", "hvad", "hvem",
                          "hvornar", "hvor", "hvordan", "jeg", "du", "vi", "min", "mit", "er", "var", "dette", "som", "at", "har", "ikke"];
pub const NB: &[&str] = &["en", "et", "ei", "og", "eller", "i", "pa", "av", "for", "med", "til", "fra", "om", "ved", "den", "det", "de", "hva", "hvem",
                          "nar", "hvor", "hvordan", "jeg", "du", "vi", "min", "mitt", "er", "var", "dette", "som", "at", "har", "ikke"];
pub const FI: &[&str] = &["ja", "tai", "on", "oli", "ei", "etta", "kun", "kuka", "mika", "missa", "milloin", "miten", "mina", "sina", "me", "minun",
                          "tama", "tuo", "se", "ne", "kanssa", "ilman", "ennen", "jalkeen", "mutta", "myos", "jos", "niin", "sita", "sen"];
/// Japanese and Chinese: the analyzer keeps a run of these letters as one word, so a particle typed alone is a word of its own.
pub const JA: &[&str] = &["の", "は", "が", "を", "に", "で", "と", "も", "へ", "や", "から", "まで", "より", "か", "な", "ね", "よ", "です", "ます",
                          "この", "その", "あの", "これ", "それ", "あれ", "私"];
pub const ZH: &[&str] = &["的", "了", "和", "与", "或", "在", "是", "有", "我", "你", "他", "她", "们", "这", "那", "就", "也", "都", "而", "及", "从",
                          "到", "对", "为", "吗", "呢"];

/// The 14 lists by the catalogue's language code, in the order of checks/i18n-check.py LANGS.
pub const LISTS: &[(&str, &[&str])] = &[("en", EN), ("fr", FR), ("nl", NL), ("de", DE), ("es", ES), ("it", IT), ("pt", PT), ("pl", PL), ("sv", SV),
                                        ("da", DA), ("nb", NB), ("fi", FI), ("ja", JA), ("zh-Hans", ZH)];

/// `word` (already through the analyzer) is in one of the lists.
pub fn is_listed(word: &str) -> bool {
    LISTS.iter().any(|(_, list)| list.contains(&word))
}

/// `word` (already through the analyzer) is small: under SUBSTRING_MIN_CHARS letters, or listed.
pub fn is_small(word: &str) -> bool {
    word.chars().count() < crate::limits::SUBSTRING_MIN_CHARS || is_listed(word)
}

/// For the typed words in the typed order: which ones decide the match. Every word not small, or every word when all are small
/// (a query of small words alone is run as before).
pub fn deciding(words: &[String]) -> Vec<bool> {
    let content: Vec<bool> = words.iter().map(|w| !is_small(w)).collect();
    if content.iter().any(|c| *c) { content } else { vec![true; words.len()] }
}

/// unit SR7g (the lead's ruling 8): a typed small word scores (rank_score.rs) only when it is small by its LENGTH alone and stands in
/// none of the 14 lists ("06", "q3", "v2" score; "from", "de", "la" never: they stand in most mails, their score is noise). It decides
/// no match either way (`deciding`).
pub fn small_word_scores(word: &str) -> bool {
    is_small(word) && !is_listed(word)
}

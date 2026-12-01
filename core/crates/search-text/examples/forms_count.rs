//! search-rank (unit T2.2): the lead's measure of one query on an index folder. NUMBERS ONLY: never a stored word, never an id, never
//! the typed words (each is named by its place and its letter count). The index is opened read only.
//! Usage: `cargo run -p search-text --release --example forms_count -- <index folder> "<query>" 2>&1`
use search_text::forms_count::{forms_count, FIELDS, TIERS};

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() != 3 {
        eprintln!("usage: forms_count <index folder> \"<query>\"");
        std::process::exit(2);
    }
    let c = match forms_count(std::path::Path::new(&args[1]), &args[2]) {
        Ok(c) => c,
        Err(e) => {
            eprintln!("forms_count: {e}");
            std::process::exit(1);
        }
    };
    println!("typed words {} quoted phrases {}", c.words.len(), c.phrases);
    for (i, w) in c.words.iter().enumerate() {
        let n = i + 1;
        println!("word {n}: letters {}", w.letters);
        println!("word {n}: forms {}", TIERS.iter().zip(w.forms.iter()).map(|(t, k)| format!("{t} {k}")).collect::<Vec<_>>().join(", "));
        for (t, row) in TIERS.iter().zip(w.mails.iter()) {
            println!("word {n}: mails {t} {}", FIELDS.iter().zip(row.iter()).map(|(f, k)| format!("{f} {k}")).collect::<Vec<_>>().join(", "));
        }
        println!("word {n}: mails only through the recipients {}", w.only_recipients);
    }
    println!("matches {}", c.matches);
    let rank = |r: Option<(usize, usize)>| r.map_or("none".to_string(), |(a, b)| format!("rank today {a}, under T2.1 {b}"));
    println!("first mail with the words together (a): {}", rank(c.together_first));
    println!("first mail with the words near (b): {}", rank(c.near_first));
}

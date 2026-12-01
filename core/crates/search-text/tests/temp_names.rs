//! SR7h (the lead's order): tests/common's TempDir gives every folder of one test program its own name, whatever the threads and the
//! clock. The lead's run of a117df452: two tests of together.rs drew one name (the process id and the clock's nanoseconds, which step
//! by the microsecond on macOS) and met each other's database and index. The lead runs `cargo test -p search-text --test temp_names 2>&1`.
//! By reading, on 430b2894d's helper: RED as soon as two of the 200 calls fall in one microsecond (8 threads released together by a
//! barrier make that likely, not certain); GREEN with the counter.
mod common;
use common::TempDir;

#[test]
fn two_hundred_folders_made_on_eight_threads_at_once_have_two_hundred_names() {
    let gate = std::sync::Arc::new(std::sync::Barrier::new(8));
    let threads: Vec<_> = (0..8)
        .map(|_| {
            let gate = gate.clone();
            std::thread::spawn(move || {
                gate.wait();
                (0..25).map(|_| TempDir::new("names")).collect::<Vec<TempDir>>()
            })
        })
        .collect();
    // every folder kept until the count (a dropped one would remove its folder, and a same-named one with it)
    let dirs: Vec<TempDir> = threads.into_iter().flat_map(|t| t.join().unwrap()).collect();
    let names: std::collections::HashSet<std::path::PathBuf> = dirs.iter().map(|d| d.0.clone()).collect();
    assert_eq!(dirs.len(), 200);
    assert_eq!(names.len(), 200, "{} distinct names for 200 folders", names.len());
}

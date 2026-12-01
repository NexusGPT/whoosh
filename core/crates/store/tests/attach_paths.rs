//! Unit A2 (24 Nov 2026): a kept attachment's file is found after the app is installed again. On an iPhone the app's data folder gets
//! another absolute path at each install, so a row that holds the absolute path of the time names a folder that is gone. The store hands
//! out `local_path` under the CURRENT data folder (the folder of the store's file), or None (rulings A2.1 to A2.3). Made-up files only,
//! in temporary folders.
mod common;
use common::*;
use std::path::{Path, PathBuf};

/// The data folder of a store: the folder its file sits in (the engine's `data_dir` reads it the same way).
fn data_dir(s: &store::Store) -> PathBuf { s.path().parent().unwrap().to_path_buf() }

/// Writes a made-up file at `path`, its folders included.
fn put_file(path: &Path, bytes: &[u8]) {
    std::fs::create_dir_all(path.parent().unwrap()).unwrap();
    std::fs::write(path, bytes).unwrap();
}

/// One attachment row of message m000, its `local_path` written as it is (no store function in between: the row as an older build left it).
fn row(s: &store::Store, id: &str, local_path: Option<&str>) {
    let (id, p) = (id.to_string(), local_path.map(str::to_string));
    s.write(move |c| Ok(c.tx.execute("INSERT INTO attachment (id, message_id, file_name, mime_type, size_bytes, local_path) VALUES (?1, 'm000', 'made-up.txt', 'text/plain', 4, ?2)", rusqlite::params![id, p])?)).unwrap();
}

/// The `local_path` the row holds, as stored.
fn raw(s: &store::Store, id: &str) -> Option<String> {
    let id = id.to_string();
    s.write(move |c| Ok(c.tx.query_row("SELECT local_path FROM attachment WHERE id = ?1", rusqlite::params![id], |r| r.get::<_, Option<String>>(0))?)).unwrap()
}

fn listed(s: &store::Store, id: &str) -> Option<String> { s.attachments("m000").unwrap().into_iter().find(|a| a.id == id).expect("the row is listed").local_path }
fn source(s: &store::Store, id: &str) -> Option<String> { s.attachment_source(id).unwrap().expect("the row is known").local_path }

/// A2.4 (1) and A2.3: a row written under the data folder of an earlier install, its file present under the current data folder at the same
/// tail (`attachments/<folder key>/<file>`), is handed out at the current path by both reads. A Mac row whose absolute file exists is handed
/// out as it is. Red on the base: both reads hand out the old path.
#[test]
fn a_path_of_an_earlier_install_is_handed_out_under_the_current_data_folder() {
    let db = TempDb::new("a2-reroot");
    let old = TempDb::new("a2-reroot-old");
    let s = small_store(&db, 1);
    let tail = Path::new("attachments").join("0123456789abcdef").join("000-made-up.txt");
    let old_path = old.0.parent().unwrap().join("gone-install").join(&tail);
    let now_path = data_dir(&s).join(&tail);
    put_file(&now_path, b"made");
    let mac_path = old.0.parent().unwrap().join("on-this-mac").join("001-made-up.txt");
    put_file(&mac_path, b"here");
    row(&s, "a-reroot", Some(old_path.to_str().unwrap()));
    row(&s, "a-mac", Some(mac_path.to_str().unwrap()));
    let want = Some(now_path.to_string_lossy().into_owned());
    assert_eq!((listed(&s, "a-reroot"), source(&s, "a-reroot")), (want.clone(), want), "both reads name the file under the current data folder");
    let mac = Some(mac_path.to_string_lossy().into_owned());
    assert_eq!((listed(&s, "a-mac"), source(&s, "a-mac")), (mac.clone(), mac), "an absolute path whose file exists is handed out as it is");
}

/// A2.4 (2). Ruling A2.5 replaced A2.1 (a): rows stay as they are written (absolute); every READ hands out the path under the current
/// data folder. A newly recorded file is listed at its current absolute path, and again at the new one after the data folder moved (the
/// store closed, its folder renamed, the store opened at the new place: what an iPhone install does to the app's folder). Red on the
/// base after the move: the old path is handed out.
#[test]
fn a_newly_recorded_file_is_listed_at_its_current_path_and_again_after_the_folder_moved() {
    let db = TempDb::new("a2-moved");
    let other = TempDb::new("a2-moved-new");
    let s = small_store(&db, 1);
    let tail = Path::new("attachments").join("fedcba9876543210").join("000-made-up.txt");
    let now_path = data_dir(&s).join(&tail);
    put_file(&now_path, b"made");
    row(&s, "a-new", None);
    assert!(s.set_attachment_local_path("a-new", Some(now_path.to_str().unwrap())).unwrap());
    assert_eq!(raw(&s, "a-new"), Some(now_path.to_string_lossy().into_owned()), "the row stays as written (ruling A2.5)");
    let want = Some(now_path.to_string_lossy().into_owned());
    assert_eq!((listed(&s, "a-new"), source(&s, "a-new")), (want.clone(), want), "listed at its current absolute path");
    // the data folder moves: the store is closed, its folder renamed, the store opened at the new place
    let file_name = s.path().file_name().unwrap().to_os_string();
    let old_dir = data_dir(&s);
    drop(s);
    let new_dir = other.0.parent().unwrap().join("moved-install");
    std::fs::rename(&old_dir, &new_dir).unwrap();
    let s = store::Store::open(&new_dir.join(&file_name)).unwrap();
    let moved = Some(new_dir.join(&tail).to_string_lossy().into_owned());
    assert_eq!((listed(&s, "a-new"), source(&s, "a-new")), (moved.clone(), moved), "after the move: the file under the new data folder");
    assert_eq!(s.stored_attachment("m000", "a-new").unwrap().expect("the row is known").0.local_path, Some(new_dir.join(&tail).to_string_lossy().into_owned()),
               "the forward's read (stored_attachment) hands out the same path");
}

/// A2.4 (3): no file anywhere (not at the old path, not under the current data folder) reads as None, "not on this device"; a relative row
/// whose file is gone too. Red on the base: the old absolute path is handed out.
#[test]
fn a_file_found_nowhere_reads_as_none() {
    let db = TempDb::new("a2-none");
    let old = TempDb::new("a2-none-old");
    let s = small_store(&db, 1);
    let old_path = old.0.parent().unwrap().join("gone-install").join("attachments").join("0011223344556677").join("000-made-up.txt");
    row(&s, "a-gone", Some(old_path.to_str().unwrap()));
    row(&s, "a-rel-gone", Some("attachments/0011223344556677/001-made-up.txt"));
    assert_eq!((listed(&s, "a-gone"), source(&s, "a-gone")), (None, None), "an old path with no file anywhere is not on this device");
    assert_eq!((listed(&s, "a-rel-gone"), source(&s, "a-rel-gone")), (None, None), "a relative path with no file is not on this device");
}

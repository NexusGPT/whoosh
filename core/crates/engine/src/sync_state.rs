//! `sync/<account>/folder/<role>` (root round 16h): what the engine holds of one folder of an account, for the shared-server drive's
//! evidence line. Role: inbox, sent, drafts, trash, junk, archive. Answer: `{"folder", "stored", "highest_mod_seq", "idle"}` where `folder`
//! is the server's name for the role (null when the account maps none), `stored` the messages of that folder in the store, `highest_mod_seq`
//! the stored CONDSTORE position (null: none) and `idle` whether the account's one IDLE connection listens on it (sync.rs `listen`: INBOX only).
use crate::reads::json_text;
use crate::sync::SyncDeps;
use sync_imap::FolderRole;

pub fn state(deps: &SyncDeps, path: &str) -> Option<String> {
    let ["sync", account, "folder", role] = path.split('/').collect::<Vec<_>>()[..] else { return None };
    let role = match role {
        "inbox" => FolderRole::Inbox,
        "sent" => FolderRole::Sent,
        "drafts" => FolderRole::Drafts,
        "trash" => FolderRole::Trash,
        "junk" => FolderRole::Junk,
        "archive" => FolderRole::Archive,
        _ => return None,
    };
    let folder = if role == FolderRole::Inbox { Some(store::INBOX_FOLDER.to_string()) } else { crate::writeback::role_folder(deps, account, role) };
    let Some(folder) = folder else { return Some(r#"{"folder":null,"stored":0,"highest_mod_seq":null,"idle":false}"#.to_string()) };
    let stored = deps.store.uids_in_folder(account, &folder).ok()?.len();
    let mod_seq = deps.store.imap_cursor(account, &folder).ok()?.map(|(_, ms)| ms.to_string()).unwrap_or_else(|| "null".to_string());
    let idle = folder.eq_ignore_ascii_case(store::INBOX_FOLDER);
    Some(format!(r#"{{"folder":{},"stored":{stored},"highest_mod_seq":{mod_seq},"idle":{idle}}}"#, json_text(&folder)))
}

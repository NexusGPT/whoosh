import Foundation

/// Root round 14: a file added to a draft keeps and serves its name in the composed form (NFC), as the real engine does
/// (core/crates/engine/src/draft_files.rs `add`: `let file_name = parse::nfc(&file_name);`, test engine_attach_nfc.rs). A file picked or shared on
/// macOS and iOS comes with a decomposed name (a letter, then U+0301); before this step the test engine kept that form, so the phone's tile showed
/// the same letters in another Unicode form and the share part's IP-share-1 and IP-share-2 read red. The check is checks/iphone/lib/attachnfc.py.
extension FixtureCore {
    /// The name as the engine keeps it: composed (NFC). The bytes of the file are never touched.
    static func composedFileName(_ name: String) -> String { name.precomposedStringWithCanonicalMapping }

    /// After `addDraftAttachmentLocked` (FixtureDraftFiles.swift): the row it added, or the one already there, holds the composed name.
    func composeAttachmentNameLocked(_ draftId: String, _ outcome: CommandOutcome) -> CommandOutcome {
        guard let id = outcome.createdId, var rows = draftFileRows[draftId], let i = rows.firstIndex(where: { $0.id == id }) else { return outcome }
        // Read into a local, change the local, write it back once: no read of `draftFileRows` inside the expression that writes it (Swift exclusivity).
        rows[i].fileName = Self.composedFileName(rows[i].fileName)
        draftFileRows[draftId] = rows
        return outcome
    }
}

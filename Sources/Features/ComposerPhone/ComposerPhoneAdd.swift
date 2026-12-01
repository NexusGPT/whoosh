import Foundation
import Observation
#if os(iOS)
import AVFoundation
import UIKit
import VisionKit
#endif

/// Screen 42, the Add sheet: four doors (a photo, the photo library, a scan of a paper, Files) and what each one asks before it opens.
/// Docs/PRD.md:38: a permission is asked only at the tap that needs it, and explained in the app before the system's question. So the sheet
/// opens on its four tiles and asks nothing; a tile for a door that needs a permission shows its card first (the words, "Allow", "Not now");
/// only "Allow" asks. Files asks nothing. The photo library is the system's out-of-process picker: it hands over only the photos that are
/// picked and asks no question, so its card says so. A rig copy (`DictationRig.active`) asks no system question and opens no camera: the
/// card's answer is recorded in `granted`, which the socket reads.
@MainActor @Observable
public final class ComposerPhoneAdd {
    public static let shared = ComposerPhoneAdd()

    public enum Door: String, CaseIterable, Hashable { case camera, library, scan, files }
    /// What comes up over the composer once the sheet has gone: the camera and the scanner full screen, the library as a sheet.
    public enum Capture: String, Identifiable { case camera, library, scan; public var id: String { rawValue } }

    public var open = false
    /// The door whose card shows in the sheet; nil: the four tiles.
    public private(set) var door: Door?
    /// The card the sheet DRAWS: it follows `door` only once the sheet's content is on screen (the sheet opens on its four tiles, the proven first presentation, and the
    /// card replaces them a frame later, as a tile's tap does). A sheet presented with the card already chosen (the foot row's camera key) was lost in rounds 14b to 20.
    public var cardDoor: Door?
    public var capture: Capture?
    /// True once the system's camera question has been asked, by "Allow" on a camera or scan card; never by the sheet's opening.
    public private(set) var cameraAsked = false
    /// True once the library's picker has been opened, by the library tile; never by the sheet's opening.
    public private(set) var libraryOpened = false
    /// A rig copy's answer: the door whose card was allowed.
    public private(set) var granted = ""
    private var next: Door?

    private init() {}

    func reset() { open = false; door = nil; cardDoor = nil; capture = nil; cameraAsked = false; libraryOpened = false; granted = ""; next = nil }

    /// The file mark (the four tiles) and the foot row's camera key (straight on the camera's card).
    @discardableResult
    func show(_ d: Door? = nil) -> Bool {
        let cm = ComposerModel.shared
        guard cm.isOpen, !cm.isCounting else { return false }
        granted = ""; door = d; open = true
        return true
    }

    /// The file mark again closes the sheet.
    @discardableResult
    func toggle() -> Bool { open ? close() : show() }

    @discardableResult
    func close() -> Bool { guard open else { return false }; door = nil; cardDoor = nil; next = nil; open = false; return true }

    /// A tile: Files and the photo library leave the sheet for the system's own picker at once (no card, they ask nothing); camera and scan show their card.
    @discardableResult
    func choose(_ d: Door) -> Bool {
        guard open, door == nil else { return false }
        guard d == .files || d == .library else { door = d; return true }
        if d == .library { libraryOpened = true }
        hand(d)
        return true
    }

    /// "Not now": the sheet closes and nothing was asked.
    @discardableResult
    func later() -> Bool { guard open, door != nil else { return false }; return close() }

    /// "Allow the camera": the one place a question is asked.
    @discardableResult
    func allow() -> Bool {
        guard open, let d = door else { return false }
        switch d {
        case .camera, .scan: cameraAsked = true; askCamera(d)
        case .library, .files: return false
        }
        return true
    }

    /// Files and the library leave the sheet for a system picker, which comes up once the sheet has gone (`dismissed`). A rig copy opens none (nothing
    /// in the hidden test phone could close it): it records the door in `granted` and closes the sheet.
    private func hand(_ d: Door) {
        if DictationRig.active { granted = d.rawValue; _ = close(); return }
        next = d; open = false; dismissed()      // the card is in the view: it has no end to wait for, the picker is asked once from this state at rest
    }

    private func askCamera(_ d: Door) {
        if DictationRig.active { granted = d.rawValue; _ = close(); return }
        #if os(iOS)
        Task { @MainActor in       // the system's question is awaited on the main actor: the door never leaves it
            let ok = await AVCaptureDevice.requestAccess(for: .video)
            self.cameraAnswered(ok, d)
        }
        #else
        cameraAnswered(false, d)
        #endif
    }

    private func cameraAnswered(_ ok: Bool, _ d: Door) {
        let cm = ComposerModel.shared
        #if os(iOS)
        let there = d == .scan ? VNDocumentCameraViewController.isSupported : UIImagePickerController.isSourceTypeAvailable(.camera)
        #else
        let there = false
        #endif
        if !ok { cm.line = Words.text("The camera is off for Whoosh. Turn it on in Settings.") }
        else if !there { cm.line = Words.text("This device has no camera.") }
        else { next = d }
        door = ok && there ? d : nil
        cardDoor = nil
        open = false; dismissed()
    }

    /// The card is closed: what it was waiting to open (a system picker) comes up now, asked once.
    func dismissed() {
        guard let d = next else { return }
        next = nil
        switch d {
        case .files: ComposerPhoneState.shared.attaching = true
        case .camera: capture = .camera
        case .library: capture = .library
        case .scan: capture = .scan
        }
    }

    /// A picker handed files back: each becomes a tile on the draft.
    func picked(_ urls: [URL]) {
        capture = nil
        for u in urls { _ = ComposerModel.shared.attach(u) }
    }
}

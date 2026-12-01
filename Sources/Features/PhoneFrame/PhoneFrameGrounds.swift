import SwiftUI

/// The ground each screen draws edge to edge (red 4, fault 1). The frame masks the app to its own box at the system's column (red 3.5), which
/// also cuts the screen's own ground there; the frame then fills the column with THIS ground, so the column reads as the screen's own paper
/// (white beside the inbox, grey beside Mailboxes), as the system shows it when nothing is masked (red 2, duo-frame1). The colours are the
/// screens' own PhoneGround tokens, never a new one.
enum PhoneScreenGround: String, Sendable {
    case list, grouped

    var color: Color { self == .grouped ? PhoneGround.grouped : PhoneGround.list }
}

/// The ground of the page a view stands on, set by the root for each pushed page (PhoneStackDestination); a list's by default (the root's
/// list, a pane beside the stack).
private struct PhonePageGroundKey: EnvironmentKey {
    static let defaultValue: PhoneScreenGround = .list
}

private struct PhonePageSurfaceKey: EnvironmentKey {
    static let defaultValue: String? = nil
}

extension EnvironmentValues {
    /// The surface of the page a view is drawn on (the root's destinations, the reply's cover): a head names it (PhoneFrameState.topHead).
    var phonePageSurface: String? {
        get { self[PhonePageSurfaceKey.self] }
        set { self[PhonePageSurfaceKey.self] = newValue }
    }
    var phonePageGround: PhoneScreenGround {
        get { self[PhonePageGroundKey.self] }
        set { self[PhonePageGroundKey.self] = newValue }
    }
}

/// Where each screen's ground is declared, once, by surface (`AppModel.surface`), as the keys are (PhoneFrameKeys). A screen with no
/// declaration draws the list ground. `page` answers for a page pushed on the screen's own path (nil: the screen's root ground).
@MainActor
enum PhoneFrameGrounds {
    private static var grounds: [String: (root: PhoneScreenGround, page: @MainActor () -> PhoneScreenGround?)] = [:]

    /// A second declaration for one surface is kept out and named in PhoneRegistry.conflicts.
    static func add(surface: String, ground: PhoneScreenGround, page: @escaping @MainActor () -> PhoneScreenGround? = { nil }) {
        guard grounds[surface] == nil else { PhoneRegistry.conflicts.append("ground " + surface); return }
        grounds[surface] = (ground, page)
    }

    static func ground(for surface: String) -> PhoneScreenGround {
        PhoneRegistry.registerAll()
        guard let g = grounds[surface] else { return .list }
        return g.page() ?? g.root
    }
}

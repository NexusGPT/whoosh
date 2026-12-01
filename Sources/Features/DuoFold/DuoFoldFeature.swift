import SwiftUI

/// The fold part's registrations on the control socket (ids `duo-fold.<region>[.<element>]`). Listed in FeatureRegistry.all by the lead (outside-owns patch).
/// Rows: `duo-fold.band` (the injected band, the pose, the arrangement now drawn) and `duo-fold.hinge` (the system's hinge). Frames come from `measure <id>`.
/// No desk and no deck (ruling D1.1, the lead, 24 Nov): the half fold has no screen of its own, so no `duo-fold.state` row and no mode door.
public enum DuoFoldFeature: FeatureModule {
    public static let id = "duo-fold"
    public static let surfaces: [String] = ["duo-fold"]

    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] {
        [
            "duo-fold.band": { _ in
                let l = DuoFoldInputs.launch
                let space = PhoneFrameState.shared.context.space
                let b = DuoFoldInputs.band(for: space)   // the input's band, else the hinge's middle band (DuoFoldInputs.band)
                return [["ax": "duo-fold.band", "from": Double(b?.from ?? 0), "to": Double(b?.to ?? 0), "set": l.band != nil, "pose": l.pose ?? "",
                         // the fold's axis: the band's, else the screen's shape while half folded (DuoFoldInputs.foldAxis); "" flat
                         "axis": Self.axisWord(b?.along ?? (DuoFoldInputs.halfFolded ? DuoFoldInputs.foldAxis(space) : nil)),
                         "band_source": DuoFoldInputs.bandSource(for: space),
                         // the fold's place as read (DuoFoldInputs.foldCenter): its path, the screen box, the centre in the view's points
                         "fold_path": DuoFoldInputs.foldRead.path,
                         "fold_screen": [Double(DuoFoldInputs.foldRead.box.minX), Double(DuoFoldInputs.foldRead.box.minY),
                                         Double(DuoFoldInputs.foldRead.box.width), Double(DuoFoldInputs.foldRead.box.height)],
                         // D1.1: what the root draws at this pose, the frame's own word (two-panes, upright-split, stack), never a desk
                         "arrangement": PhoneFrameState.shared.context.arrangement,
                         "half_folded": DuoFoldInputs.halfFolded]]
            },
            // the system's hinge (DuoFoldHinge): its status, its last angle in radians, and where the pose comes from ("input": the test's
            // `--pose` overrides it; "system": the hinge)
            "duo-fold.hinge": { _ in
                [["ax": "duo-fold.hinge", "status": DuoFoldHinge.shared.status.rawValue, "angle": DuoFoldHinge.shared.angle,
                  "source": DuoFoldInputs.poseSource, "half_folded": DuoFoldInputs.halfFolded]]
            },
        ]
    }

    /// "y": the fold cuts the height (a horizontal fold, upright); "x": it cuts the width (the book); "" none.
    static func axisWord(_ a: Axis?) -> String { a == .vertical ? "y" : (a == .horizontal ? "x" : "") }

    /// No door of its own: the half fold draws the opened layout, whose keys are the frame's and the screens' own (ruling D1.1).
    public static func clickTargets() -> [String: (AppModel) -> Bool] { [:] }
}

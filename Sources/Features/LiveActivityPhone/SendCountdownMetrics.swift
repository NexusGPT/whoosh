#if os(iOS)
import CoreGraphics

// SHARED FILE (see SendCountdownAttributes.swift). The sizes of screen 69, each from its board line, so the extension needs no spacing file.
// Board: docs/design/boards/iphone-screens-s1 (kit.css `.isle` `.ringw` `.upill` `.la`, g5.mjs n 69).
enum SendCountdownMetrics {
    /// `aicon(42)`: the mark's tile.
    static let tile: CGFloat = 42
    /// `.aicon` corner: 23.5 % of the tile.
    static let tileCorner: CGFloat = 0.235
    /// the envelope's inset inside the tile.
    static let tileInset: CGFloat = 0.2
    /// `.ringw`.
    static let ring: CGFloat = 30
    /// `.ringw` mask: hole radius 10.5, outer radius 15, so the line is 4.5 wide.
    static let ringLine: CGFloat = 4.5
    /// the extension's own copy of the app's icon (apps/ios/Widgets/LiveActivity/Assets.xcassets/AppMark.imageset): the mark's picture.
    static let markAsset = "AppMark"
    /// the compact and minimal island slots.
    static let compactMark: CGFloat = 22
    /// `.upill` height and side padding.
    static let pillHeight: CGFloat = 36
    static let pillSide: CGFloat = 16
    /// `.isle` / `.la` gap between the parts of a row.
    static let gap: CGFloat = 12
    /// `.isle` height and `.la` corner.
    static let islandHeight: CGFloat = 84
    static let cardCorner: CGFloat = 24
    /// `.la` padding.
    static let padTop: CGFloat = 14
    static let padSide: CGFloat = 16
    /// the two lines' spacing.
    static let lineGap: CGFloat = 2
    /// the gap between the heading word and the seconds.
    static let wordGap: CGFloat = 4
    /// `.la .dotw`.
    static let waitingDot: CGFloat = 10
}
#endif

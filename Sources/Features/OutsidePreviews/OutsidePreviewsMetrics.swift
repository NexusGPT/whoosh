import CoreGraphics

/// Sizes of drawing 70 and 73. The widget frames are the system's own sizes for a small widget, a medium widget and a lock circle; the widget views' own
/// values are in HomeWidgetViews.swift.
enum OutsidePreviewsMetrics {
    static let small = CGSize(width: 158, height: 158)
    static let medium = CGSize(width: 338, height: 158)
    static let lock: CGFloat = 76
    static let widgetCorner: CGFloat = 22
    static let widgetPad: CGFloat = 16
    static let gap: CGFloat = 8
    static let rowPad: CGFloat = 6
    static let recentRows = 3
    static let page: CGFloat = 16
    /// kit.css `.sh` (the group title above a list, 12.5, 600) and `.note` (the footer under it, 13), the rules of screen 73.
    static let groupSize: CGFloat = 12.5
    /// `.sh` letter-spacing .04em of its 12.5.
    static let groupTracking: CGFloat = groupSize * 0.04
    static let noteSize: CGFloat = 13
    static let settingsRow: CGFloat = 44
    static let settingsCorner: CGFloat = 14
}

/// The ax ids of the iPhone Live Activity part (docs/IPHONE-CONTRACT.md "Ids": `<surface>.<region>[.<element>][.<index>]`).
/// The checks read these by the same words (checks/liveactivityphone-check.py).
enum LiveActivityPhoneIds {
    static let surface = "iphone-live-activity"
    /// the AppModel.overlay word while the preview host is up
    static let overlay = "iphone-live-activity"
    /// rows: the activities the system holds for this app, one per send in its undo window
    static let activity = "iphone-live-activity.activity"
    /// rows: whether the system lets this app run activities (one row)
    static let status = "iphone-live-activity.status"
    /// clicks: open the preview host (the screen's door) and leave it
    static let open = "iphone-live-activity.preview.open"
    static let back = "iphone-live-activity.back"
    /// click: the tap on the running activity's Undo pill (a test copy cannot tap the Lock Screen); it posts what the pill's intent posts
    static let undo = "iphone-live-activity.undo"
    /// rows: the state the preview host draws (one row while it is up)
    static let preview = "iphone-live-activity.preview"
    /// the preview's cards, for `measure`
    static let previewLock = "iphone-live-activity.preview.lock"
    static let previewIsland = "iphone-live-activity.preview.island"
    static let previewWaiting = "iphone-live-activity.preview.waiting"
}

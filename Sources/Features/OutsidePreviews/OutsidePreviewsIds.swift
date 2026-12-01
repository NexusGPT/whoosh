/// The ax ids of the outside previews part: test-only pages that draw what the system shows outside the app (drawings 70 and 73), from the app's own sample.
enum OutsidePreviewsIds {
    static let widgetsSurface = "iphone-outside-widgets"
    static let settingsSurface = "iphone-outside-settings"
    static let widgetsOpen = "iphone-outside-widgets.preview.open"
    static let settingsOpen = "iphone-outside-settings.preview.open"
    /// drawing 72, Siri and Shortcuts: the page is the intents part's (IntentsPhonePreview), registered here with the other two
    static let siriSurface = "iphone-outside-siri"
    static let siriOpen = "iphone-outside-siri.preview.open"
    static let siriBack = "iphone-outside-siri.back"
    static let siriRows = "iphone-outside-siri.preview"
    static let widgetsBack = "iphone-outside-widgets.back"
    static let settingsBack = "iphone-outside-settings.back"
    /// rows: what each page draws, so a check sets it against the sample and the Settings bundle
    static let widgetsRows = "iphone-outside-widgets.preview"
    static let settingsRows = "iphone-outside-settings.preview"
}

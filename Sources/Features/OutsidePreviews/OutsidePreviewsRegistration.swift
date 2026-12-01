import SwiftUI

/// The two preview pages as screens of the one stack (docs/IPHONE-CONTRACT.md "Registering without a root edit"). `register()` runs once from PhoneRegistry.registerAll.
@MainActor
enum OutsidePreviewsRegistration {
    static func register() {
        #if os(iOS)
        PhoneRegistry.addScreen(surface: OutsidePreviewsIds.widgetsSurface, overlay: OutsidePreviewsIds.widgetsSurface, door: [OutsidePreviewsIds.widgetsOpen]) { _ in OutsidePreviewsWidgets() }
        PhoneRegistry.addScreen(surface: OutsidePreviewsIds.settingsSurface, overlay: OutsidePreviewsIds.settingsSurface, door: [OutsidePreviewsIds.settingsOpen]) { _ in OutsidePreviewsSettings() }
        PhoneRegistry.addScreen(surface: OutsidePreviewsIds.siriSurface, overlay: OutsidePreviewsIds.siriSurface, door: [OutsidePreviewsIds.siriOpen]) { _ in IntentsPhonePreview(backId: OutsidePreviewsIds.siriBack) }
        #endif
    }
}

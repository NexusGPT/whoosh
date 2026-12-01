import SwiftUI
#if canImport(UIKit)
import UIKit
#endif

/// The app's own icon picture, read from the bundle: the primary icon's file names in Info.plist (`CFBundleIcons`), the largest one, as the system draws
/// it. Nothing is drawn or typed by hand. Where the bundle holds no readable icon (a Mac build, a test bundle) the shared brand mark stands in.
struct SettingsPhoneAppIcon: View {
    let size: CGFloat

    var body: some View {
        #if canImport(UIKit)
        if let image = Self.bundleIcon {
            Image(uiImage: image).resizable().scaledToFit().frame(width: size, height: size)
                .clipShape(RoundedRectangle(cornerRadius: size * SettingsPhoneMetrics.iconCorner, style: .continuous))
                .accessibilityIdentifier("iphone-settings.notifications.app-icon-picture")
        } else {
            BrandMark(size: size, surface: "iphone-settings")
        }
        #else
        BrandMark(size: size, surface: "iphone-settings")
        #endif
    }

    /// True when the bundle's icon was read as a picture (the probe serves it).
    static var hasPicture: Bool {
        #if canImport(UIKit)
        return bundleIcon != nil
        #else
        return false
        #endif
    }

    #if canImport(UIKit)
    static var bundleIcon: UIImage? {
        guard let icons = Bundle.main.infoDictionary?["CFBundleIcons"] as? [String: Any],
              let primary = icons["CFBundlePrimaryIcon"] as? [String: Any],
              let files = primary["CFBundleIconFiles"] as? [String], let name = files.last else { return nil }
        return UIImage(named: name)
    }
    #endif
}

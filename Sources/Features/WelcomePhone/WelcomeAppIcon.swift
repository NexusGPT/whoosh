import SwiftUI
#if canImport(UIKit)
import UIKit
#endif

/// The app's own icon: the picture the drawing's mark shows (brand.json `icon`; b.mjs:103 `.s1 .aicon{background:url(${B.icon}) center/cover}`),
/// the envelope WITH its flap. Its one file is the iOS icon set's apps/ios/App/Assets.xcassets/AppIcon.appiconset/icon_1024.png. The asset
/// catalog keeps that file only as the home-screen icon (inside Assets.car, not loadable by name; the bundle's loose AppIcon60x60@2x is
/// 120 px, soft at 108 points), so apps/ios/project.yml copies the same file into the bundle as itself
/// (_captures/quickstart/outside-ios-project-app-icon.patch). Read once.
@MainActor
enum WelcomeAppIcon {
    static let file = "icon_1024"
    #if canImport(UIKit)
    static let image: Image? = Bundle.main.url(forResource: file, withExtension: "png")
        .flatMap { UIImage(contentsOfFile: $0.path) }
        .map { Image(uiImage: $0) }
    #else
    static let image: Image? = nil
    #endif
}

/// The mark every step shows: the app's icon (as drawn). Without the icon file in the bundle (a build before the copy phase) it is the
/// first-start medallion, which has no flap; the probe's name says which one is drawn.
struct WelcomeMark: View {
    var size = WelcomeMetrics.markSize
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.colorScheme) private var scheme
    var body: some View {
        if let icon = WelcomeAppIcon.image {
            icon.resizable().interpolation(.high).aspectRatio(contentMode: .fill)
                .frame(width: size, height: size)
                .clipShape(RoundedRectangle(cornerRadius: size * WelcomeMetrics.iconRadiusShare, style: .continuous))
                .shadow(color: WhooshPalette.iconShadow.color(scheme), radius: WelcomeMetrics.iconShadowBlur / 2, y: WelcomeMetrics.iconShadowY)
                .whooshAx("iphone-welcome.mark.app-icon")
        } else {
            FirstStartMedallion(t: 0, size: size, still: reduceMotion).whooshAx("iphone-welcome.mark.medallion")
        }
    }
}

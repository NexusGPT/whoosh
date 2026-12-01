import SwiftUI
import ImageIO

/// A picture's own thumbnail for its file card (drawing 71: 52 points, round corners): made ONCE, small, off the main thread (the owner's rule on speed), kept for the next draw.
/// The card shows the plain document sign until it is ready, and for a file that is not a picture.
enum ComposerPhoneThumb {
    /// NSCache is safe to use from any thread (Foundation's own contract); Swift 6 cannot see that, so the property says it (the lead, 21 Nov:
    /// the compile of 68eba6ed9 stopped here: "static property 'cache' is not concurrency-safe").
    nonisolated(unsafe) private static let cache = NSCache<NSString, CGImage>()

    /// The thumbnail of `url` at `pixels` on its long side, or nil when the file cannot be read as an image. Never runs on the main thread.
    static func make(_ url: URL, pixels: CGFloat) async -> CGImage? {
        let key = (url.path + "@" + String(Int(pixels))) as NSString
        if let hit = cache.object(forKey: key) { return hit }
        let made: CGImage? = await Task.detached(priority: .utility) {
            guard let src = CGImageSourceCreateWithURL(url as CFURL, nil) else { return nil }
            let opts: [CFString: Any] = [kCGImageSourceCreateThumbnailFromImageAlways: true, kCGImageSourceCreateThumbnailWithTransform: true,
                                         kCGImageSourceThumbnailMaxPixelSize: pixels]
            return CGImageSourceCreateThumbnailAtIndex(src, 0, opts as CFDictionary)
        }.value
        if let made { cache.setObject(made, forKey: key) }
        return made
    }
}

/// The card's lead: the picture's thumbnail when the file is a picture and it is made, else the document sign.
struct ComposerPhoneTileLead: View {
    let attachment: ComposerModel.Attachment
    @Environment(\.displayScale) private var scale
    @State private var thumb: CGImage?

    var body: some View {
        Group {
            if let thumb {
                Image(decorative: thumb, scale: scale).resizable().scaledToFill()
                    .frame(width: PhoneMetrics.composerThumb, height: PhoneMetrics.composerThumb)
                    .clipShape(RoundedRectangle(cornerRadius: PhoneMetrics.tileRadiusSmall, style: .continuous))
            } else {
                Image(systemName: "doc").font(.system(size: PhoneType.body.size)).foregroundStyle(WhooshPalette.secondaryLabel)
            }
        }
        .task(id: attachment.id) {
            guard let u = attachment.url, ComposerRichMail.isPicture(u) else { return }
            thumb = await ComposerPhoneThumb.make(u, pixels: PhoneMetrics.composerThumb * scale)
        }
    }
}

import Foundation

/// A file's kind by its name (moved from ThreadPhoneMessage.swift by unit S2, unchanged: that file stood over 200 lines).
enum ThreadFileKind {
    static func tag(_ name: String) -> String? {
        let ext = (name as NSString).pathExtension.uppercased()
        return ext.isEmpty || ext.count > 4 ? nil : ext
    }
    static func isPicture(_ name: String) -> Bool { ["PNG", "JPG", "JPEG", "GIF", "HEIC", "WEBP", "SVG", "MOV", "MP4"].contains((name as NSString).pathExtension.uppercased()) }
    /// The kind sign of the preview page (unit A1), the Mac chip's signs (AttachmentsMac/AttachmentChip.swift:154): a picture, a PDF, a video,
    /// a sound, else the document.
    static func symbol(_ name: String) -> String {
        switch (name as NSString).pathExtension.lowercased() {
        case "png", "jpg", "jpeg", "gif", "heic", "webp", "svg", "tif", "tiff": return "photo"
        case "pdf": return "doc.richtext"
        case "mov", "mp4", "m4v": return "play.rectangle"
        case "mp3", "m4a", "wav", "aac": return "waveform"
        default: return "doc"
        }
    }
}

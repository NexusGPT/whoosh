import CoreGraphics
import Foundation
import ImageIO   // lead, 21 Nov: the test picture below is drawn with CoreGraphics and encoded with ImageIO; Foundation alone names neither (compile probe27: 6 errors)

/// The socket's side of screens 42 and 43 and of the camera key: the rows that say what is drawn, and the acts, one per drawn control
/// (the same id for the control and its act). The long press on Send has one act, `iphone-composer.send.options`; the Send control is one
/// drawn view with two acts, so that act stands for the press itself (the socket cannot hold a finger down).
@MainActor
enum ComposerPhoneDoors {
    private static var add: ComposerPhoneAdd { .shared }
    private static var options: ComposerPhoneSend { .shared }
    private static var model: ComposerModel { .shared }

    static func rows() -> [String: (AppModel) throws -> [ControlRow]] {
        [
            ComposerPhoneIds.add: { _ in
                add.open ? [["ax": ComposerPhoneIds.add, "door": add.door?.rawValue ?? "", "tiles": add.door == nil ? ComposerPhoneAdd.Door.allCases.map(\.rawValue) : []]] : []
            },
            ComposerPhoneIds.permission: { _ in
                guard model.isOpen else { return [] }
                return [["ax": ComposerPhoneIds.permission, "door": add.door?.rawValue ?? "", "card": add.open && add.door != nil,
                         "camera_asked": add.cameraAsked, "library_opened": add.libraryOpened, "granted": add.granted]]
            },
            ComposerPhoneIds.sendOptions: { _ in
                guard options.open else { return [] }
                let times: [ControlRow] = ComposerPhoneSend.times().map { ["ax": ComposerPhoneIds.sendTime($0.id), "text": $0.title, "clock": $0.clock,
                                                                              "at_ms": Int64($0.date.timeIntervalSince1970 * 1000)] }
                let l = ComposerPhoneSend.laterToday()
                let later: ControlRow = ["text": Words.text("Later today"), "clock": l?.when.map { ComposerPhoneSend.ahead($0) } ?? "", "refused": l?.refusal != nil,
                                         "at_ms": l?.when.map { Int64($0.timeIntervalSince1970 * 1000) } ?? 0]
                return [["ax": ComposerPhoneIds.sendOptions, "open": true, "times": times, "later": later,
                         "pick_open": model.datePicking, "refusal": model.dateRefusal ?? "", "can_send": model.canSend]]
            },
            ComposerPhoneIds.ai: { _ in
                let a = ComposerPhoneAI.shared
                guard model.isOpen else { return [] }
                return [["ax": ComposerPhoneIds.ai, "shown": a.shown, "asking": a.asking, "busy": a.busy, "writes": a.writes, "last": a.last, "instruction": a.instruction,
                         "change": a.change, "change_shown": a.changeShown, "body": model.bodyText, "before": a.before, "line": model.line]]
            },
            ComposerPhoneIds.sent: { _ in
                options.records.enumerated().map { ["ax": ComposerPhoneIds.sentEntry($0.offset), "outbox_id": $0.element.outboxId,
                                                    "at_ms": $0.element.atMs] }
            },
        ]
    }

    static func clicks() -> [String: (AppModel) -> Bool] {
        var t: [String: (AppModel) -> Bool] = [
            ComposerPhoneIds.attach: { _ in add.toggle() },
            ComposerPhoneIds.camera: { _ in add.show(.camera) },
            ComposerPhoneIds.addCamera: { _ in add.choose(.camera) },
            ComposerPhoneIds.addLibrary: { _ in add.choose(.library) },
            ComposerPhoneIds.addScan: { _ in add.choose(.scan) },
            ComposerPhoneIds.addFiles: { _ in add.choose(.files) },
            ComposerPhoneIds.permissionAllow: { _ in add.allow() },
            ComposerPhoneIds.permissionLater: { _ in add.later() },
            ComposerPhoneIds.sendOptions: { _ in options.show() },
            ComposerPhoneIds.sendNow: { m in options.now(m) },
            ComposerPhoneIds.sendPick: { _ in options.pick() },
            ComposerPhoneIds.sendPickConfirm: { m in options.confirmPick(m) },
        ]
        t[ComposerPhoneIds.aiWrite] = { m in ComposerPhoneAI.shared.write(m) }
        t[ComposerPhoneIds.aiInstructionWrite] = { m in ComposerPhoneAI.shared.writeFromInstruction(m) }
        t[ComposerPhoneIds.aiChangeSend] = { m in ComposerPhoneAI.shared.requestChange(m) }
        t[ComposerPhoneIds.aiDiscard] = { m in ComposerPhoneAI.shared.discard(m) }
        if ComposerPhoneState.testCopy {
            t[ComposerPhoneIds.testShareFile] = { m in
                let dir = FileManager.default.temporaryDirectory.appendingPathComponent("whoosh-test-share", isDirectory: true)
                try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
                let url = dir.appendingPathComponent("IMG_2041.jpg")
                guard (try? Self.testPicture(bytes: 2_400_000).write(to: url)) != nil else { return false }      // a real picture (so its thumbnail can be made), padded to the drawn size
                if !model.isOpen { ComposerPhoneFeature.compose(m) }
                _ = model.attach(url)
                return true
            }
        }
        if ComposerPhoneState.testCopy { t[ComposerPhoneIds.holdDone] = { _ in ComposerPhoneState.shared.holdDone = true; ComposerPhoneState.shared.holdStart = Date().addingTimeInterval(86_400); return true }; t[ComposerPhoneIds.testFixtureWriter] = { _ in model.useFixtureWriter(); return true } }
        for i in 0..<3 { t[ComposerPhoneIds.sendTime(i)] = { m in options.later(i, m) } }
        return t
    }

    /// TEST COPIES ONLY: a small picture, a gradient, encoded as a JPEG and padded with zeros to `bytes` (a reader of the picture ignores bytes after its end).
    private static func testPicture(bytes: Int) -> Data {
        let w = 400, h = 300
        var px = [UInt8](repeating: 255, count: w * h * 4)
        for y in 0..<h { for x in 0..<w { let o = (y * w + x) * 4; px[o] = UInt8(x * 255 / w); px[o + 1] = UInt8(y * 255 / h); px[o + 2] = 160 } }
        let out = NSMutableData()
        guard let ctx = CGContext(data: &px, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4, space: CGColorSpaceCreateDeviceRGB(),
                                  bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue),
              let image = ctx.makeImage(),
              let dest = CGImageDestinationCreateWithData(out, "public.jpeg" as CFString, 1, nil) else { return Data(count: bytes) }
        CGImageDestinationAddImage(dest, image, nil)
        CGImageDestinationFinalize(dest)
        var data = out as Data
        if data.count < bytes { data.append(Data(count: bytes - data.count)) }
        return data
    }
}

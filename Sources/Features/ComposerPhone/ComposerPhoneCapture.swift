import SwiftUI
#if os(iOS)
import UIKit
import PhotosUI
import PDFKit
import VisionKit
import UniformTypeIdentifiers

/// The three pickers the Add sheet opens once a door was allowed. Each hands back files in the temporary folder; the draft attaches them.
/// No permission is asked here: the camera's question was asked by "Allow" (ComposerPhoneAdd), and the library's picker runs out of process.
struct PhoneCapturePicker: View {
    let kind: ComposerPhoneAdd.Capture
    var done: @MainActor ([URL]) -> Void

    var body: some View {
        switch kind {
        case .camera: PhoneCamera(done: done).ignoresSafeArea()
        case .library: PhoneLibrary(done: done)
        case .scan: PhoneScanner(done: done).ignoresSafeArea()
        }
    }
}

enum PhoneCaptureFiles {
    /// A file name's time part, "2026-11-19 09.41.12", in a fixed locale so the name never changes with the language.
    static func stamp() -> String {
        let f = DateFormatter()
        f.locale = Locale(identifier: "en_US_POSIX"); f.dateFormat = "yyyy-MM-dd HH.mm.ss"
        return f.string(from: Date())
    }

    static func write(_ data: Data, name: String) -> URL? {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent("composer-phone", isDirectory: true)
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        let url = dir.appendingPathComponent(name)
        do { try data.write(to: url, options: .atomic); return url } catch { return nil }
    }
}

private struct PhoneCamera: UIViewControllerRepresentable {
    var done: @MainActor ([URL]) -> Void

    func makeUIViewController(context: Context) -> UIImagePickerController {
        let c = UIImagePickerController()
        c.sourceType = .camera
        c.delegate = context.coordinator
        return c
    }

    func updateUIViewController(_ c: UIImagePickerController, context: Context) {}
    func makeCoordinator() -> Coordinator { Coordinator(done: done) }

    @MainActor final class Coordinator: NSObject, UIImagePickerControllerDelegate, UINavigationControllerDelegate {
        let done: @MainActor ([URL]) -> Void
        init(done: @escaping @MainActor ([URL]) -> Void) { self.done = done }

        func imagePickerController(_ p: UIImagePickerController, didFinishPickingMediaWithInfo info: [UIImagePickerController.InfoKey: Any]) {
            let url = (info[.originalImage] as? UIImage)?.jpegData(compressionQuality: 0.9).flatMap { PhoneCaptureFiles.write($0, name: "IMG_" + PhoneCaptureFiles.stamp() + ".jpg") }
            done(url.map { [$0] } ?? [])
        }

        func imagePickerControllerDidCancel(_ p: UIImagePickerController) { done([]) }
    }
}

private struct PhoneLibrary: UIViewControllerRepresentable {
    var done: @MainActor ([URL]) -> Void

    func makeUIViewController(context: Context) -> PHPickerViewController {
        var c = PHPickerConfiguration(photoLibrary: .shared())
        c.filter = .images
        c.selectionLimit = 0
        let p = PHPickerViewController(configuration: c)
        p.delegate = context.coordinator
        return p
    }

    func updateUIViewController(_ c: PHPickerViewController, context: Context) {}
    func makeCoordinator() -> Coordinator { Coordinator(done: done) }

    @MainActor final class Coordinator: NSObject, PHPickerViewControllerDelegate {
        let done: @MainActor ([URL]) -> Void
        init(done: @escaping @MainActor ([URL]) -> Void) { self.done = done }

        func picker(_ picker: PHPickerViewController, didFinishPicking results: [PHPickerResult]) {
            let providers = results.map(\.itemProvider)
            Task { @MainActor in done(await Self.files(providers)) }
        }

        /// The picked photos as files, in the order picked; one that cannot be read is left out.
        private static func files(_ providers: [NSItemProvider]) async -> [URL] {
            var out: [URL] = []
            for p in providers {
                guard let id = p.registeredTypeIdentifiers.first(where: { UTType($0)?.conforms(to: .image) == true }) else { continue }
                let data: Data? = await withCheckedContinuation { c in
                    p.loadDataRepresentation(forTypeIdentifier: id) { d, _ in c.resume(returning: d) }
                }
                guard let data else { continue }
                let ext = UTType(id)?.preferredFilenameExtension ?? "jpg"
                let base = p.suggestedName ?? "IMG_" + PhoneCaptureFiles.stamp()
                if let u = PhoneCaptureFiles.write(data, name: base + "." + ext) { out.append(u) }
            }
            return out
        }
    }
}

private struct PhoneScanner: UIViewControllerRepresentable {
    var done: @MainActor ([URL]) -> Void

    func makeUIViewController(context: Context) -> VNDocumentCameraViewController {
        let c = VNDocumentCameraViewController()
        c.delegate = context.coordinator
        return c
    }

    func updateUIViewController(_ c: VNDocumentCameraViewController, context: Context) {}
    func makeCoordinator() -> Coordinator { Coordinator(done: done) }

    @MainActor final class Coordinator: NSObject, @preconcurrency VNDocumentCameraViewControllerDelegate {
        let done: @MainActor ([URL]) -> Void
        init(done: @escaping @MainActor ([URL]) -> Void) { self.done = done }

        /// The scanned pages become one PDF.
        func documentCameraViewController(_ c: VNDocumentCameraViewController, didFinishWith scan: VNDocumentCameraScan) {
            let pdf = PDFDocument()
            for i in 0..<scan.pageCount {
                if let page = PDFPage(image: scan.imageOfPage(at: i)) { pdf.insert(page, at: pdf.pageCount) }
            }
            let url = pdf.dataRepresentation().flatMap { PhoneCaptureFiles.write($0, name: "SCAN_" + PhoneCaptureFiles.stamp() + ".pdf") }
            done(url.map { [$0] } ?? [])
        }

        func documentCameraViewControllerDidCancel(_ c: VNDocumentCameraViewController) { done([]) }
        func documentCameraViewController(_ c: VNDocumentCameraViewController, didFailWithError error: Error) { done([]) }
    }
}
#else
/// The Mac build has no camera, library or scanner here: the Add sheet's doors never reach this (the phone's screens are not shown on the Mac).
struct PhoneCapturePicker: View {
    let kind: ComposerPhoneAdd.Capture
    var done: @MainActor ([URL]) -> Void
    var body: some View { EmptyView() }
}
#endif

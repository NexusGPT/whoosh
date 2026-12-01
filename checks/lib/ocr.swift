import Foundation
import Vision
import ImageIO
// usage: ocr <png>...   One line per picture: <path> TAB <recognised lines, top to bottom, joined by " | ">, or <path> TAB UNREADABLE / ERROR <why>.
// Local text recognition only (Vision): no window, no network.
for path in CommandLine.arguments.dropFirst() {
    guard let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: path) as CFURL, nil),
          let img = CGImageSourceCreateImageAtIndex(src, 0, nil) else { print("\(path)\tUNREADABLE"); continue }
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.usesLanguageCorrection = false
    do { try VNImageRequestHandler(cgImage: img, options: [:]).perform([req]) } catch { print("\(path)\tERROR \(error)"); continue }
    let obs = (req.results ?? []).sorted { $0.boundingBox.maxY > $1.boundingBox.maxY }
    let lines = obs.compactMap { $0.topCandidates(1).first?.string }
    print("\(path)\t\(lines.joined(separator: " | "))")
}

import Foundation

/// The outside previews' registrations: the rows that report what each page draws, and the doors of the two pages.
public enum OutsidePreviewsFeature: FeatureModule {
    public static let id = "outsidepreviews"
    public static let surfaces: [String] = [OutsidePreviewsIds.widgetsSurface, OutsidePreviewsIds.settingsSurface, OutsidePreviewsIds.siriSurface]

    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] {
        [
            OutsidePreviewsIds.widgetsRows: { _ in
                guard let s = OutsidePreviewsSample.current else { return [] }
                return [["ax": OutsidePreviewsIds.widgetsRows, "waiting": s.waiting, "names": s.names, "recent": s.recent.count,
                         "first_subject": s.recent.first?.subject ?? "", "times": s.recent.map(\.time), "field": s.field]]
            },
            OutsidePreviewsIds.siriRows: { _ in
                #if os(iOS)
                guard let a = IntentsPhoneDeclared.current else { return [] }
                return [["ax": OutsidePreviewsIds.siriRows, "acts": a.count, "titles": a.map(\.title).joined(separator: "|"), "details": a.map(\.detail).joined(separator: "|")]]
                #else
                return []
                #endif
            },
            OutsidePreviewsIds.settingsRows: { _ in
                guard let b = OutsidePreviewsBundle.current else { return [] }
                return [["ax": OutsidePreviewsIds.settingsRows, "rows": b.rows.count, "titles": b.rows.map(\.title).joined(separator: "|"),
                         "footer": b.footer, "version": b.rows.first { $0.kind == "value" }?.value ?? "",
                         "switches": b.rows.filter { $0.kind == "toggle" }.count]]
            },
        ]
    }

    public static func clickTargets() -> [String: (AppModel) -> Bool] {
        [
            OutsidePreviewsIds.widgetsOpen: { m in m.overlay = OutsidePreviewsIds.widgetsSurface; return true },
            OutsidePreviewsIds.settingsOpen: { m in m.overlay = OutsidePreviewsIds.settingsSurface; return true },
            OutsidePreviewsIds.widgetsBack: { m in m.overlay = nil; return true },
            OutsidePreviewsIds.settingsBack: { m in m.overlay = nil; return true },
            OutsidePreviewsIds.siriOpen: { m in m.overlay = OutsidePreviewsIds.siriSurface; return true },
            OutsidePreviewsIds.siriBack: { m in m.overlay = nil; return true },
        ]
    }
}

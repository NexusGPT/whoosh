import SwiftUI

/// The skeleton hold (socket only, as the Mac's `mac-search.skeleton.hold`): the first answer stays unlisted and the skeleton stays until the release.
/// The sender-domain offers (SPEC A153) are among the field's offers now (`SearchPhoneSuggest.swift`: "From domain <domain>"); a tap makes the pill.
@MainActor
extension SearchPhoneModel {
    @discardableResult func hold() -> Bool { guard active else { return false }; holdSkeleton = true; dirty = true; settle(); return true }
    @discardableResult func release() -> Bool { guard active, holdSkeleton else { return false }; holdSkeleton = false; dirty = true; settle(); return true }
}

@MainActor
extension SearchPhoneModel {
    /// Unit A2.1: a result's open focuses its mail in the list's rows, so it reads them on the main thread (the phone's synchronous read,
    /// `refreshNow()`); SearchPhoneActs.swift keeps its 200 lines.
    func readForLanding() {
        #if os(iOS)
        app.refreshNow()
        #else
        app.refresh()
        #endif
    }
}

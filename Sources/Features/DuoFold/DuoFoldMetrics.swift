import SwiftUI

/// THE FOLD'S TOKENS (the lead's ruling of 22 Nov: a type size or a measure is named once, in a file of the part that declares no view): the
/// band a real half fold keeps. Values only; the views read them (DuoFoldBand.swift). Part of the WhooshUI package (Package.swift: one target
/// over Sources/), which the phone project takes whole (apps/ios/project.yml: package Whoosh, product WhooshUI): no project line is needed.
/// The desk's and the deck's measures (drawings M6 and M7) left with them (ruling D1.1, the lead, 24 Nov: no screen of its own at the half fold).
enum DuoFoldMetrics {
    /// The band a real half fold keeps empty when no band is given (the lead's design default, the owner's to overrule): as wide as the
    /// drawings' band (iphone-duo-s1 O5), at the middle of the space along the fold's axis. Awaiting its ledger row (DUO_FOLD_BAND_PT).
    static let bandWidth: CGFloat = 40   // awaiting its ledger row
}

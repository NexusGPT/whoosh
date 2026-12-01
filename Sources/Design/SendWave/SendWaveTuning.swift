import Foundation

/// Every number the shockwave reads, from the ledger (docs/CONSTANTS.md, generated into WhooshConstants).
enum SendWaveTuning {
    static let durationS = Double(WhooshConstants.SENDWAVE_MS) / 1000
    static let rings = WhooshConstants.SENDWAVE_RINGS
    static let channelOffset = WhooshConstants.SENDWAVE_CHANNEL_OFFSET
    static let frameMs = Double(WhooshConstants.FRAME_MS)

    static let lensPt = Double(WhooshConstants.SENDWAVE_LENS_PT)
    static let band = WhooshConstants.SENDWAVE_BAND
    static let strengthLight = WhooshConstants.SENDWAVE_TINT_LIGHT
    static let strengthDark = WhooshConstants.SENDWAVE_SCREEN_DARK
    static let edgeLight = WhooshConstants.SENDWAVE_EDGE_LIGHT
    static let edgeDark = WhooshConstants.SENDWAVE_EDGE_DARK
    /// The send wave fades over its last 20 % (lead ruling 2026-11-08).
    static let fadeFrom = 0.8

    /// The landing (owner 00:35, board cards-s3 "The landing animation"): its ring crosses the card over
    /// LAND_AURORA_MS, LAND_BAND of the card's diagonal, fading over its last 40 % (the board's LAND_AURORA_MS row).
    static let landingDurationS = Double(WhooshConstants.LAND_AURORA_MS) / 1000
    static let landingBand = WhooshConstants.LAND_BAND
    static let landingFadeFrom = 0.6

    // THE CYBER WAVE (lead design 20 Nov 2026, approved by the owner; docs/design/boards/sendwave-cyber-r1/wave_ref.py preset `cyber`). Every number is
    // a row of docs/CONSTANTS.md (SENDWAVE_CYBER_*), read from WhooshConstants: none is typed here. The page's second preset, `strong`, is the owner's "stronger".
    private typealias K = WhooshConstants
    static let cyberAmpShare = K.SENDWAVE_CYBER_AMP_SHARE, cyberAmpMinPt = Double(K.SENDWAVE_CYBER_AMP_MIN_PT), cyberAmpMaxPt = Double(K.SENDWAVE_CYBER_AMP_MAX_PT)
    static let cyberRing = K.SENDWAVE_CYBER_RING
    static let cyberBulge = K.SENDWAVE_CYBER_BULGE
    static let cyberChroma = K.SENDWAVE_CYBER_CHROMA
    static let cyberSliceHeightPt = Double(K.SENDWAVE_CYBER_SLICE_PT), cyberSlipPt = Double(K.SENDWAVE_CYBER_SLIP_PT)
    static let cyberSliceMs = Double(K.SENDWAVE_CYBER_SLICE_MS), cyberSliceThreshold = K.SENDWAVE_CYBER_SLICE_THRESHOLD
    static let cyberTint = K.SENDWAVE_CYBER_TINT, cyberRingSpacing = K.SENDWAVE_CYBER_RING_SPACING, cyberRingFall = K.SENDWAVE_CYBER_RING_FALL
    static let cyberBand = K.SENDWAVE_CYBER_BAND
    static let cyberRim = K.SENDWAVE_CYBER_RIM, cyberRimWidthPt = K.SENDWAVE_CYBER_RIM_WIDTH_PT
    static let cyberDots = K.SENDWAVE_CYBER_DOTS, cyberDotPitchPt = Double(K.SENDWAVE_CYBER_DOT_PITCH_PT), cyberDotRadius = K.SENDWAVE_CYBER_DOT_RADIUS
    static let cyberShade = K.SENDWAVE_CYBER_SHADE
    static let cyberSampleReachPt = Double(K.SENDWAVE_CYBER_SAMPLE_PT)

    /// The blue form's rings (SendWaveHue.blue): the share of white mixed into the accent for each ring, leading edge first (to file: SENDWAVE_CYBER_BLUE_STEPS).
    static let blueSteps: [Double] = [0, 0.22, 0.42, 0.60]   // awaiting its ledger row (SENDWAVE_CYBER_BLUE_STEPS: the lead files it with the next batch)

    /// The picture taken in the send's own turn (the BAND only: the rest of the screen is the system's own snapshot at device scale, so the bitmap may be small: half scale) (SendWavePhoneStage.fire), in pixels per point: its cost is in the key's turn, so it is the smallest that still carries the screen
    /// (the wave bends and blurs it): 1 = a quarter of the pixels of 2. Chosen from the pixel count (cost scales with it), not yet measured on the device (to file: SENDWAVE_TURN_SNAPSHOT_SCALE).
    static let turnSnapshotScale = 0.5

    /// The most a pixel behind the band's front moves in the reveal: 0, by the shader's window function (served in the record; the driven case measures it).
    static let maxShiftBehindFrontPt = 0.0

    /// Snapshot pixels per point: 2 = the screen's Retina resolution, 1 = half (the trade if the budget is missed).
    static let snapshotScale = Double(WhooshConstants.SENDWAVE_SNAPSHOT_SCALE)
}

import Foundation
/// The send shockwave's registration: the socket region `mac-main.sendwave` (one row per pane that has waved:
/// state, scheme, elapsed, and what the run cost). Listed in FeatureRegistry.all by the root.
public enum SendWaveFeature: FeatureModule {
    public static let id = "sendwave"
    public static let region = "mac-main.sendwave"
    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] {
        var rows: [String: (AppModel) throws -> [ControlRow]] = [region: { _ in SendWaveCenter.shared.rows() }, "iphone-sendwave.state": { _ in [warmRow()] }]
        #if os(macOS)
        rows["mac-main.sendwave.glass"] = { _ in [["ax": "mac-main.sendwave.glass", "panels": SendWaveStage.shared.glassCount, "open_panes": SendWaveStage.shared.openPaneCount]] }
        #endif
        return rows
    }

    /// `rows iphone-sendwave.state`: whether the shader's pipeline is compiled (and, on the phone, the glass is built): what the first open of a pane that sends does.
    @MainActor static func warmRow() -> ControlRow {
        #if os(iOS)
        let glass = SendWavePhoneStage.shared.prepared
        let glassShown = SendWavePhoneStage.shared.glassShown
        let rehearsed = SendWavePhoneStage.shared.rehearsed
        let rh = SendWavePhoneStage.shared.rehearsal
        #else
        let glass = true
        let glassShown = false
        let rehearsed = true
        let rh: Rehearsal? = nil
        #endif
        return ["ax": "iphone-sendwave.state", "warm": SendWaveShader.isWarm, "glass_ready": glass, "glass_shown": glassShown, "rehearsed": rehearsed, "rehearse_ms": rh?.totalMs ?? 0, "rehearse_max_turn_ms": rh?.maxTurnMs ?? 0, "rehearse_at_ms": rh?.beganAtMs ?? 0, "rehearse_step_ms": rh?.stepMs ?? []]
    }

    #if os(iOS) && DEBUG   // test doors: a Release iPhone build carries no test name (root round 15e)
    /// `iphone-sendwave.fire`: the cyber wave from the inbox's foot key (a send key's stand-in), as a send would start it; `iphone-sendwave.hold.<30|55|off>`:
    /// the wave stands still at that share of its run (the device's picture is then taken while the front crosses). Neither sends a mail.
    @MainActor public static func clickTargets() -> [String: (AppModel) -> Bool] {
        var c: [String: (AppModel) -> Bool] = [
            "iphone-sendwave.fire": { _ in
                SendWavePhoneStage.shared.fire(pane: "iphone-probe", button: PhoneKeySet.id("iphone-inbox", .fieldKey), reduceMotion: false); return true
            },
            "iphone-sendwave.prime": { _ in
                SendWavePhoneStage.shared.prime(button: PhoneKeySet.id("iphone-inbox", .fieldKey), pane: "iphone-probe"); return true       // the press of a send key: the wave begins now; `iphone-sendwave.fire` then adopts it
            },
            "iphone-sendwave.prime-work-fire": { _ in
                // The shape of a real send: the press primes, the send's work holds the main thread for 300 ms, then the send changes its state and `fire` follows, all in this one turn.
                let key = PhoneKeySet.id("iphone-inbox", .fieldKey)
                SendWavePhoneStage.shared.prime(button: key, pane: "iphone-probe")
                Thread.sleep(forTimeInterval: 0.3)
                SendWavePhoneStage.shared.fire(pane: "iphone-probe", button: key, reduceMotion: false)
                return true
            },
            "iphone-sendwave.fire-duo": { _ in
                SendWavePhoneStage.shared.fire(pane: "iphone-duo", button: PhoneKeySet.id("iphone-inbox", .fieldKey), reduceMotion: false); return true      // the opened Duo's pane: the blue form
            },
            "iphone-sendwave.warm": { _ in
                SendWavePhoneStage.shared.prepare(); Task { await SendWaveShader.warm() }; return true       // what the first open of a reply or a new message does
            },
            "iphone-sendwave.hold.off": { _ in SendWaveCenter.shared.holdT = nil; return true },
        ]
        for pct in [10, 15, 20, 30, 45, 55, 60, 70] { c["iphone-sendwave.hold.\(pct)"] = { _ in SendWaveCenter.shared.holdT = Double(pct) / 100; return true } }
        return c
    }
    #endif
}

import Foundation

/// What this part does to a screen's keys while the closed Duo's column is up (PhoneFrameKeys.adjust, the frame's hook): the open mail's set
/// becomes drawing C2's (DuoMailKeys, with the wheel pair of M8), and the Undo key takes the act slot while a send waits (M2). On the phone's
/// foot nothing changes.
@MainActor
enum DuoColumnKeys {
    static func apply(_ set: PhoneKeySet) -> PhoneKeySet {
        guard DuoColumnMode.column else { return set }
        let base = set.surface == ThreadPhoneKeys.surface ? DuoMailKeys.set(from: set, AppModel.shared, opened: DuoColumnMode.twoPanes) : set
        var keys = base.keys
        if DuoUndoKey.shared.live(at: Date()) != nil {
            let undo = DuoUndoKey.shared.key(surface: set.surface)
            if let i = keys.firstIndex(where: { $0.slot == .act }) { keys[i] = undo } else { keys.append(undo) }
        }
        return PhoneKeySet(surface: base.surface, keys: keys, fieldAccessory: base.fieldAccessory, fieldSign: base.fieldSign, find: base.find)
    }
}

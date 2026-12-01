import SwiftUI

/// The screen: the labels list. A label, its mail or a person is drawn by the phone's ONE stack after this screen's route
/// (LabelsPhoneRegistration, `PhoneRegistry.addPages`; docs/IPHONE-CONTRACT.md section 1). No NavigationStack here.
/// The door is `LabelsContactsPhoneState.openList/openLabel/openContact`, which also set the overlay (docs/lanes/labelscontactsphone.md).
public struct LabelsContactsPhoneRoot: View {
    public init() {}

    public var body: some View { LabelsListPhone() }
}

/// One page of the screen, as the root's stack draws it after the screen's route.
struct LabelsContactsPhonePage: View {
    let page: PhonePage

    var body: some View {
        switch page {
        case .label(let id): LabelPagePhone(id: id)
        case .mail(let id): LabelMailPhone(id: id)
        case .contact(let address): ContactPagePhone(address: address)
        case .entry(let id): LabelEntryPhone(id: id)
        case .ai(let id): LabelAiPhone(id: id)
        case .exit(let id): LabelExitPhone(id: id)
        case .preview(let id): LabelPreviewPhone(id: id)
        }
    }
}

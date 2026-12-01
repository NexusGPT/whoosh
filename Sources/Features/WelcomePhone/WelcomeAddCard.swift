import SwiftUI

/// "Add your mail" in the phone's look (g0.mjs frame 6, 6b) on the Mac's model (AddAccountModel) and its words: Email, Password (a secure
/// field), "The password stays in this iPhone's Keychain.", Continue, Manual setup. A refusal reads as 6b: one plain sentence, then Details.
/// `prefix` names the screen the card sits on (`iphone-welcome`, `iphone-add-account`): every control's id is `<prefix>.add.<control>`.
struct WelcomeAddCard: View {
    @Bindable var model: AddAccountModel
    let prefix: String
    /// ruling M2: the scroll's visible end in the column's content (0: none); the card's own end is under its top margin and padding
    var foldEnd: CGFloat = 0
    let submit: () -> Void
    @FocusState private var focus: AddAccountModel.Field?
    /// Ruling C1.2 (lead, 24 Nov; IP-quickstart-1.fields-take-focus): the form's own request wins while it is pending. `pending` is the field
    /// the model last asked the field focus to take, not landed yet; `superseded` the requests it replaced before they landed. A field focus
    /// that arrives for a superseded request is that old request's late echo: it is not written back into the model (it would put the model
    /// back on the address after the tap on the password), and the pending request is asked again. One echo is absorbed per superseded
    /// request, so a person's own tap is never held back twice. Main actor (the view's state).
    @State private var pending: AddAccountModel.Field?
    @State private var superseded: [AddAccountModel.Field] = []

    var body: some View {
        Group {
            if Self.microsoftOneKey(model) || WelcomeProviderPick.shared.microsoftAtEntry(model) { microsoftForm } else { plainForm }   // PP1 (P1a): a Microsoft address asks no password from its entry
        }
        .padding(.top, WelcomeMetrics.addPadTop).padding(.horizontal, WelcomeMetrics.addPadSide).padding(.bottom, WelcomeMetrics.addPadBottom)   // `.addc{padding:22px 20px 18px}`
        .background(WelcomeCardGround()).welcomeProviderSheet(model: model, prefix: prefix)   // PP1 (P1c): the sheet "Mail provider", opened by the found line's Change
        .onChange(of: focus) { _, f in
            if let f, let i = superseded.firstIndex(of: f) {   // C1.2: an old request's late echo: the model keeps the pending field
                superseded.remove(at: i)
                if let p = pending { focus = p }
                return
            }
            if f == pending { pending = nil; superseded.removeAll() }
            if let f, f != model.focus { model.setFocus(f) }
            WelcomeAddRunner.shared.editing = f != nil
        }
        .onChange(of: model.refusalTick) { _, _ in focus = .password }
        // the model's focus moves the field's (the socket's field taps, the Mac's own setFocus): the keyboard follows the screen's own action
        .onChange(of: model.focus) { _, f in
            guard focus != f else { return }
            if let p = pending, p != f { superseded.append(p) }   // C1.2: the earlier request is replaced before it landed
            pending = f
            focus = f
        }
        .onChange(of: WelcomeAddRunner.shared.keyboardDown) { _, _ in pending = nil; superseded.removeAll(); focus = nil }   // the test door `iphone-welcome.test-keyboard-down`
    }

    /// Ruling M1 (lead, 24 Nov; the owner's picture of 08:23): a Microsoft account found with Whoosh's own registration in use: no password,
    /// no app ID, one plain sentence in the notice's place, ONE main key in Continue's place that signs in, the way to an own ID under it,
    /// Manual setup last. While the sign-in waits or is refused: today's words under the main key, a refusal with Details.
    @ViewBuilder private var microsoftForm: some View {
        WelcomeFoldStack(end: cardEnd) {
            Text(AddAccountWords.welcomeTitle).phoneText(WelcomeMetrics.coachTitle).foregroundStyle(WhooshPalette.label).accessibilityAddTraits(.isHeader).padding(.bottom, WelcomeMetrics.addTitleGap).welcomeFold("title")
            Text(AddAccountWords.welcomeLead).phoneText(WelcomeMetrics.addLead).foregroundStyle(WhooshPalette.secondaryLabel)
                .fixedSize(horizontal: false, vertical: true).padding(.bottom, WelcomeMetrics.addLeadGap).welcomeFold("lead")
            caption(AddAccountWords.email).welcomeFold("email-caption")
            field(.address, AddAccountWords.addressPlaceholder, secure: false).padding(.bottom, WelcomeMetrics.addFieldGap).welcomeFold("email")
            WelcomeAddProviderLine(model: model, prefix: prefix).welcomeFold("provider")   // PP1: the found line, M1's sentence under it unchanged
            line(AddAccountWords.microsoftSignInPage, id: "ms-line").padding(.bottom, WelcomeMetrics.addHintGap).welcomeFold("ms-line")
            if model.manualOpen { WelcomeAddManual(model: model, prefix: prefix).padding(.bottom, WelcomeMetrics.addFieldGap).welcomeFold("manual-fields") }
            // its id is the sign-in act's own (SignInFeature: `<prefix>.add.oauth.sign-in`, model.signInTapped)
            WelcomeMainButton(control: WelcomeControl(ax: "\(prefix).add.oauth.sign-in", label: "Sign in with Microsoft"), enabled: model.canSignIn || (WelcomeProviderPick.shared.microsoftAtEntry(model) && !busy)) {
                WelcomeProviderPick.shared.signIn(model, submit: submit)   // PP1: at entry, Continue first, then the sign-in once found (one press)
            }
            .padding(.top, max(0, WelcomeMetrics.addButtonTop - WelcomeMetrics.addHintGap)).welcomeFold("sign-in")
            if model.oauthPhase != .idle { line(model.oauthPhase.words, id: "oauth.state").padding(.top, WelcomeMetrics.addFieldGap).welcomeFold("oauth-state") }
            if model.hasProblem, model.errorCause != .basicAuthDisabled {
                WelcomeAddRefusal(model: model, prefix: prefix).padding(.top, WelcomeMetrics.addFieldGap).welcomeFold("refusal")
            }
            if Self.microsoftOneKey(model) { WelcomeTextButton(control: WelcomeControl(ax: "\(prefix).add.oauth.own-id", label: "Use your organisation’s own ID")) { _ = model.openOwnId() }
                .padding(.top, WelcomeMetrics.addManualTop).welcomeFold("own-id") }   // PP1: the own ID once the servers are found (its act needs them)
            WelcomeTextButton(control: WelcomeControl(ax: "\(prefix).add.manual", label: model.manualOpen ? "Hide manual setup" : "Manual setup")) {
                _ = model.toggleManual()
            }
            .padding(.bottom, WelcomeMetrics.addManualFoot).welcomeFold("manual")
        }
    }

    /// Ruling M1's state: a Microsoft account found, Whoosh's own registration in use (`usesDefaultClient`: no own ID saved, the person has
    /// not opened "Use your organisation’s own ID"). Main actor, as the model and the shipped ID are.
    /// the visible end in the card's own column (under the column's top margin and the card's top padding); 0: no fold
    private var cardEnd: CGFloat { foldEnd > 0 ? foldEnd - WelcomeMetrics.addColTop - WelcomeMetrics.addPadTop : 0 }

    static func microsoftOneKey(_ model: AddAccountModel) -> Bool {
        model.oauthKind == .microsoft && model.stage == .summary && model.usesDefaultClient
    }

    /// The plain form: Email, Password, the Keychain line, a found provider's sign-in block, Continue, Manual setup.
    @ViewBuilder private var plainForm: some View {
        // the drawn spaces (brand.css:63-64 `.addc h5{margin:0 0 4px}`, `.addc>p{margin:0 0 14px}`, `.addc .cap{margin:2px 0 6px}`,
        // `.addc .inp{margin:0 0 10px}`, `.addc .hint{margin:0 0 12px}`, `.addc .btn{margin:6px 0 0}`; g0.mjs:59 the second button `margin:2px 0 -6px`,
        // kit.css:33 `.btn.t{height:40px}`). Two margins that meet COLLAPSE (CSS block layout): the larger one stands, never the sum (lead r7: the
        // card ended 25 low, 6 of it under the note: 12 + 6 had been added)
        WelcomeFoldStack(end: cardEnd) {
            Text(AddAccountWords.welcomeTitle).phoneText(WelcomeMetrics.coachTitle).foregroundStyle(WhooshPalette.label).accessibilityAddTraits(.isHeader).padding(.bottom, WelcomeMetrics.addTitleGap).welcomeFold("title")   // `.addc h5` 600 23/1.2
            Text(AddAccountWords.welcomeLead).phoneText(WelcomeMetrics.addLead).foregroundStyle(WhooshPalette.secondaryLabel).fixedSize(horizontal: false, vertical: true).padding(.bottom, WelcomeMetrics.addLeadGap).welcomeFold("lead")
            caption(AddAccountWords.email).welcomeFold("email-caption")
            field(.address, AddAccountWords.addressPlaceholder, secure: false).padding(.bottom, WelcomeMetrics.addFieldGap).welcomeFold("email")
            WelcomeAddProviderLine(model: model, prefix: prefix).welcomeFold("provider")   // PP1: the provider named (its mark, its word, Change)
            let google = WelcomeProviderPick.shared.googleField(model)   // PP1: Google with no sign-in block asks for an app password (the drawing's P3c)
            caption(google ? Words.text("App password") : AddAccountWords.password).welcomeFold("password-caption")
            field(.password, AddAccountWords.passwordPlaceholder, secure: true).padding(.bottom, WelcomeMetrics.addFieldGap).welcomeFold("password")
            WelcomeAddPasswordHint(model: model, prefix: prefix).welcomeFold("keychain")   // the Keychain line, or Google's hint and page
            if !model.notice.isEmpty { line(model.notice, id: "notice").padding(.bottom, WelcomeMetrics.addFieldGap).welcomeFold("notice") }
            // A208: a Microsoft or Google address, found: the Mac's sign-in block, its ids under this card's prefix (SignInFeature.swift)
            // the sign-in block keeps the card's gap under it before Continue, as the note does on the plain form (lead r11 QN8: its small
            // "Sign in" key stood directly on Continue: the block has no foot of its own and Continue's 6 collapses into the 12 above it)
            if model.oauthKind != nil, model.stage == .summary {
                AddAccountOAuthView(model: model, prefix: prefix)
                    .background { Color.clear.whooshAx("\(prefix).add.oauth-box") }   // measurable: the check reads the block's foot over Continue
                    .welcomeFold("oauth")
                    .padding(.bottom, WelcomeMetrics.addHintGap)
            }
            if model.hasProblem { WelcomeAddRefusal(model: model, prefix: prefix).padding(.bottom, WelcomeMetrics.addFieldGap).welcomeFold("refusal") }
            if !WelcomeAddRunner.shared.waitLine.isEmpty { line(WelcomeAddRunner.shared.waitLine, id: "wait").padding(.bottom, WelcomeMetrics.addFieldGap).welcomeFold("wait") }
            if model.manualOpen { WelcomeAddManual(model: model, prefix: prefix).padding(.bottom, WelcomeMetrics.addFieldGap).welcomeFold("manual-fields") }
            WelcomeMainButton(control: WelcomeControl(ax: "\(prefix).add.continue", label: continueWord), enabled: !busy, action: submit)
                .padding(.top, max(0, WelcomeMetrics.addButtonTop - WelcomeMetrics.addHintGap))   // 6 under the hint's 12: collapsed into it
                .welcomeFold("continue")
            // the second button is drawn 52 tall, 2 under Continue, its foot 6 into the card's padding: built 44 tall, the 4 + 4 it lacks kept
            WelcomeTextButton(control: WelcomeControl(ax: "\(prefix).add.manual", label: model.manualOpen ? "Hide manual setup" : "Manual setup")) {
                _ = model.toggleManual()
            }
            .padding(.top, WelcomeMetrics.addManualTop).padding(.bottom, WelcomeMetrics.addManualFoot).welcomeFold("manual")
        }
    }

    private var busy: Bool { model.stage == .detecting || model.stage == .validating }
    /// The catalogue key of the main button's word: Continue, then Finding… and Adding… while the engine works (the Mac's words).
    private var continueWord: String {
        switch model.stage {
        case .detecting: "Finding…"
        case .validating: "Adding…"
        default: "Continue"
        }
    }

    /// `.addc .cap` 12.5 600, margin 2 0 6: its 2 collapses into the 14 above the first (`.addc>p`) and the 10 above the second (`.addc .inp`)
    private func caption(_ text: String) -> some View {
        Text(text).phoneText(WelcomeMetrics.fieldCaption).foregroundStyle(WhooshPalette.secondaryLabel)
            .padding(.bottom, WelcomeMetrics.addCapGap)
    }

    private func line(_ text: String, id: String) -> some View {
        Text(text).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.label).fixedSize(horizontal: false, vertical: true)
            .accessibilityIdentifier("\(prefix).add.\(id)")
    }

    @ViewBuilder private func field(_ f: AddAccountModel.Field, _ placeholder: String, secure: Bool) -> some View {
        let shown = f == .password && WelcomeProviderPick.shared.googleField(model) ? Words.text("Paste it here") : placeholder   // PP1: Google's app password (P3c)
        let text = Binding(get: { model.text(f) }, set: { if $0 != model.text(f) { model.setFocus(f); model.set(f, $0) } })
        Group {
            if secure { WelcomePasswordField(placeholder: shown, text: text) } else { WelcomeEmailField(placeholder: shown, text: text) }
        }
        .phoneText(PhoneType.body).focused($focus, equals: f).submitLabel(secure ? .go : .next)
        .onSubmit { if secure { focus = nil; submit() } else { focus = Self.microsoftOneKey(model) || WelcomeProviderPick.shared.microsoftAtEntry(model) ? nil : .password } }
        // `.inp{height:50px;border-radius:14px;padding:0 14px;font-size:17px}`, `.addc .inp{background:var(--card);box-shadow:inset 0 0 0 .5px var(--line)}`
        .padding(.horizontal, WhooshSpacing.s14).frame(height: WelcomeMetrics.fieldHeight)
        .background(RoundedRectangle(cornerRadius: WelcomeMetrics.sampleRadius, style: .continuous).fill(WhooshPalette.field))
        .overlay(RoundedRectangle(cornerRadius: WelcomeMetrics.sampleRadius, style: .continuous).strokeBorder(WhooshPalette.separator, lineWidth: WelcomeMetrics.keyLine))
        .accessibilityIdentifier("\(prefix).add.\(f.id)")
    }
}

/// The address field: the e-mail keyboard and no capital letter on a phone (iOS only: the Mac app compiles this folder too).
struct WelcomeEmailField: View {
    let placeholder: String
    let text: Binding<String>

    var body: some View {
        #if os(iOS)
        TextField(placeholder, text: text).textContentType(.emailAddress).keyboardType(.emailAddress)
            .textInputAutocapitalization(.never).autocorrectionDisabled()
        #else
        TextField(placeholder, text: text).autocorrectionDisabled()
        #endif
    }
}

/// The password field: a SECURE field, so no picture and no accessibility read shows the password (iOS fills it from the Keychain).
struct WelcomePasswordField: View {
    let placeholder: String
    let text: Binding<String>

    var body: some View {
        #if os(iOS)
        SecureField(placeholder, text: text).textContentType(.password)
        #else
        SecureField(placeholder, text: text)
        #endif
    }
}

/// 6b: the refusal in one plain sentence (the Mac's own: AddAccountModel.errorText), then Details for the server's words, closed.
struct WelcomeAddRefusal: View {
    let model: AddAccountModel
    let prefix: String

    var body: some View {
        VStack(alignment: .leading, spacing: WhooshSpacing.s6) {
            Text(model.errorText).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.label)
                .fixedSize(horizontal: false, vertical: true).accessibilityIdentifier("\(prefix).add.refusal")
            if !model.errorDetails.isEmpty {
                Button { _ = model.toggleDetails() } label: {
                    Text(model.detailsOpen ? AddAccountWords.detailsHide : AddAccountWords.detailsShow).phoneText(PhoneType.subhead, emphasized: true)
                        .foregroundStyle(WhooshPalette.selection).frame(minHeight: WelcomeMetrics.textButton)
                }
                .buttonStyle(PressStyle()).accessibilityIdentifier("\(prefix).add.details")
                if model.detailsOpen {
                    Text(verbatim: model.errorDetails).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel)
                        .fixedSize(horizontal: false, vertical: true).textSelection(.enabled).accessibilityIdentifier("\(prefix).add.details-text")
                }
            }
        }
        .padding(WhooshSpacing.s12).frame(maxWidth: .infinity, alignment: .leading)
        // the drawn warning box of frame 6b, `.s1 .warn` (docs/design/boards/iphone-screens-s1/brand.css:17): the warning token at 12 % over the
        // page's ground, the words in the first ink; no sign, as drawn
        .background(RoundedRectangle(cornerRadius: WhooshRadius.field, style: .continuous).fill(WhooshPalette.background)
            .overlay(RoundedRectangle(cornerRadius: WhooshRadius.field, style: .continuous).fill(WhooshPalette.warning.opacity(WelcomeMetrics.warnMix))))
    }
}

/// Manual setup: the Mac flow's server fields (incoming, sending, the username) in the phone's look, one column. The security of each side
/// keeps the Mac's usual values (AddAccountDraft.fillUsual: SSL in, STARTTLS out).
struct WelcomeAddManual: View {
    @Bindable var model: AddAccountModel
    let prefix: String

    var body: some View {
        VStack(alignment: .leading, spacing: WhooshSpacing.s6) {
            Text(AddAccountWords.incomingCap).phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.secondaryLabel)
            row("imapHost", "imap.\(model.domain)")
            row("imapPort", "")
            Text(AddAccountWords.outgoingCap).phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.secondaryLabel)
            row("smtpHost", "smtp.\(model.domain)")
            row("smtpPort", "")
            Text(AddAccountWords.username).phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.secondaryLabel)
            row("username", model.address)
        }
        .padding(.top, WhooshSpacing.s4)
    }

    private func row(_ id: String, _ placeholder: String) -> some View {
        let f = AddAccountModel.Field(id)
        return TextField(placeholder, text: Binding(get: { model.text(f) }, set: { if $0 != model.text(f) { model.setFocus(f); model.set(f, $0) } }))
            .phoneText(PhoneType.body).autocorrectionDisabled()
            .padding(.horizontal, WhooshSpacing.s14).frame(height: WelcomeMetrics.fieldHeight)
            .background(RoundedRectangle(cornerRadius: WhooshRadius.field, style: .continuous).fill(WhooshPalette.panel))
            .accessibilityIdentifier("\(prefix).add.manual.\(id)")
    }
}

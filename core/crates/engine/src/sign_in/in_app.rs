//! A208: the phone's sign-in by the app's own address. `StartOAuthSignInInApp` reads Waiting on an authorize URL that returns to
//! `OAUTH_APP_REDIRECT_URI` (no loopback, no browser: the app opens the page in its own sign-in sheet); `FinishOAuthSignIn`
//! takes the URL the sheet came back with and runs the same exchange and storage as the Mac's loopback. Dispatched by one line
//! of rust_core.rs (`c if crate::sign_in::in_app::is_command(&c) => self.sign_in.run_in_app_for(c, &accounts, &log)`). Every
//! refusal carries a code from `codes`, as the Mac's do; the callback URL holds a code and is never written into a refusal or a
//! log line. A sign-in that ends Done for an address that is already an account ("Sign in again") asks that account's sync to
//! try again now, once (`sync::retry_now`): a sync stopped by a refused refresh waits for the owner's action, never for time
//! (sync-engine `run_resuming`), and its running token reads the new refresh token from the same Keychain item.
use contracts::{
    Command, CommandOutcome, CoreError, KeychainRef, MailProvider, OAuthProvider, OAuthSignInState,
    OAUTH_APP_REDIRECT_URI,
};

use std::path::Path;

use secrets::ReadSecret;
use store::SyncAccount;

use super::{codes, OAuthMutant, SignIn};

/// The two commands of this door.
pub fn is_command(c: &Command) -> bool {
    matches!(
        c,
        Command::StartOAuthSignInInApp { .. } | Command::FinishOAuthSignIn { .. }
    )
}

impl SignIn {
    /// The two commands with the core's accounts: a FinishOAuthSignIn for an address among them resumes that account's sync once
    /// the sign-in is Done.
    /// Each return of a FinishOAuthSignIn writes its one line into the core's log file `log` (`crate::log::path_beside(store.path())`,
    /// the core.log read on the owner's phone; unit E2 round 2).
    pub fn run_in_app_for(
        &self,
        c: Command,
        accounts: &[SyncAccount],
        log: &Path,
    ) -> Result<CommandOutcome, CoreError> {
        match c {
            Command::StartOAuthSignInInApp { account_draft_id } => {
                self.restore_stored_client(&account_draft_id, accounts);
                self.start_in_app_logged(&account_draft_id, log)
            }
            Command::FinishOAuthSignIn {
                account_draft_id,
                callback_url,
            } => {
                let then = self.resume_on_done(&account_draft_id, accounts);
                self.finish_in_app_then(&account_draft_id, &callback_url, then, log)
            }
            other => self.run_in_app(other, log),
        }
    }

    /// The Mac's `StartOAuthSignIn` with the core's accounts (A208): the loopback sign-in as before; when it ends Done for an address
    /// that is already an account ("Sign in again" in the Mac's Settings), that account's sync is asked to try again at once.
    pub fn start_for(
        &self,
        draft: &str,
        accounts: &[SyncAccount],
    ) -> Result<CommandOutcome, CoreError> {
        self.restore_stored_client(draft, accounts);
        let then = self.resume_on_done(draft, accounts);
        self.start_with(draft, then)
    }

    /// Sign in again with the account's OWN client ID: when this run of the core holds no client for `draft` (after a relaunch) and
    /// `draft` is a stored OAuth2 account, the ID it was added with is read back from its Keychain item (`<address>:oauth-client`, beside
    /// the refresh item the store names) and set again, so the sign-in, its code exchange and the account's later refreshes use the same
    /// ID. Nothing stored (or a run that already holds a client): nothing changes, and a start without a client is refused with
    /// `oauth.no_client_id` (the app then sets the default ID). The authority is the account's own through the start's usual path: a
    /// single-tenant ID is refused at `common` and signs in at its tenant (flow.rs `Authorities::fallback`).
    fn restore_stored_client(&self, draft: &str, accounts: &[SyncAccount]) {
        let Ok(d) = contracts::oauth_account_draft_id(draft.to_string()) else {
            return;
        };
        if self.sign_ins.state(&d) != OAuthSignInState::NeedsClientId {
            return;
        }
        let Some(a) = accounts
            .iter()
            .find(|a| a.oauth && a.account.address.trim().eq_ignore_ascii_case(&d))
        else {
            return;
        };
        let Some((service, _)) = a.keychain_ref.split_once('\u{1f}') else {
            return;
        };
        let item = KeychainRef {
            service: service.to_string(),
            account: oauth::client_secret_name(&d),
        };
        let Ok(secret) = self.sign_ins.read.execute(&item) else {
            return;
        };
        let id = String::from_utf8_lossy(secret.expose()).into_owned();
        let provider = match a.account.provider {
            MailProvider::Google => OAuthProvider::Google,
            _ => OAuthProvider::Microsoft,
        };
        if let Err(e) = self.sign_ins.set_client(&d, provider, &id) {
            eprintln!("sign in again: the stored app ID of this account was not set again: {e}");
        }
    }

    /// What runs when a sign-in of `draft` ends: Done for an address among `accounts` asks each of those accounts' sync to try again
    /// now, once (`sync::retry_now`). The rig mutant `oauth-no-resume` leaves it out.
    fn resume_on_done(
        &self,
        draft: &str,
        accounts: &[SyncAccount],
    ) -> impl FnOnce(&OAuthSignInState) + Send + 'static {
        let ids: Vec<String> = accounts
            .iter()
            .filter(|a| a.account.address.trim().eq_ignore_ascii_case(draft.trim()))
            .map(|a| a.account.id.clone())
            .collect();
        let resume = self.mutant != OAuthMutant::NoResume;
        move |end| {
            if resume && *end == OAuthSignInState::Done {
                for id in &ids {
                    crate::sync::retry_now(id);
                }
            }
        }
    }

    /// The two commands without the accounts (an address that is not an account yet): nothing to resume.
    pub fn run_in_app(&self, c: Command, log: &Path) -> Result<CommandOutcome, CoreError> {
        match c {
            Command::StartOAuthSignInInApp { account_draft_id } => {
                self.start_in_app_logged(&account_draft_id, log)
            }
            Command::FinishOAuthSignIn {
                account_draft_id,
                callback_url,
            } => self.finish_in_app(&account_draft_id, &callback_url, log),
            _ => Err(codes::refusal(
                "this is not a sign-in command",
                codes::NOT_BUILT_YET,
                "",
            )),
        }
    }

    /// `start_in_app`, and a refused start writes its one line into the core's log file `log` (unit E3): the provider word, the
    /// refusal's code from `codes` and `step=start`. A start that reads Waiting writes nothing (its answer's FinishOAuthSignIn does).
    fn start_in_app_logged(&self, draft: &str, log: &Path) -> Result<CommandOutcome, CoreError> {
        let r = self.start_in_app(draft);
        if let Err(e) = &r {
            let provider = provider_word(self.sign_ins.provider_of(draft));
            crate::log::log_line(log, &format!("sign-in: provider={provider} return=refused code={} step=start", code_word(e)));
        }
        r
    }

    /// `StartOAuthSignInInApp`: `oauth.no_client_id` before a client ID; the mutant `oauth-never-waiting` returns without Waiting.
    pub fn start_in_app(&self, draft: &str) -> Result<CommandOutcome, CoreError> {
        let done = CommandOutcome {
            undo_entry_id: None,
            created_id: None,
        };
        if self.mutant == OAuthMutant::NeverWaiting {
            return Ok(done);
        }
        match self.sign_ins.start_in_app(draft, OAUTH_APP_REDIRECT_URI) {
            Ok(_) => Ok(done),
            Err(e @ CoreError::Invalid { .. }) if matches!(&e, CoreError::Invalid { field, .. } if field == "client_id") => {
                Err(codes::coded(e, codes::NO_CLIENT_ID, draft.trim()))
            }
            Err(e) => {
                let code = codes::refused_code(&e.to_string());
                Err(codes::coded(e, code, draft.trim()))
            }
        }
    }

    /// `FinishOAuthSignIn`: a refusal reads `oauth.consent_required` when the provider's words say so, else `oauth.refused`.
    pub fn finish_in_app(
        &self,
        draft: &str,
        callback_url: &str,
        log: &Path,
    ) -> Result<CommandOutcome, CoreError> {
        self.finish_in_app_then(draft, callback_url, |_| {}, log)
    }

    fn finish_in_app_then<F>(
        &self,
        draft: &str,
        callback_url: &str,
        then: F,
        log: &Path,
    ) -> Result<CommandOutcome, CoreError>
    where
        F: FnOnce(&OAuthSignInState) + Send + 'static,
    {
        // the one log line of a sign-in's return (unit E2): class words only, never the URL, a code value, a token, an address or a tenant
        let provider = provider_word(self.sign_ins.provider_of(draft));
        // unit E3: an answer whose code is exchanged ends on the exchange's thread; that end writes its own line there, after this
        // call's `accepted` line (`written`), in class words and its duration: Refused as `exchange_end` reads it, Done as
        // `return=done` (ruling E3.1: the good end and its duration are readable on the phone).
        let (written, after) = std::sync::mpsc::channel::<()>();
        let path = log.to_path_buf();
        let asked = std::time::Instant::now();
        let ended = move |end: &OAuthSignInState| {
            let ms = asked.elapsed().as_millis();
            then(end);
            let class = match end {
                OAuthSignInState::Done => Some("return=done step=exchange".to_string()),
                OAuthSignInState::Refused { words } => {
                    let (back, reason) = exchange_end(words);
                    Some(format!("return={back} step=exchange reason={reason}"))
                }
                _ => None,
            };
            if let Some(class) = class {
                let _ = after.recv_timeout(std::time::Duration::from_secs(5));
                crate::log::log_line(&path, &format!("sign-in: provider={provider} {class} ms={ms}"));
            }
        };
        let r = self.sign_ins.finish_in_app_then(draft, callback_url, ended);
        let back = match &r {
            Ok(()) => "accepted".to_string(),
            // the sheet closed before the sign-in finished: an empty answer (contracts FinishOAuthSignIn)
            Err(_) if callback_url.trim().is_empty() => "cancelled".to_string(),
            Err(e) => format!("refused code={}", codes::refused_code(&e.to_string())),
        };
        crate::log::log_line(log, &format!("sign-in: provider={provider} return={back}"));
        let _ = written.send(());
        match r {
            Ok(()) => Ok(CommandOutcome {
                undo_entry_id: None,
                created_id: None,
            }),
            Err(e) => {
                let code = codes::refused_code(&e.to_string());
                Err(codes::coded(e, code, draft.trim()))
            }
        }
    }
}

/// The provider word of a sign-in's log line.
fn provider_word(p: Option<OAuthProvider>) -> &'static str {
    match p {
        Some(OAuthProvider::Microsoft) => "microsoft365",
        Some(OAuthProvider::Google) => "google",
        None => "none",
    }
}

/// The code of a refusal for a log line (unit E3): one of `codes`' own words, else `other`; never a word the error carries itself.
fn code_word(e: &CoreError) -> &'static str {
    let code = match e {
        CoreError::Action { failure } => failure.code.as_deref().unwrap_or(""),
        _ => "",
    };
    [
        codes::NO_CLIENT_ID,
        codes::REFUSED,
        codes::CONSENT_REQUIRED,
        codes::BROWSER,
        codes::KEYCHAIN,
        codes::NOT_BUILT_YET,
        codes::SIGN_IN_NOT_DONE,
        codes::NO_REFRESH_TOKEN,
    ]
    .into_iter()
    .find(|c| *c == code)
    .unwrap_or("other")
}

/// How a sign-in that ended Refused after its code exchange returned (unit E3): `refused` (the provider said no) or `failed` (the
/// exchange or its keeping broke), and a reason word from a fixed list. Never the words themselves: they can carry the address, its
/// tenant, the provider's text or a host.
fn exchange_end(words: &str) -> (&'static str, &'static str) {
    let w = words.to_ascii_lowercase();
    if codes::is_consent_required(words) {
        ("refused", "consent_required")
    } else if words.contains(oauth::SINGLE_TENANT_REFUSAL) {
        ("refused", "single_tenant")
    } else if w.contains("could not be reached") || w.contains("could not be read") {
        ("failed", "unreachable")
    } else if w.contains("no refresh token") {
        ("failed", "no_refresh_token")
    } else if w.contains("keychain") {
        ("failed", "keychain")
    } else if w.contains("sign-in server refused") {
        ("refused", "provider")
    } else {
        ("failed", "other")
    }
}

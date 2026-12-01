//! The sign-in of one account being added, from the pasted client ID to the refresh token in the Keychain.
use std::collections::HashMap;
use std::sync::{Arc, Mutex};
use std::time::Duration;

use contracts::{check_oauth_client_id, oauth_endpoints, ActionFailed, Clock, CoreError, KeychainRef, OAuthAuthority, OAuthProvider, OAuthSignInState};
use secrets::{ReadSecret, Secret, SecretKind, StoreSecret};

use crate::loopback::{query, Loopback, LoopbackAnswer};
use crate::pkce::{random_url_safe, Pkce};
use crate::token::{exchange_code, TokenEndpoint};
use crate::url::authorize_url;
use crate::{authority_secret_name, client_secret_name, refresh_secret_name};

/// Opens a URL in the person's browser (the app's NSWorkspace call; a test follows the redirect itself).
pub trait OpenBrowser: Send + Sync {
    fn open(&self, url: &str) -> Result<(), CoreError>;
}

/// Where an address signs in when the default authority refuses its client ID (slice 2b): a person's OWN registration made
/// for "this organizational directory only" is refused at Microsoft's `common` authority with AADSTS50194; the sign-in then
/// runs once more at the authority `fallback` answers (the tenant of the address's domain, or `organizations`).
pub trait Authorities: Send + Sync {
    /// The authority a sign-in starts at (Microsoft: `common`, right for a multi-tenant registration such as the default).
    fn first(&self, provider: OAuthProvider) -> OAuthAuthority;
    fn fallback(&self, provider: OAuthProvider, address: &str) -> Result<OAuthAuthority, CoreError>;
}

/// Microsoft's refusal of a single-tenant registration at a multi-tenant authority.
pub const SINGLE_TENANT_REFUSAL: &str = "AADSTS50194";

/// The code a browser that would not open carries (the shared refusal list of slice 2b).
pub const BROWSER_CODE: &str = "oauth.browser";

struct Entry { provider: OAuthProvider, state: OAuthSignInState, authority: Option<OAuthAuthority> }

/// A sign-in started in the app (the phone, A208): what its one answer is checked against, kept until that answer comes.
struct Pending { pkce: Pkce, state: String, redirect: String, authority: OAuthAuthority, client: String, retried: bool }

type PendingBook = Arc<Mutex<HashMap<String, Pending>>>;
fn take_pending(book: &PendingBook, draft: &str) -> Option<Pending> { book.lock().unwrap_or_else(|e| e.into_inner()).remove(draft) }

pub struct SignIns {
    pub store: Arc<dyn StoreSecret>,
    pub read: Arc<dyn ReadSecret>,
    pub endpoint: Arc<dyn TokenEndpoint>,
    pub browser: Arc<dyn OpenBrowser>,
    pub clock: Arc<dyn Clock>,
    /// how long the loopback waits for the browser's answer (OAUTH_LOOPBACK_TIMEOUT_S)
    pub timeout: Duration,
    /// the provider endpoints; the contract's table in the app, a local fake authority in tests
    pub endpoints: fn(OAuthProvider) -> OAuthAuthority,
    /// the first authority and the fallback per address after an AADSTS50194 refusal; None = `endpoints`, no fallback
    pub authorities: Option<Arc<dyn Authorities>>,
    entries: Arc<Mutex<HashMap<String, Entry>>>,
    /// the Keychain references the store answered, by item name (the client ID and the refresh token)
    refs: Arc<Mutex<HashMap<String, KeychainRef>>>,
    /// the sign-ins started in the app, by draft: each answer is used once (`finish_in_app` removes it first)
    pending: PendingBook,
}

impl SignIns {
    pub fn new(store: Arc<dyn StoreSecret>, read: Arc<dyn ReadSecret>, endpoint: Arc<dyn TokenEndpoint>, browser: Arc<dyn OpenBrowser>, clock: Arc<dyn Clock>, timeout: Duration) -> SignIns {
        SignIns { store, read, endpoint, browser, clock, timeout, endpoints: oauth_endpoints, authorities: None, entries: Arc::new(Mutex::new(HashMap::new())), refs: Arc::new(Mutex::new(HashMap::new())), pending: Arc::new(Mutex::new(HashMap::new())) }
    }

    fn lock(&self) -> std::sync::MutexGuard<'_, HashMap<String, Entry>> { self.entries.lock().unwrap_or_else(|e| e.into_inner()) }

    /// SetOAuthClient: the client ID is checked, then kept in the Keychain; a sign-in made with an older ID is forgotten.
    pub fn set_client(&self, draft: &str, provider: OAuthProvider, client_id: &str) -> Result<(), CoreError> {
        let draft = contracts::oauth_account_draft_id(draft.to_string())?;
        let id = check_oauth_client_id(provider, client_id.to_string())?;
        let name = client_secret_name(&draft);
        let r = self.store.execute(SecretKind::AccountCredential, &name, &Secret::new(id.into_bytes()))?;
        self.refs.lock().unwrap_or_else(|e| e.into_inner()).insert(name, r);
        take_pending(&self.pending, &draft);   // an answer to a sign-in made with the old ID is not used
        self.lock().insert(draft, Entry { provider, state: OAuthSignInState::Ready, authority: None });
        Ok(())
    }

    pub fn state(&self, draft: &str) -> OAuthSignInState {
        let Ok(draft) = contracts::oauth_account_draft_id(draft.to_string()) else { return OAuthSignInState::NeedsClientId };
        self.lock().get(&draft).map(|e| e.state.clone()).unwrap_or(OAuthSignInState::NeedsClientId)
    }

    /// StartOAuthSignIn: opens the browser on the provider's sign-in and returns at once; a thread waits for the answer,
    /// exchanges the code and keeps the refresh token. `state(draft)` reads Waiting, then Done or Refused. An AADSTS50194
    /// refusal (a single-tenant client ID at the default authority) is retried once at `authorities`' fallback.
    pub fn start(&self, draft: &str) -> Result<(), CoreError> {
        self.start_then(draft, |_| {})
    }

    /// `start`, and `then` runs once on the sign-in's thread with its final state (Done or Refused) after it is set; not when the
    /// browser would not open (the call's own error says so). The engine resumes an existing account's sync there (A208).
    pub fn start_then<F>(&self, draft: &str, then: F) -> Result<(), CoreError>
    where
        F: FnOnce(&OAuthSignInState) + Send + 'static,
    {
        let a = self.attempt(draft)?;
        take_pending(&self.pending, &a.draft);   // a sign-in started in the app before is replaced by this one
        let e = self.first_authority(a.provider);
        let opened = a.open(&e)?;
        std::thread::spawn(move || a.finish(e, opened, false, then));
        Ok(())
    }

    /// The phone's sign-in (A208): as `start`, but the authorize URL returns to the app's own address `redirect_uri`
    /// (`contracts::OAUTH_APP_REDIRECT_URI`). No loopback is bound and no browser is opened here: the app opens the returned
    /// URL (also `state(draft)`'s Waiting) in its own sign-in sheet and hands the answer to `finish_in_app`.
    pub fn start_in_app(&self, draft: &str, redirect_uri: &str) -> Result<String, CoreError> {
        let a = self.attempt(draft)?;
        let e = self.first_authority(a.provider);
        a.open_in_app(&e, redirect_uri, false)
    }

    /// The answer of a sign-in started in the app: `callback_url` is the whole URL the sheet came back with; empty when the
    /// person closed the sheet. Refused in words, with nothing kept, when no sign-in of `draft` waits for an answer (none was
    /// started, or its one answer was already used), when the URL is not the app's address, when its state is not this
    /// sign-in's, or when the provider refused. A code is exchanged and the refresh token kept as the loopback's is
    /// (`Attempt::exchange`), on a thread: `state(draft)` reads Waiting, then Done or Refused.
    pub fn finish_in_app(&self, draft: &str, callback_url: &str) -> Result<(), CoreError> {
        self.finish_in_app_then(draft, callback_url, |_| {})
    }

    /// `finish_in_app`, and `then` runs once on the exchange's thread with the sign-in's final state (Done or Refused) after it is
    /// set; not when the answer is refused before the exchange (the call's own error says so), and not when a single-tenant
    /// fallback opens a new page instead (that page's answer is a new FinishOAuthSignIn). The engine resumes the account's sync there.
    pub fn finish_in_app_then<F>(&self, draft: &str, callback_url: &str, then: F) -> Result<(), CoreError>
    where
        F: FnOnce(&OAuthSignInState) + Send + 'static,
    {
        let draft = contracts::oauth_account_draft_id(draft.to_string())?;
        let refuse = |words: &str| CoreError::Invalid { field: "callback_url".into(), reason_words: words.to_string() };
        // one use: the sign-in is taken out before its answer is read, so a second use of the same answer finds nothing
        let Some(p) = take_pending(&self.pending, &draft) else {
            return Err(refuse("no sign-in of this address is waiting for an answer, so this answer was not used"));
        };
        let provider = match self.lock().get(&draft) { Some(e) => e.provider, None => return Err(refuse("no sign-in of this address is waiting for an answer, so this answer was not used")) };
        let a = self.attempt_with(draft, provider, p.client.clone());
        let refused = |words: String| { a.set(OAuthSignInState::Refused { words: words.clone() }, &p.authority); Err(refuse(&words)) };
        let url = callback_url.trim();
        if url.is_empty() { return refused("the sign-in sheet was closed before the sign-in finished; nothing was saved".into()); }
        if url.split_once('?').map(|(base, _)| base).unwrap_or(url) != p.redirect {
            return refused("the answer did not come back to this app's sign-in address, so it was not used".into());
        }
        let q = query(url);
        let get = |k: &str| q.iter().find(|(n, _)| n == k).map(|(_, v)| v.clone());
        if get("state").as_deref() != Some(p.state.as_str()) {
            return refused("the answer did not carry this sign-in's state, so it was not used".into());
        }
        if let Some(err) = get("error") {
            return refused(format!("the provider refused the sign-in: {}", get("error_description").unwrap_or(err)));
        }
        let Some(code) = get("code") else { return refused("the answer carried no code, so the sign-in did not finish".into()) };
        std::thread::spawn(move || a.finish_in_app(p, code, then));
        Ok(())
    }

    /// One sign-in of `draft` as its thread needs it: refused with no client ID set (the words `start` always had).
    fn attempt(&self, draft: &str) -> Result<Attempt, CoreError> {
        let draft = contracts::oauth_account_draft_id(draft.to_string())?;
        let provider = match self.lock().get(&draft) {
            Some(e) if !matches!(e.state, OAuthSignInState::NeedsClientId) => e.provider,
            _ => return Err(CoreError::Invalid { field: "client_id".into(), reason_words: "paste the client ID of the app you registered first".into() }),
        };
        let client = self.read_named(&client_secret_name(&draft))?;
        Ok(self.attempt_with(draft, provider, client))
    }

    fn attempt_with(&self, draft: String, provider: OAuthProvider, client: String) -> Attempt {
        Attempt {
            entries: self.entries.clone(), refs: self.refs.clone(), endpoint: self.endpoint.clone(), store: self.store.clone(), browser: self.browser.clone(),
            clock: self.clock.clone(), timeout: self.timeout, authorities: self.authorities.clone(), pending: self.pending.clone(), provider, draft, client,
        }
    }

    fn first_authority(&self, provider: OAuthProvider) -> OAuthAuthority {
        match &self.authorities { Some(a) => a.first(provider), None => (self.endpoints)(provider) }
    }

    /// The authority the last sign-in of `draft` used (its token URL refreshes the access token).
    pub fn authority_of(&self, draft: &str) -> Option<OAuthAuthority> {
        let draft = contracts::oauth_account_draft_id(draft.to_string()).ok()?;
        self.lock().get(&draft).and_then(|e| e.authority.clone())
    }

    /// The provider `draft` signs in with (None before its client ID is set).
    pub fn provider_of(&self, draft: &str) -> Option<OAuthProvider> {
        let draft = contracts::oauth_account_draft_id(draft.to_string()).ok()?;
        self.lock().get(&draft).map(|e| e.provider)
    }

    /// The client ID set for `draft`, read back from the Keychain.
    pub fn client_id_of(&self, draft: &str) -> Result<String, CoreError> {
        let draft = contracts::oauth_account_draft_id(draft.to_string())?;
        self.read_named(&client_secret_name(&draft))
    }

    fn read_named(&self, name: &str) -> Result<String, CoreError> {
        let reference = self.reference_of(name)?;
        Ok(String::from_utf8_lossy(self.read.execute(&reference)?.expose()).into_owned())
    }

    /// The Keychain reference of an item this sign-in wrote (the client ID, or the refresh token once Done).
    pub fn reference_of(&self, name: &str) -> Result<contracts::KeychainRef, CoreError> {
        self.refs.lock().unwrap_or_else(|e| e.into_inner()).get(name).cloned()
            .ok_or_else(|| CoreError::NotFound { kind: "sign-in item".into(), id: name.into() })
    }
}

/// One sign-in being run: what its thread needs, cloned out of `SignIns`.
struct Attempt {
    entries: Arc<Mutex<HashMap<String, Entry>>>,
    refs: Arc<Mutex<HashMap<String, KeychainRef>>>,
    endpoint: Arc<dyn TokenEndpoint>,
    store: Arc<dyn StoreSecret>,
    browser: Arc<dyn OpenBrowser>,
    clock: Arc<dyn Clock>,
    timeout: Duration,
    authorities: Option<Arc<dyn Authorities>>,
    pending: PendingBook,
    provider: OAuthProvider,
    draft: String,
    client: String,
}

/// An opened sign-in page: the loopback that waits for its answer, its PKCE pair and its state.
struct Opened { lb: Loopback, pkce: Pkce, state: String }

impl Attempt {
    fn set(&self, state: OAuthSignInState, e: &OAuthAuthority) {
        self.entries.lock().unwrap_or_else(|e| e.into_inner()).insert(self.draft.clone(), Entry { provider: self.provider, state, authority: Some(e.clone()) });
    }

    /// Keeps the authority beside the client ID (a later launch refreshes there without asking again), listens on the
    /// loopback, reads Waiting and opens the browser. A browser that will not open: Refused, and an `oauth.browser` error.
    fn open(&self, e: &OAuthAuthority) -> Result<Opened, CoreError> {
        let r = self.store.execute(SecretKind::AccountCredential, &authority_secret_name(&self.draft), &Secret::new(e.token_url.clone().into_bytes()))?;
        self.refs.lock().unwrap_or_else(|e| e.into_inner()).insert(authority_secret_name(&self.draft), r);
        let pkce = Pkce::new()?;
        let state = random_url_safe(16)?;
        let lb = Loopback::bind().map_err(|err| CoreError::Unexpected { reason_words: format!("the sign-in could not listen on this Mac: {err}") })?;
        let url = authorize_url(self.provider, e, &self.client, &lb.redirect_uri, &state, &pkce.challenge, &self.draft);
        self.set(OAuthSignInState::Waiting { authorize_url: url.clone() }, e);
        if let Err(err) = self.browser.open(&url) {
            let words = format!("the browser could not open the sign-in: {err}");
            self.set(OAuthSignInState::Refused { words: words.clone() }, e);
            return Err(CoreError::Action { failure: ActionFailed { account_name: self.draft.clone(), reason_words: words, retryable: true, code: Some(BROWSER_CODE.into()) } });
        }
        Ok(Opened { lb, pkce, state })
    }

    /// The code for tokens, and the refresh token into the Keychain: the one exchange and storage of both ways back (the
    /// loopback's `finish` and the app's `finish_in_app`).
    fn exchange(&self, e: &OAuthAuthority, code: &str, redirect_uri: &str, verifier: &str) -> OAuthSignInState {
        match exchange_code(self.endpoint.as_ref(), &e.token_url, &self.client, code, redirect_uri, verifier, self.clock.now_ms()) {
            Err(err) => OAuthSignInState::Refused { words: err.to_string() },
            Ok(t) => match t.refresh_token {
                None => OAuthSignInState::Refused { words: "the sign-in server sent no refresh token, so the account could not stay signed in".into() },
                Some(r) => match self.store.execute(SecretKind::AccountCredential, &refresh_secret_name(&self.draft), &Secret::new(r.into_bytes())) {
                    Ok(reference) => { self.refs.lock().unwrap_or_else(|e| e.into_inner()).insert(refresh_secret_name(&self.draft), reference); OAuthSignInState::Done }
                    Err(err) => OAuthSignInState::Refused { words: format!("the sign-in worked but the Keychain refused to keep it: {err}") },
                },
            },
        }
    }

    /// Keeps the authority (as `open` does), makes the PKCE pair and the state, keeps them as the app's one pending answer,
    /// and reads Waiting on an authorize URL that returns to `redirect`. Opens nothing.
    fn open_in_app(&self, e: &OAuthAuthority, redirect: &str, retried: bool) -> Result<String, CoreError> {
        let r = self.store.execute(SecretKind::AccountCredential, &authority_secret_name(&self.draft), &Secret::new(e.token_url.clone().into_bytes()))?;
        self.refs.lock().unwrap_or_else(|e| e.into_inner()).insert(authority_secret_name(&self.draft), r);
        let pkce = Pkce::new()?;
        let state = random_url_safe(16)?;
        let url = authorize_url(self.provider, e, &self.client, redirect, &state, &pkce.challenge, &self.draft);
        let p = Pending { pkce, state, redirect: redirect.to_string(), authority: e.clone(), client: self.client.clone(), retried };
        self.pending.lock().unwrap_or_else(|e| e.into_inner()).insert(self.draft.clone(), p);
        self.set(OAuthSignInState::Waiting { authorize_url: url.clone() }, e);
        Ok(url)
    }

    /// The app's answer carried a code: the same exchange and storage as the loopback's; on AADSTS50194, once, a new sign-in
    /// at the fallback authority (Waiting on a new URL, which the app opens in its sheet again).
    fn finish_in_app<F: FnOnce(&OAuthSignInState)>(self, p: Pending, code: String, then: F) {
        let done = self.exchange(&p.authority, &code, &p.redirect, &p.pkce.verifier);
        let single_tenant = matches!(&done, OAuthSignInState::Refused { words } if words.contains(SINGLE_TENANT_REFUSAL));
        let end = if let (true, false, Some(auth)) = (single_tenant, p.retried, self.authorities.clone()) {
            match auth.fallback(self.provider, &self.draft) {
                Ok(next) => match self.open_in_app(&next, &p.redirect, true) {
                    Ok(_) => return,   // Waiting on the fallback's page: its own answer ends the sign-in
                    Err(err) => OAuthSignInState::Refused { words: err.to_string() },
                },
                Err(err) => OAuthSignInState::Refused { words: err.to_string() },
            }
        } else {
            done
        };
        self.set(end.clone(), &p.authority);
        then(&end);
    }

    /// Waits for the browser's answer, exchanges the code and keeps the refresh token; on AADSTS50194, once, the same at
    /// the fallback authority.
    fn finish<F: FnOnce(&OAuthSignInState)>(self, e: OAuthAuthority, o: Opened, retried: bool, then: F) {
        let done = match o.lb.wait(&o.state, self.timeout) {
            LoopbackAnswer::Refused(words) => OAuthSignInState::Refused { words },
            LoopbackAnswer::Code(code) => self.exchange(&e, &code, &o.lb.redirect_uri, &o.pkce.verifier),
        };
        let single_tenant = matches!(&done, OAuthSignInState::Refused { words } if words.contains(SINGLE_TENANT_REFUSAL));
        if let (true, false, Some(auth)) = (single_tenant, retried, self.authorities.clone()) {
            match auth.fallback(self.provider, &self.draft) {
                Ok(next) => match self.open(&next) {
                    Ok(opened) => return self.finish(next, opened, true, then),
                    Err(_) => return,   // `open` has set Refused with the browser's words
                },
                Err(err) => {
                    let end = OAuthSignInState::Refused { words: err.to_string() };
                    self.set(end.clone(), &e);
                    return then(&end);
                }
            }
        }
        self.set(done.clone(), &e);
        then(&done);
    }
}

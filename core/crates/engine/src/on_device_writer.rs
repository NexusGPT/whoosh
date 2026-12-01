//! UNIT LM1 S2 (the lead's order of 29 Nov 2026): the model the shell hands the engine for the Writer's ON-DEMAND jobs, the iPhone's own
//! (Apple Intelligence first, else the downloaded model), through the contract's `LocalModel`. Nothing leaves the device.
//! - Asked ONLY by the two jobs the owner asks for by hand, the draft on demand and its change (replies_work `Shared::model_on_demand`), and
//!   only when the Writer's own choice refuses with `ai_no_model` (no Writer, a provider this version cannot use such as "local", no model, no
//!   key). A connected provider always writes; a provider that FAILS is never replaced by this one. Every background job (the arrival pass, the
//!   voice analysis, the thread summary, the try of the Settings) keeps today's refusal, so the device's model never loads unasked.
//! - Each call is cut to the device's window: the system text and the prompt joined, then at most (ON_DEVICE_CONTEXT_TOKENS - the call's answer
//!   ceiling) x ON_DEVICE_CHARS_PER_TOKEN_FLOOR characters; the reply's shares are sized to REPLY_HANDED_PROMPT_CHARS first (`prompt_chars`).
//! - The index hold for the answer's time is step S3's (the lead's order: not in this step).
use std::sync::{Arc, Mutex, OnceLock};

use contracts::constants::{ON_DEVICE_CHARS_PER_TOKEN_FLOOR, ON_DEVICE_CONTEXT_TOKENS};
use contracts::{CoreError, LocalModel};

use crate::ai_settings::AI_NO_MODEL_CODE;
use crate::replies_work::limits::{REPLY_DRAFT_OUTPUT_TOKENS, REPLY_HANDED_PROMPT_CHARS, REPLY_SHORT_OUTPUT_TOKENS, REPLY_VOICE_OUTPUT_TOKENS};
use crate::replies_work::model::{CallKind, ModelCall, TextModel};

fn slot() -> &'static Mutex<Option<Arc<dyn LocalModel>>> {
    static S: OnceLock<Mutex<Option<Arc<dyn LocalModel>>>> = OnceLock::new();
    S.get_or_init(|| Mutex::new(None))
}

/// The shell: the model that writes on this device when the Writer has no connected provider (Some: one can answer now; None: none can).
/// Generated Swift name: `setWriterLocalModel(model:)`.
#[uniffi::export]
pub fn set_writer_local_model(model: Option<Arc<dyn LocalModel>>) {
    *slot().lock().unwrap_or_else(|e| e.into_inner()) = model;
}

/// The handed model as the reply engine calls it, or None when the shell handed none.
pub(crate) fn handed() -> Option<Arc<dyn TextModel>> {
    slot().lock().unwrap_or_else(|e| e.into_inner()).clone().map(|model| Arc::new(HandedLocalModel { model }) as Arc<dyn TextModel>)
}

/// The Writer's choice, or the handed model when that choice refused for want of a model (code `ai_no_model`); any other answer unchanged.
pub(crate) fn or_handed(choice: Result<Arc<dyn TextModel>, CoreError>) -> Result<Arc<dyn TextModel>, CoreError> {
    match choice {
        Err(e) if is_no_model(&e) => handed().ok_or(e),
        other => other,
    }
}

fn is_no_model(e: &CoreError) -> bool { matches!(e, CoreError::Action { failure } if failure.code.as_deref() == Some(AI_NO_MODEL_CODE)) }

/// The answer's ceiling of each kind of call (the reply engine's own, adapters/provider.rs `output_tokens`).
fn ceiling(kind: CallKind) -> u32 {
    match kind { CallKind::Draft => REPLY_DRAFT_OUTPUT_TOKENS, CallKind::Voice => REPLY_VOICE_OUTPUT_TOKENS, CallKind::Decide | CallKind::Questions | CallKind::Judge => REPLY_SHORT_OUTPUT_TOKENS }
}

/// The characters one call may hand the device's model with an answer of `max` tokens.
pub(crate) fn window_chars(max: u32) -> usize {
    ((ON_DEVICE_CONTEXT_TOKENS.saturating_sub(max as u64)) as f64 * ON_DEVICE_CHARS_PER_TOKEN_FLOOR).floor() as usize
}

struct HandedLocalModel { model: Arc<dyn LocalModel> }

impl TextModel for HandedLocalModel {
    fn execute(&self, call: &ModelCall) -> Result<String, CoreError> {
        let max = ceiling(call.kind);
        let joined = match &call.system { Some(s) if !s.is_empty() => format!("{s}\n\n{}", call.prompt), _ => call.prompt.clone() };
        let text: String = joined.chars().take(window_chars(max)).collect();
        self.model.generate(text, max)
    }
    fn prompt_chars(&self) -> usize { REPLY_HANDED_PROMPT_CHARS }
}

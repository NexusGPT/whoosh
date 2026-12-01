//! Unit S2 (the lead's ruling, 24 Nov 2026): the store names each slow operation, so the owner's own core.log says which
//! operation makes an act wait, and whether it waited (for the reader's lock, or behind the writer's earlier jobs) or ran long.
//!
//! - Timed (S2.1): every `Store::read` (the wait for the reader lock, the run of its closure) and every job handed to the writer
//!   thread (from hand-in to its start, its run). Nothing else changes: each returns what it returned before.
//! - Named by its call site (S2.2): `#[track_caller]` on `read`, `write` and `submit`, `Location::caller()`, file name and line.
//! - Slow (S2.3) when `wait_ms + run_ms >= OPERATION_MS`.
//! - The store writes no file (S2.4): ONE hook, set once on the opened store, receives a slow operation as numbers and static
//!   text; with no hook a slow operation is dropped, nothing is kept.
//! - At most SLOW_LINES_PER_MINUTE hook calls a minute (S2.6); the rest are counted and named by the next minute's first.
//! - Cost (S2.7): the fast path is `check`, integer arithmetic and one comparison; the hook, the limiter and the text are touched
//!   only past the budget (`slow`, `report`).
use contracts::constants::{OPERATION_MS, SLOW_LINES_PER_MINUTE};
use std::panic::Location;
use std::sync::{Mutex, OnceLock};
use std::time::{Duration, Instant};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SlowKind {
    /// A read on the reader every thread but the main one uses (unit S4.1); the word unit S2 gave every read.
    Read,
    /// Unit S4.1: a read on the reader only the main thread uses, so the owner's core.log says which reads made the screen wait.
    ReadMain,
    Write,
}

impl SlowKind {
    pub fn as_str(self) -> &'static str {
        match self {
            SlowKind::Read => "read",
            SlowKind::ReadMain => "read-main",
            SlowKind::Write => "write",
        }
    }
}

/// One slow operation, as the hook receives it: numbers and static text only (no SQL, no parameter, no id, no text of a mail).
#[derive(Clone, Copy, Debug)]
pub struct SlowOp {
    pub kind: SlowKind,
    /// The call site of `Store::read`, `Store::write` or the store's own `submit`.
    pub at: &'static Location<'static>,
    pub wait_ms: u64,
    pub run_ms: u64,
    /// Unit S5.1: the CALLING thread was the process's main thread (`pthread_main_np` on Apple targets; elsewhere false). For a write
    /// it is the thread that handed the job in, read before the hand-over.
    pub main: bool,
    /// Slow operations past the limit in the minutes before this one, not handed to the hook; 0 when none.
    pub suppressed: u64,
}

impl SlowOp {
    /// The last path component of the call site's file.
    pub fn file_name(&self) -> &str {
        let file = self.at.file();
        file.rsplit(['/', '\\']).next().unwrap_or(file)
    }

    /// The line, exactly (ruling S2.5; `read-main` added by unit S4.1; `main` by unit S5.1): `slow: kind=<read|read-main|write>
    /// at=<file>:<line> wait_ms=<integer> run_ms=<integer> main=<0|1>`.
    pub fn text(&self) -> String {
        format!(
            "slow: kind={} at={}:{} wait_ms={} run_ms={} main={}",
            self.kind.as_str(),
            self.file_name(),
            self.at.line(),
            self.wait_ms,
            self.run_ms,
            self.main as u8
        )
    }

    /// `slow: suppressed=<n>`, the line that goes before this one's when operations were suppressed (ruling S2.6).
    pub fn suppressed_text(&self) -> Option<String> {
        (self.suppressed > 0).then(|| format!("slow: suppressed={}", self.suppressed))
    }
}

/// What the opener of the store gives to hear of slow operations (the engine writes core.log with it).
pub type SlowHook = Box<dyn Fn(&SlowOp) + Send + Sync>;

/// The hook, the limiter and the minute clock, shared by the readers and the writer thread.
pub struct Slow {
    hook: OnceLock<SlowHook>,
    limiter: Mutex<Limiter>,
    born: Instant,
}

#[derive(Default)]
struct Limiter {
    minute: u64,
    used: u64,
    suppressed: u64,
}

impl Limiter {
    /// `Some(suppressed count to name)` when this slow operation may reach the hook, `None` when it is only counted.
    fn admit(&mut self, minute: u64) -> Option<u64> {
        let mut carried = 0;
        if minute != self.minute {
            self.minute = minute;
            self.used = 0;
            carried = std::mem::take(&mut self.suppressed);
        }
        if self.used >= SLOW_LINES_PER_MINUTE {
            self.suppressed += 1;
            return None;
        }
        self.used += 1;
        Some(carried)
    }
}

impl Default for Slow {
    fn default() -> Slow {
        Slow::new()
    }
}

impl Slow {
    pub fn new() -> Slow {
        Slow {
            hook: OnceLock::new(),
            limiter: Mutex::new(Limiter::default()),
            born: Instant::now(),
        }
    }

    /// Sets the hook; `false` (and the first hook kept) when one was set before.
    pub fn set(&self, hook: SlowHook) -> bool {
        self.hook.set(hook).is_ok()
    }

    /// The fast path, after the operation's own clock reads: two conversions, one addition, one comparison.
    #[inline]
    pub fn check(
        &self,
        kind: SlowKind,
        at: &'static Location<'static>,
        wait: Duration,
        run: Duration,
        main: bool,
    ) {
        let wait_ms = wait.as_millis() as u64;
        let run_ms = run.as_millis() as u64;
        if wait_ms.saturating_add(run_ms) < OPERATION_MS {
            return;
        }
        self.slow(kind, at, wait_ms, run_ms, main);
    }

    #[cold]
    #[inline(never)]
    fn slow(&self, kind: SlowKind, at: &'static Location<'static>, wait_ms: u64, run_ms: u64, main: bool) {
        if self.hook.get().is_none() {
            return;
        }
        let minute = self.born.elapsed().as_secs() / 60;
        self.report(kind, at, wait_ms, run_ms, main, minute);
    }

    /// A slow operation in the given minute (counted from the store's open): through the limiter to the hook. The minute is an
    /// input so a test can cross a minute without waiting one.
    pub fn report(
        &self,
        kind: SlowKind,
        at: &'static Location<'static>,
        wait_ms: u64,
        run_ms: u64,
        main: bool,
        minute: u64,
    ) {
        let Some(hook) = self.hook.get() else { return };
        let admitted = self
            .limiter
            .lock()
            .unwrap_or_else(|e| e.into_inner())
            .admit(minute);
        if let Some(suppressed) = admitted {
            hook(&SlowOp {
                kind,
                at,
                wait_ms,
                run_ms,
                main,
                suppressed,
            });
        }
    }
}

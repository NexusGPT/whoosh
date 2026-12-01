//! detect-ios E1: the DnsPort that asks the system's own resolver, for the iPhone (the phone's core.log, 24 Nov 06:09:
//! `net: resolver=failed part=resolv-conf`: hickory finds neither the system's configuration nor /etc/resolv.conf there).
//! The platform DNS service, dns_sd: `DNSServiceQueryRecord` (iPhoneOS SDK `usr/include/dns_sd.h:2058`), answered through
//! the service's socket (`DNSServiceRefSockFD`, `DNSServiceProcessResult`). The functions are in libSystem
//! (`usr/lib/libSystem.B.tbd` re-exports `/usr/lib/system/libsystem_dnssd.dylib`, which lists `_DNSServiceQueryRecord`), which
//! every Apple program links already: no link line, no crate. The device's own DNS answers (its network, its VPN, its private
//! DNS), never a name server typed here. Built on every Apple target, so the Mac's tests cover the parsing and the wait; only the
//! iPhone asks it (platform_dns.rs).
//!
//! Each query is bounded by PROBE_TIMEOUT_MS (docs/CONSTANTS.md, 3000 ms; the ledger is not this lane's file, so no row of its
//! own): a poll on the service's socket with a deadline, and kDNSServiceFlagsTimeout asks the service to end the query too.
//! Detection runs off the screen's path (the sheet waits on progress events), so the bound is the step's, not the screen's.
use std::ffi::{c_char, c_int, c_short, c_uint, c_void, CString};
use std::time::{Duration, Instant};

use crate::consts::PROBE_TIMEOUT_MS;
use crate::ports::{DnsAnswer, DnsPort, DnsQuery, MxRecord, NetError, SrvRecord};

/// kDNSServiceErr_NoSuchName (dns_sd.h:770): the name does not exist.
pub const NO_SUCH_NAME: i32 = -65538;
/// kDNSServiceErr_NoSuchRecord (dns_sd.h:785): the name exists, with no record of the asked type.
pub const NO_SUCH_RECORD: i32 = -65554;
/// kDNSServiceErr_Timeout (dns_sd.h:799).
pub const SERVICE_TIMEOUT: i32 = -65568;

const FLAG_MORE_COMING: u32 = 0x1; // kDNSServiceFlagsMoreComing, dns_sd.h:243
const FLAG_ADD: u32 = 0x2; // kDNSServiceFlagsAdd, :277
const FLAG_RETURN_INTERMEDIATES: u32 = 0x1000; // :331, so a negative answer comes back (NoSuchRecord) instead of silence
const FLAG_TIMEOUT: u32 = 0x10000; // :446
const CLASS_IN: u16 = 1; // :675
const TYPE_SOA: u16 = 6; // :685
const TYPE_MX: u16 = 15; // :694
const TYPE_SRV: u16 = 33; // :712
const POLLIN: c_short = 0x0001; // sys/poll.h:68

type ServiceRef = *mut c_void; // typedef struct _DNSServiceRef_t *DNSServiceRef (dns_sd.h:193)
/// DNSServiceQueryRecordReply (dns_sd.h:1990-2003).
type QueryReply = extern "C" fn(ServiceRef, u32, u32, i32, *const c_char, u16, u16, u16, *const c_void, u32, *mut c_void);

#[repr(C)]
struct PollFd { fd: c_int, events: c_short, revents: c_short } // sys/poll.h:96

extern "C" {
    fn DNSServiceQueryRecord(sd_ref: *mut ServiceRef, flags: u32, interface_index: u32, fullname: *const c_char, rrtype: u16, rrclass: u16, callback: QueryReply, context: *mut c_void) -> i32;
    fn DNSServiceRefSockFD(sd_ref: ServiceRef) -> c_int;
    fn DNSServiceProcessResult(sd_ref: ServiceRef) -> i32;
    fn DNSServiceRefDeallocate(sd_ref: ServiceRef);
    fn DNSServiceCreateConnection(sd_ref: *mut ServiceRef) -> i32;
    fn poll(fds: *mut PollFd, nfds: c_uint, timeout: c_int) -> c_int; // sys/poll.h:113 (nfds_t is unsigned int, :102)
}

/// What one query collected: each answer's record type and its RDATA (wire format), and the error the service named, if any.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Collected {
    pub records: Vec<(u16, Vec<u8>)>,
    pub error: Option<i32>,
}

/// A name in wire form (length-prefixed labels, a zero at the end) and the bytes it used. A compression pointer is refused:
/// the service hands one record's RDATA, with no message around it to point into.
fn read_name(b: &[u8]) -> Option<(String, usize)> {
    let mut labels = Vec::new();
    let mut i = 0;
    loop {
        let len = *b.get(i)? as usize;
        i += 1;
        if len == 0 { break; }
        if len & 0xC0 != 0 { return None; }
        labels.push(String::from_utf8_lossy(b.get(i..i + len)?).into_owned());
        i += len;
    }
    Some((if labels.is_empty() { ".".into() } else { format!("{}.", labels.join(".")) }, i))
}

/// The whole of `bytes` read as one name, with its closing dot (as the Mac's resolver writes names).
pub fn name_from_wire(bytes: &[u8]) -> Option<String> { read_name(bytes).and_then(|(n, used)| (used == bytes.len()).then_some(n)) }

fn be16(b: &[u8], at: usize) -> Option<u16> { Some(u16::from_be_bytes([*b.get(at)?, *b.get(at + 1)?])) }

/// SRV RDATA (RFC 2782): priority, weight, port, target.
pub fn parse_srv(rdata: &[u8]) -> Option<SrvRecord> {
    let (priority, weight, port) = (be16(rdata, 0)?, be16(rdata, 2)?, be16(rdata, 4)?);
    let target = name_from_wire(rdata.get(6..)?)?;
    Some(SrvRecord { priority, weight, port, target })
}

/// MX RDATA (RFC 1035 3.3.9): preference, exchange.
pub fn parse_mx(rdata: &[u8]) -> Option<MxRecord> {
    let preference = be16(rdata, 0)?;
    Some(MxRecord { preference, exchange: name_from_wire(rdata.get(2..)?)? })
}

/// A service error as the port's error: its number only (it never holds the name asked).
fn service_error(code: i32) -> NetError {
    if code == SERVICE_TIMEOUT { NetError::Timeout } else { NetError::Other(format!("the system DNS service answered {code}")) }
}

/// The port's answer from what the service sent. No such name or no such record is an empty answer (as the Mac's resolver
/// answers them); for `Exists`, only no such name says the domain does not exist.
pub fn answer_for(query: &DnsQuery, got: &Collected) -> Result<DnsAnswer, NetError> {
    if got.records.is_empty() {
        if let Some(e) = got.error {
            if e != NO_SUCH_NAME && e != NO_SUCH_RECORD { return Err(service_error(e)); }
        }
    }
    let of = |t: u16| got.records.iter().filter(move |(rt, _)| *rt == t).map(|(_, d)| d.as_slice());
    Ok(match query {
        DnsQuery::Srv(_) => DnsAnswer::Srv(of(TYPE_SRV).filter_map(parse_srv).collect()),
        DnsQuery::Mx(_) => DnsAnswer::Mx(of(TYPE_MX).filter_map(parse_mx).collect()),
        DnsQuery::Exists(_) => DnsAnswer::Exists(!got.records.is_empty() || got.error != Some(NO_SUCH_NAME)),
    })
}

/// Waits for `fd` to be readable and runs `step` each time it is, until `step` says the answer is whole (true) or `deadline`
/// passes (NetError::Timeout). Never waits past the deadline.
pub fn wait_readable(fd: i32, deadline: Instant, mut step: impl FnMut() -> Result<bool, NetError>) -> Result<(), NetError> {
    loop {
        let left = deadline.saturating_duration_since(Instant::now());
        if left.is_zero() { return Err(NetError::Timeout); }
        let ms = left.as_millis().clamp(1, c_int::MAX as u128) as c_int;
        let mut p = PollFd { fd, events: POLLIN, revents: 0 };
        // SAFETY: one valid pollfd, nfds 1
        let n = unsafe { poll(&mut p, 1, ms) };
        if n < 0 {
            let e = std::io::Error::last_os_error();
            if e.kind() == std::io::ErrorKind::Interrupted { continue; }
            return Err(NetError::Other(format!("waiting for the system DNS service failed: {e}")));
        }
        if n == 0 { return Err(NetError::Timeout); }
        if step()? { return Ok(()); }
    }
}

/// The resolver line of the start-up report on the iPhone.
pub fn service_words(r: Result<(), i32>) -> String {
    match r { Ok(()) => "net: resolver=ok part=system-service".into(), Err(code) => format!("net: resolver=failed part=system-service code={code}") }
}

/// Opens and closes one connection to the system's DNS service (a local connection to the device's own daemon; nothing is asked).
pub fn service_check() -> Result<(), i32> {
    let mut sd: ServiceRef = std::ptr::null_mut();
    // SAFETY: sd is written by the service on success and deallocated once
    let e = unsafe { DNSServiceCreateConnection(&mut sd) };
    if e != 0 { return Err(e); }
    unsafe { DNSServiceRefDeallocate(sd) };
    Ok(())
}

struct Collecting {
    got: Collected,
    more: bool,
}

extern "C" fn on_answer(_sd: ServiceRef, flags: u32, _iface: u32, error: i32, _name: *const c_char, rrtype: u16, _class: u16, rdlen: u16, rdata: *const c_void, _ttl: u32, context: *mut c_void) {
    if context.is_null() { return; }
    // SAFETY: context is the Box<Collecting> of the query that is being processed on this thread (Query below)
    let state = unsafe { &mut *(context as *mut Collecting) };
    if error != 0 {
        state.got.error = Some(error);
    } else if flags & FLAG_ADD != 0 && !rdata.is_null() {
        // SAFETY: the service hands rdlen bytes at rdata for the length of this call
        let bytes = unsafe { std::slice::from_raw_parts(rdata as *const u8, rdlen as usize) };
        state.got.records.push((rrtype, bytes.to_vec()));
    }
    state.more = flags & FLAG_MORE_COMING != 0;
}

/// One query in flight: its service reference and its answers' box. Drop ends the query first, then frees the box, so the
/// callback never writes into freed memory.
struct Query {
    sd: ServiceRef,
    state: *mut Collecting,
}

impl Drop for Query {
    fn drop(&mut self) {
        // SAFETY: sd came from DNSServiceQueryRecord and is deallocated once; state came from Box::into_raw
        unsafe {
            if !self.sd.is_null() { DNSServiceRefDeallocate(self.sd); }
            drop(Box::from_raw(self.state));
        }
    }
}

fn ask(name: &str, rrtype: u16) -> Result<Collected, NetError> {
    let cname = CString::new(name).map_err(|_| NetError::Other("a name with a NUL byte".into()))?;
    let mut q = Query { sd: std::ptr::null_mut(), state: Box::into_raw(Box::new(Collecting { got: Collected::default(), more: false })) };
    // SAFETY: q.sd is written on success; the context outlives the query (Query's Drop order)
    let e = unsafe { DNSServiceQueryRecord(&mut q.sd, FLAG_RETURN_INTERMEDIATES | FLAG_TIMEOUT, 0, cname.as_ptr(), rrtype, CLASS_IN, on_answer, q.state as *mut c_void) };
    if e != 0 { q.sd = std::ptr::null_mut(); return Err(service_error(e)); }
    let fd = unsafe { DNSServiceRefSockFD(q.sd) };
    if fd < 0 { return Err(NetError::Other("the system DNS service gave no socket".into())); }
    let (sd, state) = (q.sd, q.state as *const Collecting);
    wait_readable(fd, Instant::now() + Duration::from_millis(PROBE_TIMEOUT_MS), || {
        // SAFETY: sd is live until q drops; the callback runs inside this call, on this thread
        let e = unsafe { DNSServiceProcessResult(sd) };
        if e != 0 { return Err(service_error(e)); }
        // SAFETY: read after the callback returned; nothing else writes it
        let s = unsafe { &*state };
        Ok(!s.more && (s.got.error.is_some() || s.got.records.iter().any(|(t, _)| *t == rrtype)))
    })?;
    // SAFETY: as above; q still owns the box
    Ok(unsafe { (*q.state).got.clone() })
}

/// The system's own resolver. Nothing to start: each query opens its own reference to the service and closes it.
pub struct SystemDns;

impl SystemDns {
    pub fn new() -> Result<Self, String> { Ok(Self) }
}

// SAFETY of Send/Sync: SystemDns holds nothing; each query's pointers live on the calling thread only.

impl DnsPort for SystemDns {
    fn execute(&self, query: &DnsQuery) -> Result<DnsAnswer, NetError> {
        let (DnsQuery::Srv(name) | DnsQuery::Mx(name) | DnsQuery::Exists(name)) = query;
        netguard::outbound_allowed(name).map_err(|_| NetError::Refused)?; // as HickoryDns: a DNS query is traffic too
        let rrtype = match query { DnsQuery::Srv(_) => TYPE_SRV, DnsQuery::Mx(_) => TYPE_MX, DnsQuery::Exists(_) => TYPE_SOA };
        answer_for(query, &ask(name, rrtype)?)
    }
}

//! Local synthetic two-endpoint lab. No network, no production protocol.
//! The serialized pair contains PRIVATE session state; only store in encrypted vault.
use jni::{objects::{JByteArray, JObject}, sys::jbyteArray, JNIEnv};
use serde::{Deserialize, Serialize};
use std::{panic::{catch_unwind, AssertUnwindSafe}, ptr};
use vodozemac::olm::{Account, OlmMessage, Session, SessionConfig, SessionPickle};
use zeroize::Zeroizing;

const MAX_STATE: usize = 1_048_576;
const VERSION: u32 = 1;
const MAX_ROUNDS: u32 = 1000;
const HELLO: &[u8] = "مرحباً من حوار — synthetic hello".as_bytes();
const REPLY: &[u8] = b"HIWAR synthetic reply";
type LabResult<T> = Result<T, &'static str>;

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct SavedPair {
    version: u32,
    rounds: u32,
    alice: SessionPickle,
    bob: SessionPickle,
}

fn transfer(sender: &mut Session, receiver: &mut Session, text: &[u8]) -> LabResult<()> {
    let message = sender.encrypt(text).map_err(|_| "encrypt")?;
    let result = Zeroizing::new(receiver.decrypt(&message).map_err(|_| "decrypt")?);
    if result.as_slice() != text { return Err("content mismatch"); }
    Ok(())
}
fn start() -> LabResult<(Session, Session)> {
    let alice = Account::new();
    let mut bob = Account::new();
    bob.generate_one_time_keys(1);
    let otk = *bob.one_time_keys().values().next().ok_or("missing prekey")?;
    // Standard Olm v1. Its MAC is truncated to 64 bits; not production approval.
    let config = SessionConfig::version_1();
    let mut a = alice.create_outbound_session(config, bob.curve25519_key(), otk)
        .map_err(|_| "outbound session")?;
    bob.mark_keys_as_published();
    let first = a.encrypt(HELLO).map_err(|_| "first encrypt")?;
    let OlmMessage::PreKey(prekey) = first else { return Err("expected prekey"); };
    let inbound = bob.create_inbound_session(config, alice.curve25519_key(), &prekey)
        .map_err(|_| "inbound session")?;
    let plaintext = Zeroizing::new(inbound.plaintext);
    if plaintext.as_slice() != HELLO || bob.stored_one_time_key_count() != 0 {
        return Err("initial message or prekey consumption");
    }
    let mut b = inbound.session;
    if a.session_id() != b.session_id() { return Err("session mismatch"); }
    transfer(&mut b, &mut a, REPLY)?;
    Ok((a,b))
}
fn load(previous: &[u8]) -> LabResult<(u32, Session, Session)> {
    if previous.is_empty() || previous.len() > MAX_STATE { return Err("state bounds"); }
    let saved: SavedPair = serde_json::from_slice(previous).map_err(|_| "state format")?;
    if saved.version != VERSION || !(1..=MAX_ROUNDS).contains(&saved.rounds) { return Err("state version/rounds"); }
    let a = Session::from_pickle(saved.alice);
    let b = Session::from_pickle(saved.bob);
    if a.session_id() != b.session_id() || !a.has_received_message() || !b.has_received_message() {
        return Err("session mismatch");
    }
    Ok((saved.rounds,a,b))
}
/// Complete one synthetic round trip. Empty input is explicit initial creation only.
/// Any failure returns no replacement state. Caller commits the pair atomically.
pub fn step(previous: &[u8]) -> LabResult<Vec<u8>> {
    let (rounds, a, b) = if previous.is_empty() {
        let (a,b) = start()?; (1,a,b)
    } else {
        let (n,mut a,mut b) = load(previous)?;
        if n >= MAX_ROUNDS { return Err("round limit"); }
        transfer(&mut a,&mut b,HELLO)?;
        transfer(&mut b,&mut a,REPLY)?;
        (n+1,a,b)
    };
    let bytes = serde_json::to_vec(&SavedPair { version: VERSION, rounds, alice:a.pickle(), bob:b.pickle() })
        .map_err(|_| "serialize")?;
    if bytes.is_empty() || bytes.len()>MAX_STATE { return Err("state bounds"); }
    Ok(bytes)
}

/// JNI boundary: no logging, no Java strings containing keys, no native persistent handles.
#[no_mangle]
pub extern "system" fn Java_com_hiwar_app_security_NativeRatchetLab_nativeStep(
    mut env: JNIEnv, _obj: JObject, previous: JByteArray,
) -> jbyteArray {
    let result = catch_unwind(AssertUnwindSafe(|| -> LabResult<jbyteArray> {
        let size = env.get_array_length(&previous).map_err(|_| "input")?;
        if size < 0 || size as usize > MAX_STATE { return Err("state bounds"); }
        let input = Zeroizing::new(env.convert_byte_array(&previous).map_err(|_| "input")?);
        let output = Zeroizing::new(step(&input)?);
        Ok(env.byte_array_from_slice(&output).map_err(|_| "output")?.into_raw())
    }));
    match result {
        Ok(Ok(array)) => array,
        _ => {
            // Never pass crypto errors, state, or panic details to the UI.
            if !env.exception_check().unwrap_or(true) {
                let _ = env.throw_new("java/lang/IllegalStateException", "Ratchet lab operation failed");
            }
            ptr::null_mut()
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn establishes_and_replies() { assert_eq!(load(&step(&[]).unwrap()).unwrap().0,1); }
    #[test] fn restores_and_ratchets() {
        let mut state=step(&[]).unwrap();
        for n in 2..=20 { let next=step(&state).unwrap(); assert_ne!(state,next); state=next; assert_eq!(load(&state).unwrap().0,n); }
    }
    #[test] fn invalid_and_oversized_state_rejected() {
        assert!(step(b"invalid").is_err()); assert!(step(&vec![1;MAX_STATE+1]).is_err());
    }
    #[test] fn wrong_session_rejected() {
        let (mut a,_) = start().unwrap(); let (_,mut unrelated)=start().unwrap();
        let message=a.encrypt(HELLO).unwrap(); assert!(unrelated.decrypt(&message).is_err());
    }
    #[test] fn out_of_order_delivery() {
        let (mut a,mut b)=start().unwrap(); let m1=a.encrypt(b"first").unwrap(); let m2=a.encrypt(b"second").unwrap();
        assert_eq!(b.decrypt(&m2).unwrap().as_slice(),b"second"); assert_eq!(b.decrypt(&m1).unwrap().as_slice(),b"first");
    }
    #[test] fn replay_after_restore_rejected() {
        let (mut a,mut b)=start().unwrap(); let m=a.encrypt(HELLO).unwrap();
        assert_eq!(b.decrypt(&m).unwrap().as_slice(),HELLO); let mut restored=Session::from_pickle(b.pickle());
        assert!(restored.decrypt(&m).is_err());
    }
    #[test] fn independent_pairs() {
        let (_,a,_) = load(&step(&[]).unwrap()).unwrap(); let (_,b,_) = load(&step(&[]).unwrap()).unwrap();
        assert_ne!(a.session_id(),b.session_id());
    }
}

mod endpoint;

/// Synthetic host test bridge only. Never expose this interface over a network.
pub fn endpoint_reference(input: &[u8]) -> Result<Vec<u8>, &'static str> { endpoint::run(input) }

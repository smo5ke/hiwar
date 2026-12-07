//! Experimental per-device Olm v2 endpoint. No transport or automatic trust decisions.
use super::{LabResult, MAX_STATE};
use jni::{objects::{JByteArray, JObject}, sys::jbyteArray, JNIEnv};
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use std::{panic::{catch_unwind, AssertUnwindSafe}, ptr};
use vodozemac::{Curve25519PublicKey, olm::{Account, AccountPickle, Session, SessionPickle, SessionConfig, OlmMessage}};
use zeroize::Zeroizing;

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct State { version: u32, account: AccountPickle, session: Option<SessionPickle> }
enum Request {
    Init,
    Prepare { state: State },
    Mark { state: State },
    Send { state: State, peer: [u8;32], prekey: Option<[u8;32]>, text: Vec<u8> },
    Receive { state: State, peer: [u8;32], kind: usize, ciphertext: Vec<u8> },
}
// Read the operation first, then deserialize the original JSON into a typed
// struct. Internally tagged enums buffer their fields through Serde Content,
// which loses JSON map-key parsing for numeric KeyId keys in AccountPickle.
// Do not route private state through Value or loosen the per-operation schema.
#[derive(Deserialize)]
#[serde(rename_all = "snake_case")]
enum Operation { Init, Prepare, Mark, Send, Receive }
#[derive(Deserialize)]
struct OperationProbe { op: Operation }
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct InitRequest { #[serde(rename = "op")] _op: Operation }
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct StateRequest { #[serde(rename = "op")] _op: Operation, state: State }
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct SendRequest {
    #[serde(rename = "op")] _op: Operation,
    state: State, peer: [u8;32], prekey: Option<[u8;32]>, text: Vec<u8>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ReceiveRequest {
    #[serde(rename = "op")] _op: Operation,
    state: State, peer: [u8;32], kind: usize, ciphertext: Vec<u8>,
}
fn decode_request<T: DeserializeOwned>(input: &[u8]) -> LabResult<T> {
    serde_json::from_slice(input).map_err(|_| "request format")
}
fn parse_request(input: &[u8]) -> LabResult<Request> {
    // Require a JSON object; struct deserializers can also accept sequences.
    if input.iter().copied().find(|b| !b.is_ascii_whitespace()) != Some(b'{') {
        return Err("request format");
    }
    let probe: OperationProbe = decode_request(input)?;
    match probe.op {
        Operation::Init => { let _: InitRequest = decode_request(input)?; Ok(Request::Init) },
        Operation::Prepare => { let r: StateRequest = decode_request(input)?; Ok(Request::Prepare { state: r.state }) },
        Operation::Mark => { let r: StateRequest = decode_request(input)?; Ok(Request::Mark { state: r.state }) },
        Operation::Send => { let r: SendRequest = decode_request(input)?; Ok(Request::Send { state: r.state, peer: r.peer, prekey: r.prekey, text: r.text }) },
        Operation::Receive => { let r: ReceiveRequest = decode_request(input)?; Ok(Request::Receive { state: r.state, peer: r.peer, kind: r.kind, ciphertext: r.ciphertext }) },
    }
}
#[derive(Serialize)]
struct Output { state: State, curve: [u8;32], prekey: Option<[u8;32]>, kind: Option<usize>, ciphertext: Option<Vec<u8>>, text: Option<Vec<u8>>, has_session: bool }
fn restore(state: State) -> LabResult<(Account,Option<Session>)> {
    if state.version != 1 { return Err("state version"); }
    let session=state.session.map(Session::from_pickle);
    if session.as_ref().is_some_and(|s| s.session_config().version()!=2) { return Err("session version"); }
    Ok((Account::from_pickle(state.account),session))
}
fn execute(request: Request) -> LabResult<Output> {
    let cfg=SessionConfig::version_2();
    let (account,session,prekey,message,plain) = match request {
        Request::Init => (Account::new(),None,None,None,None),
        Request::Prepare{state} => {
            let (mut a,s)=restore(state)?;
            // One outstanding key. Never evict a published private key to replenish the pool.
            if a.stored_one_time_key_count()==0 { a.generate_one_time_keys(1); }
            let key=a.one_time_keys().values().next().map(|k|k.to_bytes());
            (a,s,key,None,None)
        },
        Request::Mark{state} => { let (mut a,s)=restore(state)?; a.mark_keys_as_published(); (a,s,None,None,None) },
        Request::Send{state,peer,prekey,text} => {
            let text=Zeroizing::new(text);
            if text.is_empty()||text.len()>4096||peer==[0;32] { return Err("send bounds"); }
            let (a,s)=restore(state)?;
            let mut s=match (s,prekey) {
                (Some(s),None)=>s,
                (None,Some(k)) if k!=[0;32] && k!=peer => a.create_outbound_session(cfg,Curve25519PublicKey::from_bytes(peer),Curve25519PublicKey::from_bytes(k)).map_err(|_|"outbound")?,
                _=>return Err("session conflict"),
            };
            let m=s.encrypt(text.as_slice()).map_err(|_|"encrypt")?.to_parts();
            if m.1.len()>8192 { return Err("ciphertext bounds"); }
            (a,Some(s),None,Some(m),None)
        },
        Request::Receive{state,peer,kind,ciphertext} => {
            if kind>1||ciphertext.len()<16||ciphertext.len()>8192||peer==[0;32] { return Err("receive bounds"); }
            let (mut a,s)=restore(state)?;
            let m=OlmMessage::from_parts(kind,&ciphertext).map_err(|_|"message format")?;
            let (s,text)=match s {
                Some(mut s)=>{let p=s.decrypt(&m).map_err(|_|"decrypt")?;(s,p)},
                None=>{let OlmMessage::PreKey(p)=m else{return Err("missing session")};
                    let r=a.create_inbound_session(cfg,Curve25519PublicKey::from_bytes(peer),&p).map_err(|_|"inbound")?;(r.session,r.plaintext)},
            };
            if text.is_empty()||text.len()>4096||std::str::from_utf8(&text).is_err() { return Err("plaintext format"); }
            (a,Some(s),None,None,Some(text))
        }
    };
    let curve=account.curve25519_key().to_bytes();
    let (kind,ciphertext)=message.map(|(k,c)|(Some(k),Some(c))).unwrap_or((None,None));
    let has_session=session.is_some();
    Ok(Output {state:State{version:1,account:account.pickle(),session:session.map(|s|s.pickle())},curve,prekey,kind,ciphertext,text:plain,has_session})
}
pub(crate) fn run(input:&[u8])->LabResult<Vec<u8>> {
    if input.is_empty()||input.len()>MAX_STATE {return Err("input bounds")}
    let request=parse_request(input)?;
    let mut output=execute(request)?;
    let bytes=serde_json::to_vec(&output).map_err(|_|"output format");
    if let Some(text)=output.text.take(){drop(Zeroizing::new(text));}
    let bytes=bytes?;
    if bytes.len()>MAX_STATE{return Err("output bounds")}
    Ok(bytes)
}
#[no_mangle]
pub extern "system" fn Java_com_hiwar_app_security_NativeOlmEndpoint_nativeCall(mut env:JNIEnv,_obj:JObject,request:JByteArray)->jbyteArray {
    let result=catch_unwind(AssertUnwindSafe(||->LabResult<jbyteArray>{
        let len=env.get_array_length(&request).map_err(|_|"input")?;
        if len<=0||len as usize>MAX_STATE{return Err("input bounds")}
        let input=Zeroizing::new(env.convert_byte_array(&request).map_err(|_|"input")?);
        let output=Zeroizing::new(run(&input)?);
        Ok(env.byte_array_from_slice(&output).map_err(|_|"output")?.into_raw())
    }));
    match result {Ok(Ok(x))=>x,_=>{if !env.exception_check().unwrap_or(true){let _=env.throw_new("java/lang/IllegalStateException","Olm endpoint operation failed");}ptr::null_mut()}}
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::{json,Value};
    fn call(v:Value)->Value {
        let op = v["op"].as_str().unwrap_or("unknown");
        let bytes = Zeroizing::new(serde_json::to_vec(&v).unwrap());
        let result = Zeroizing::new(run(&bytes).unwrap_or_else(|err| panic!("endpoint {op}: {err}")));
        serde_json::from_slice(&result).unwrap()
    }
    #[test] fn restores_unpublished_and_published_prekey() {
        let a = call(json!({"op":"init"}));
        let prepared = call(json!({"op":"prepare","state":a["state"]}));
        let key = &prepared["prekey"];
        assert_eq!(key.as_array().unwrap().len(),32);
        let again = call(json!({"op":"prepare","state":prepared["state"]}));
        assert_eq!(&again["prekey"],key);
        let marked = call(json!({"op":"mark","state":again["state"]}));
        let restored = call(json!({"op":"prepare","state":marked["state"]}));
        assert!(restored["prekey"].is_null());
        assert_eq!(restored["curve"],a["curve"]);
        let state: State = serde_json::from_slice(&serde_json::to_vec(&restored["state"]).unwrap()).unwrap();
        let (account, session) = restore(state).unwrap();
        assert_eq!(account.stored_one_time_key_count(),1);
        assert!(session.is_none());
    }
    #[test] fn rejects_malformed_and_ambiguous_requests() {
        for invalid in [
            r#"{"op":"init","unexpected":true}"#,
            r#"{"op":"init","op":"prepare"}"#,
            r#"{"op":"unknown"}"#,
            r#"{"op":"mark"}"#,
            r#"{"op":"send","state":null}"#,
            r#"["init"]"#,
            r#"{"op":"init"} {}"#,
        ] {
            assert_eq!(run(invalid.as_bytes()).unwrap_err(),"request format");
        }
        let a = call(json!({"op":"init"}));
        let extra = json!({"op":"mark","state":a["state"],"text":[1]});
        assert_eq!(run(&serde_json::to_vec(&extra).unwrap()).unwrap_err(),"request format");
    }
    #[test] fn independent_endpoints_v2_and_replay() {
        let a=call(json!({"op":"init"}));let b=call(json!({"op":"init"}));assert_ne!(a["curve"],b["curve"]);
        let b=call(json!({"op":"prepare","state":b["state"]}));let key=b["prekey"].clone();
        let b=call(json!({"op":"mark","state":b["state"]}));
        let a=call(json!({"op":"send","state":a["state"],"peer":b["curve"],"prekey":key,"text":"حوار".as_bytes()}));
        let received=call(json!({"op":"receive","state":b["state"],"peer":a["curve"],"kind":a["kind"],"ciphertext":a["ciphertext"]}));
        assert_eq!(received["text"],json!("حوار".as_bytes()));
        let replay=json!({"op":"receive","state":received["state"],"peer":a["curve"],"kind":a["kind"],"ciphertext":a["ciphertext"]});
        assert!(matches!(run(&serde_json::to_vec(&replay).unwrap()), Err("decrypt")));
        let reply=call(json!({"op":"send","state":received["state"],"peer":a["curve"],"prekey":null,"text":b"reply"}));
        let opened=call(json!({"op":"receive","state":a["state"],"peer":reply["curve"],"kind":reply["kind"],"ciphertext":reply["ciphertext"]}));
        assert_eq!(opened["text"],json!(b"reply"));
    }
}

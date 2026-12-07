//! Hosted pilot invitation gate; not an alternative to account/device authentication.
use axum::{extract::{Request, State}, http::{HeaderMap, StatusCode}, middleware::Next, response::{IntoResponse, Response}, Json};
use sha2::{Digest, Sha256};
use subtle::ConstantTimeEq;

const HEADER: &str = "x-hiwar-pilot-key";
#[derive(Clone)]
pub(crate) struct Gate([u8;32]);
fn valid_hex(s: &str) -> bool {
    s.len() == 64 && s.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}
impl Gate {
    pub(crate) fn from_hex(s: &str) -> Result<Self, &'static str> {
        if !valid_hex(s) { return Err("invalid pilot key digest"); }
        let mut expected = [0u8;32];
        for (i, b) in expected.iter_mut().enumerate() {
            *b = u8::from_str_radix(&s[i*2..i*2+2], 16).map_err(|_| "invalid pilot key digest")?;
        }
        Ok(Self(expected))
    }
    fn permits(&self, headers: &HeaderMap) -> bool {
        let all = headers.get_all(HEADER);
        let mut values = all.iter();
        let Some(value) = values.next() else { return false; };
        if values.next().is_some() { return false; }
        let Ok(key) = value.to_str() else { return false; };
        if !valid_hex(key) { return false; }
        let actual: [u8;32] = Sha256::digest(key.as_bytes()).into();
        bool::from(actual.ct_eq(&self.0))
    }
}
pub(crate) async fn authorize(State(gate): State<Gate>, mut req: Request, next: Next) -> Response {
    if !gate.permits(req.headers()) {
        return (StatusCode::FORBIDDEN, [("cache-control", "no-store")], Json(serde_json::json!({"error":"pilot_access_denied"}))).into_response();
    }
    req.headers_mut().remove(HEADER);
    next.run(req).await
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn rejects_missing_wrong_and_duplicate() {
        let key = "a1".repeat(32);
        let gate = Gate::from_hex(&format!("{:x}", Sha256::digest(key.as_bytes()))).unwrap();
        let mut h = HeaderMap::new(); assert!(!gate.permits(&h));
        h.insert(HEADER, "b2".repeat(32).parse().unwrap()); assert!(!gate.permits(&h));
        h.insert(HEADER, key.parse().unwrap()); assert!(gate.permits(&h));
        h.append(HEADER, key.parse().unwrap()); assert!(!gate.permits(&h));
        assert!(Gate::from_hex("not-a-digest").is_err());
    }
}

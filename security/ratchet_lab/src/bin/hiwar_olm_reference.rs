//! Disposable host-only subprocess for integration tests. Never run as a service.
use std::io::{self, Read, Write};
use zeroize::Zeroizing;
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut input=Zeroizing::new(Vec::new());
    io::stdin().take(1_048_577).read_to_end(&mut input)?;
    let output=Zeroizing::new(hiwar_ratchet_lab::endpoint_reference(&input).map_err(|_|io::Error::other("Olm operation failed"))?);
    io::stdout().write_all(&output)?;
    Ok(())
}

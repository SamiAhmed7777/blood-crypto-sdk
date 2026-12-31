# Add a cryptocurrency

For a compatible UTXO daemon, a coin maintainer should submit a single PR:
1. Copy an existing JSON profile in profiles/ and use a unique ID, official
   name/ticker, RPC protocol/network, genesis hash, optional checkpoint and
   decimal precision. Include authoritative chainparams source and test evidence.
2. Add the coin's authorized PNG logo at profiles/brand/<profile-id>.png,
   with a short brand rights statement and two hex theme colors in the
   profile's brand object: {"logo":"brand/<profile-id>.png","primary":"#123456",
   "accent":"#abcdef","rights":"permission statement or asset license"}.
   PNG <=512x512 and <=256 KiB. Submit a plain 8-bit non-interlaced RGB or RGBA
   PNG with no metadata/ancillary chunks. The reference checker fully validates
   chunks, CRCs, bounded decompression and pixel filters, and can re-encode
   the image from pixels. A real renderer must display only the re-encoded
   bytes; asset license and native UI review remain required. No remote images,
   scripts or custom CSS.
3. Leave status as candidate. Maintainers review identity, branding rights,
   regression tests and daemon interoperability; only an approved review can
   mark a profile approved. Approval is catalog availability, never activation,
   endorsement, or permission to spend. No first-party support claims from
   genesis matches alone; shared genesis might require a checkpoint.
4. Users choose which reviewed coin(s) to activate. Single-coin mode locks
   the catalog view to one selected coin with its submitted visuals; multi-coin
   mode lets the user independently activate each desired coin.
5. If the daemon speaks a different protocol or signing/transaction semantics
   diverge, submit a tested adapter instead of claiming parameter-only
   compatibility. No consensus changes to any coin.

The SDK includes candidate BTC/LTC genesis metadata from official source:
https://github.com/bitcoin/bitcoin/blob/master/src/kernel/chainparams.cpp
https://github.com/litecoin-project/litecoin/blob/master/src/chainparams.cpp
Brand assets have not been submitted here and these are candidates only.
No false official endorsement or reproduction of a coin logo is implied.

Alternatively, generate the candidate manifest and local canonical logo using
this offline command (replace every example value with independently verified
chain parameters and authorized branding):

    python3 -m blood_crypto_sdk.new_profile --id example-main --name Example \
        --ticker EX --protocol utxo-rpc --network main \
        --genesis <64-hex-genesis> --decimals 8 --logo ./example.png \
        --primary '#123456' --accent '#abcdef' --rights 'asset license statement'

For EVM add `--chain-id`; for Solana supply the full Base58 genesis. Omit
all four brand arguments to create an unbranded candidate skeleton only.
The command never overwrites an existing profile or logo, approves a coin,
contacts a node, or enables wallet operations. It rejects duplicate chain
identity and invalid manifests. Include chain source and compatibility tests
in the PR as before.
Use a local filesystem with exclusive hard links and OS file locking. The
generator serializes concurrent generator calls in a single checkout; do
not manually edit that registry while a generator holds its lock. Leave the
ignored `.candidate.lock` in place (the OS releases its lock on process exit).
If a process dies after publishing a logo but before its manifest, repeat the
exact original input. The generator resumes only when an intact private
staging record proves the same manifest, canonical logo bytes and hard-linked
asset. Ambiguous or different assets are preserved and require maintainer
inspection; do not delete an unverified asset merely to retry. This handles
process interruption, not guaranteed recovery after filesystem/power failure.

Run the offline contributor check before opening a PR:

    python3 -m blood_crypto_sdk.check_profiles profiles

It validates all candidate manifests and local branding without contacting a
node, activating wallets, or approving coins. An invalid manifest exits 1.
For branded candidates it prints the submitted PNG and canonical PNG SHA256
separately; neither digest proves licensing or daemon compatibility.
Run reference tests offline: python3 -m unittest discover -s tests -v
Native Blood compiler and isolated daemon checks remain required.

EVM profiles additionally require an integer chain_id together with full
genesis hash. Solana profiles use the complete Base58 32-byte genesis hash,
not shortened CAIP identifiers. Both require their protocol-specific adapter
and real fixture interoperability before approval. Lightning uses a separate
opt-in payment layer rather than a token profile.

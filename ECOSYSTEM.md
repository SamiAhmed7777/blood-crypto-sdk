# Independent Blood ecosystem: implementation and duplication audit

Audit baseline: official Blood v0.0.27, compiler b574eb11. See [first-party package catalog](https://github.com/anomalyco/blood/blob/dev/skills/blood/references/packages.md) and [releases](https://github.com/anomalyco/blood/releases).

## Reuse, not duplication

| Proposed project | Upstream already available | Independent scope |
|---|---|---|
| Package manager | blood pkg, package.blood, lockfile | Use upstream; contribute packages to existing registries |
| FFI | std.ffi, abi | Use upstream for vetted bindings where appropriate |
| Web | http, html, jsonrpc | Application examples/integrations on existing HTTP and routing |
| Database | bsqlite, pg, redis, sql | MySQL gap merits investigation; no duplicate SQL layer |
| GUI | ui, ui.app, tui | Actual applications using native UI |
| CLI | std.cli | Actual CLI tools on upstream parser |
| Networking | http, TLS, grpc, quic, std.ws | Application protocol clients, not generic transport |
| Testing | std.test, verify, blood test/bench | Project-specific conformance suites |
| LSP | blood lsp, upstream editor configs | Use upstream |
| Cryptography | std.crypto, crypto, secp256k1, merkle | No new generic primitives; only protocol-specific composition after review |
| Web3 | existing blood-evm | Extend existing repository, no duplicate blood-web3 |

## Published and tested native-language components

- [blood-pay](https://github.com/SamiAhmed7777/blood-pay): invoice settlement calculation.
- [blood-ai](https://github.com/SamiAhmed7777/blood-ai): non-streaming provider message codecs.
- [blood-indexer](https://github.com/SamiAhmed7777/blood-indexer): continuity decisions.
- [blood-lightning](https://github.com/SamiAhmed7777/blood-lightning): exact amount primitives.
- [blood-hdwallet](https://github.com/SamiAhmed7777/blood-hdwallet): validated BIP32 paths.
- [blood-evm](https://github.com/SamiAhmed7777/blood-evm/tree/61a1408ef4e4d30bef4b6a529e475d6cf058becb): native uint256, ERC-20 and block-hash-anchored read-only RPC codecs (10 VM tests).
- [blood-electrum](https://github.com/SamiAhmed7777/blood-electrum/tree/45d0b7bf145083315d135b990f2f3247e77bded3): read-only script-hash requests, balance/history/unspent decoding, candidate genesis matching, Electrum 1.4 subscription status and notifications, ordered-history digest consistency check (12 VM tests).
- [blood-stratum](https://github.com/SamiAhmed7777/blood-stratum/tree/7836f35021f832997acc09d2cf23a01b501a7918): native Stratum V1 frame, subscription, authorization, work notification and share-shape codecs; bounded job tracking and explicit canonical proof-hash/target comparison (8 VM tests).
- [blood-atomic-swap](https://github.com/SamiAhmed7777/blood-atomic-swap/tree/58acc0d0fb94ff682c03c4aac22849b2d98a89d7): timestamp HTLC/refund policy and SHA256 commitment validation (5 VM tests); one independent exact-byte consumer test using existing blood_script at pinned revision (33 combined tests, including 27 existing upstream tests).
- [blood-wallet](https://github.com/SamiAhmed7777/blood-wallet/tree/658ee2a05006e29cb42e8bd4dc697169d4acc540): native explicit opt-in, single-coin catalog, reviewed local brand metadata and exact SDK identity authorization (8 wallet VM tests plus 18 SDK VM tests; synthetic profiles only).

These libraries have genuine Blood compiler check/lint and VM tests but are not yet complete products. Each README states exactly what is implemented.

## Remaining distinct application-level projects

- Universal daemon: extend existing [blood_daemon](https://github.com/SamiAhmed7777/blood_daemon) and [blood_node](https://github.com/SamiAhmed7777/blood_node) instead of duplicating them. Independent, coin-specific validation modules and reference chain conformance, MAZA before TRI. Do not infer consensus from metadata. [Daemon PR #1](https://github.com/SamiAhmed7777/blood_daemon/pull/1) adds a fail-closed post-genesis engine gate and early median time past (27 combined VM tests; draft pending native executable acceptance); Litecoin Scrypt and a complete MAZA-specific engine remain outstanding. MAZA historical legacy-mainnet and explicitly pre-activation DGW arithmetic has initial fixture-based development; native executable and differential reference acceptance are still required. No full MAZA validation claim.
- Electrum: extend published codec with negotiated transport, subscription lifecycle/reconnect management, SPV verification and chain-specific index integration; server implementation remains pending.
- Stratum: extend published library with transport, share reconstruction, algorithm-specific proof-of-work validation and offline pool conformance fixtures; no live mining required.
- Hardware wallet: supported device protocol, explicit confirmation, no private-key exports.
- Atomic swap: extend published library with isolated script execution, transaction/refund lifecycle and reorg recovery; independently establish coin compatibility, no real funds.
- MySQL client: protocol and authentication compatibility audit; reuse upstream transport.
- Existing SDK, explorer, wallet, EVM: native transport and remaining wallet session logic, verified daemon loopback, frontends and integration tests.
- Reuse existing [blood_base58](https://github.com/SamiAhmed7777/blood_base58), [blood_bech32](https://github.com/SamiAhmed7777/blood_bech32), [blood_mnemonic](https://github.com/SamiAhmed7777/blood_mnemonic), and [blood_psbt](https://github.com/SamiAhmed7777/blood_psbt), rather than duplicating encodings, mnemonics or PSBT.
- Integrate into the existing [blood-merchant](https://github.com/SamiAhmed7777/blood-merchant) offline example and test against isolated coin daemons when authorized and available.

## Acceptance gates

Official pinned compiler, blood check/lint, Blood VM and native executable tests with Clang 16+, an independent consumer example, negative and boundary tests, interoperability against real isolated daemons when applicable, and clear capability/production-use notes.

No native production signing or TLS claims: the upstream project explicitly warns its crypto/TLS are unaudited and its compiler is pre-alpha. No consensus changes or full-chain downloads are needed for initial integration acceptance.

## Electrum subscription milestone

[Implementation commit](https://github.com/SamiAhmed7777/blood-electrum/commit/45d0b7bf145083315d135b990f2f3247e77bded3): compiler check and lint passed, 12 VM tests passed (three new). Strict JSON-RPC notification validation, null/digest handling and ordered history status verification are codec-level only; the digest is a consistency signal and not payment proof. Next: independent consumer with authenticated session identity, reconnect and SPV verification. No consensus changes or real funds.

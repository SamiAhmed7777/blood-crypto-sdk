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

These libraries have genuine Blood compiler check/lint and VM tests but are not yet complete products. Each README states exactly what is implemented.

## Remaining distinct application-level projects

- Universal daemon: independent, coin-specific validation modules and reference chain conformance, with MAZA before TRI. Do not infer consensus from metadata.
- Electrum client/server: standard script-hash queries, subscriptions and chain-specific index integration.
- Stratum: protocol framing, mining job and share validation against fixtures; test without live mining.
- Hardware wallet: supported device protocol, explicit confirmation, no private-key exports.
- Atomic swap: compatible chains only, offline fixtures for refund/reorg safety, no real funds.
- MySQL client: protocol and authentication compatibility audit; reuse upstream transport.
- Existing SDK, explorer, wallet, EVM: native ports, verified daemon loopback, frontends and integration tests.
- Existing Base58 package: reuse, verify compatibility before adding cryptographic address generation.

## Acceptance gates

Official pinned compiler, blood check/lint, Blood VM and native executable tests with Clang 16+, an independent consumer example, negative and boundary tests, interoperability against real isolated daemons when applicable, and clear capability/production-use notes.

No native production signing or TLS claims: the upstream project explicitly warns its crypto/TLS are unaudited and its compiler is pre-alpha. No consensus changes or full-chain downloads are needed for initial integration acceptance.

# Blood Crypto SDK
Standalone experimental common infrastructure for Anomaly Blood cryptocurrency
projects. This repository includes compiler-checked Blood address metadata and candidate manifest matching,
plus executable Python reference models for shared source identity and discovery.
Founding integration candidates are Bitcoin, Litecoin, Dogecoin, MazaCoin, Ethereum and Solana; Triangles follows MazaCoin acceptance. The explorer, wallet and EVM adapter
are independent repositories that depend on this SDK, not forked code.

The shared discovery service automatically recognizes compatible RPC dialects,
then matches independently pinned chain evidence. Unknown compatible chains
use generic read-only mode. Identity is not proof of full-chain validity.
Blood 0.0.27 compiler check, lint and VM tests have passed for native metadata
and candidate matching; see BLOOD-TEST-RESULTS.txt. Native executable and live
RPC tests remain pending. Do not trust cryptographic components with real funds until audited.
No consensus changes, full-chain downloads, paid services or production deployment.

Source pedigree: BTC/LTC profiles derive from the upstream Core chainparams
source; see previous starter archive. This is an experimental repository; Python is an offline executable behavioral contract only.

## Related projects
- [blood-explorer](https://github.com/SamiAhmed7777/blood-explorer)
- [blood-wallet](https://github.com/SamiAhmed7777/blood-wallet)
- [blood-evm](https://github.com/SamiAhmed7777/blood-evm)

See [CONTRIBUTING.md](CONTRIBUTING.md) for the reviewed coin profile and brand-kit PR process.

See [NETWORKS.md](NETWORKS.md) for the expanded protocol families, source-backed
candidate manifests, Lightning layer, and MazaCoin-before-Triangles acceptance
priority. Solana and Lightning currently have executable read-only Python
reference contracts; native RPC transport and live daemon acceptance remain pending.

See [ECOSYSTEM.md](ECOSYSTEM.md) for the first-party overlap audit, independently
published native Blood libraries, and the remaining development scope.

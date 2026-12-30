# Blood Crypto SDK
Standalone experimental common infrastructure for Anomaly Blood cryptocurrency
projects. This repository includes Blood network metadata (BTC, LTC, DOGE and MAZA)
and executable Python reference models for shared source identity and discovery.
Founding integrations are Bitcoin, Litecoin, Triangles (Classic and TRI7),
MazaCoin and Ethereum-compatible chains. The explorer, wallet and EVM adapter
are independent repositories that depend on this SDK, not forked code.

The shared discovery service automatically recognizes compatible RPC dialects,
then matches independently pinned chain evidence. Unknown compatible chains
use generic read-only mode. Identity is not proof of full-chain validity.
Run official Blood check/test/lint on a pinned toolchain before accepting native
source. Do not trust cryptographic components with real funds until audited.
No consensus changes, full-chain downloads, paid services or production deployment.

Source pedigree: BTC/LTC profiles derive from the upstream Core chainparams
source; see previous starter archive. This is an experimental repository; Python is an offline executable behavioral contract only.

## Native header observer

The [experimental daemon](daemon/README.md) runs as a local Blood process.
Its initial Bitcoin and MazaCoin modules check header identity and linkage
in memory. The observer cannot validate blocks or choose a canonical chain.

## Related projects
- [blood-explorer](https://github.com/SamiAhmed7777/blood-explorer)
- [blood-wallet](https://github.com/SamiAhmed7777/blood-wallet)
- [blood-evm](https://github.com/SamiAhmed7777/blood-evm)

See [CONTRIBUTING.md](CONTRIBUTING.md) for the reviewed coin profile and brand-kit PR process.

See [NETWORKS.md](NETWORKS.md) for the expanded protocol families, source-backed
candidate manifests, Lightning layer, and MazaCoin-before-Triangles acceptance
priority. Solana and Lightning currently have executable read-only Python
reference contracts; native Blood and live daemon acceptance remain pending.

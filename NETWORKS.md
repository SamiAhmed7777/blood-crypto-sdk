# Integration order and protocol families

Owner priority: BTC, ETH, LTC, DOGE, SOL, MAZA and Lightning first.
MAZA before TRI. No changes to existing consensus. Candidate profiles do not
activate automatically or imply production support. Submitted official brand
kits and native interoperability tests remain required.

| Family | First integration | Next targets |
| --- | --- | --- |
| UTXO | BTC, LTC, DOGE, MAZA | TRI (after MAZA), BCH, DASH, ZEC |
| EVM | Ethereum | ETC, BNB Chain, Polygon, Avalanche C-Chain, Base, Arbitrum, Optimism |
| Solana | SOL | SPL tokens, Token-2022 and programs |
| Lightning | Bitcoin, LND and Core Lightning | Invoices/BOLT11 and BOLT12 where supported, channel and payment management |
| Other | Planned adapters | XRP Ledger, Cardano, Stellar, TRON, Monero, Cosmos, Polkadot, TON, Sui, Aptos |

No claim of functionality for next targets until independent adapter evidence.
Bitcoin forks can share genesis; check network-specific checkpoints and rules.
EVM uses chain ID AND genesis; Solana uses full 32-byte Base58 genesis, never a
truncated CAIP identifier. Lightning is a payment-layer capability, not a coin:
require explicit user activation and verified base-chain identity, separate
credentials and permissions from on-chain wallet. Read-only reference requests
only. Future invoice creation, signing, payments, channel changes and
broadcast require independent user approval and isolated tests; avoid blind
retries, unauthorized funds and real-chain tests.

Provenance (metadata, not proof of live chain):
- BTC/LTC: upstream Core chainparams, see CONTRIBUTING.md.
- DOGE: https://github.com/dogecoin/dogecoin/blob/master/src/chainparams.cpp
- MAZA: https://github.com/SamiAhmed7777/maza/blob/master/src/chainparams.cpp
  observed blob d0ad619cead8e15dce9d27a105ac0c8d81b17f83.
- ETH: https://github.com/ethereum/go-ethereum/blob/master/params/config.go
- SOL: https://solana.com/developers/docs/payments/agentic-payments/x402
  and https://solana.com/developers/docs/rpc/http/getbalance
- LND: https://lightning.engineering/api-docs/api/lnd/lightning/get-info/
- CLN: https://docs.corelightning.org/reference/getinfo

All new profiles remain candidates, including MAZA, until brand rights and
native daemon tests are reviewed. MAZA regtest first for native acceptance,
then choose existing authorized isolated reference fixtures. TRI deferred:
Classic is authoritative and must not be modified.

A bounded loopback-only JSON-RPC reference now probes UTXO, EVM and Solana
protocols, falling back only on explicit method-not-found. Transport tests
use real local HTTP servers with synthetic daemon responses, not real
cryptocurrency nodes. Unknown profiles stay generic; the approved registry
controls user-facing coin names. No checkpoint retrieval is implemented yet,
so checkpoint-dependent profiles cannot be matched by this probe; fail closed.

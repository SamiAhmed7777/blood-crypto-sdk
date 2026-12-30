# Native Blood header observer

Run one process per observed network. Each process starts unbound and reads
ASCII lines from stdin. It writes one LF-terminated reply per request.
Only the Stdio capability is granted. Restarting clears the session.
No profile installation, wallet activation, RPC, peers or disk state.

## Local verification

From this directory with Blood 0.0.19, Clang 19 and Python 3 on Linux:

```sh
blood check
blood lint
blood test
blood build --release blood_daemon.main -o blood-daemon
python3 test_process.py ./blood-daemon -v
python3 -c 'from test_process import start, REG; print(start(REG)); print("subsidy 160"); print("tip")' | ./blood-daemon
```

The example opens MazaCoin regtest and prints the genesis ID, then
`BASE 50000000000`, then the same observed genesis. No RPC server is needed.

## Wire format

Use one space between fields. A line can contain 256 printable ASCII bytes
excluding LF. An oversized line drains to LF and produces one error. EOF in
a partial line discards it. Heights are decimal with no leading zeroes.
Headers are exactly 80 wire bytes encoded as 160 lowercase hex characters.
IDs are 64 lowercase hex characters in RPC display order.

| Request | Result |
| --- | --- |
| `open PROFILE HEADER` | Require a compiled profile and its pinned genesis ID. Bind once. |
| `append HEIGHT ID HEADER` | Require the next height, matching computed ID and current parent. |
| `tip` | Report the last observed height and ID. |
| `pop ID` | Remove the current tip only when the ID matches. Genesis is permanent. |
| `subsidy HEIGHT` | Return the profile's historical base subsidy in atomic units. |

The first four commands return `OBSERVED HEIGHT ID` on success. Subsidy returns
`BASE ATOMS`. Errors return `ERR REASON` and preserve state. A session holds at
most 65,536 IDs including genesis. Pop to the shared ancestor before supplying
another branch. The caller selects the branch.

## Scope and sources

The compiled profiles are `bitcoin-main`, `mazacoin-main` and
`mazacoin-regtest`. Both use SHA256d for the serialized header ID. A matching
ID proves neither work nor network uniqueness. Synthetic headers with correct
linkage can pass. No proof of work, Hive, MinotaurX, retarget, timestamp,
transaction, UTXO or fork-choice checks are performed. Base subsidy is a
diagnostic, excluding fees and special reward allocation. Never use the output
to authorize payments or accept blocks.

- [Bitcoin Core](https://github.com/bitcoin/bitcoin/blob/bc8779d0269c3da882cbc0da8910e1eac7d98080/src/validation.cpp) and its mainnet chain parameters.
- [MazaCoin parameters](https://github.com/SamiAhmed7777/maza/blob/03e8f72746757b603d9855d3130cbffcd5100430/src/chainparams.cpp),
  [block IDs](https://github.com/SamiAhmed7777/maza/blob/03e8f72746757b603d9855d3130cbffcd5100430/src/primitives/block.cpp)
  and [base subsidy](https://github.com/SamiAhmed7777/maza/blob/03e8f72746757b603d9855d3130cbffcd5100430/src/validation.cpp).
  Return a range error where the source would shift by 64 or more bits.

The pinned MazaCoin constructor uses the same coinbase on mainnet and
regtest. Its independently serialized transaction yields Merkle root
`62d49637…d1589f4f`, reproducing both pinned genesis IDs. The regtest
Merkle assertion instead specifies `e0028eb9…56a662c7`, producing a different
ID. The process tests preserve that discrepancy as a rejection case.
This is an offline source comparison. Live regtest compatibility remains open.

To add another profile, review its serialization and block ID function first.
Add its own module and explicit dispatcher cases, then test real genesis,
wrong network, boundary heights and malformed input. A new digest or header
layout requires its own inspection path. Never route TRI through SHA256d.

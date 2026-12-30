"""Opt-in Lightning read-only adapter contract for LND and Core Lightning."""
from dataclasses import dataclass
import re
from .core import Evidence, ExplorerError, valid_evidence

@dataclass(frozen=True)
class LightningBinding:
    backend: str
    node_id: str
    base: Evidence

BTC_NETWORKS = {"main":"mainnet","test":"testnet","regtest":"regtest","signet":"signet"}

def bind(info,backend,base,explicit=False,verified_coin=None):
    # verified_coin is supplied by the separately verified base-chain registry,
    # never by node naming or a UI label. First adapter is Bitcoin Lightning.
    if explicit is not True:
        raise ExplorerError(403,"Lightning requires explicit activation")
    if verified_coin!="BTC" or not valid_evidence(base) or base.protocol!="utxo-rpc" or base.network not in BTC_NETWORKS:
        raise ExplorerError(403,"verified compatible Bitcoin chain required")
    if not isinstance(info,dict):
        raise ExplorerError(503,"invalid Lightning identity response")
    if backend=="lnd":
        chains=info.get("chains"); node=info.get("identity_pubkey")
        if not isinstance(chains,list) or len(chains)!=1 or chains[0] != {"chain":"bitcoin","network":BTC_NETWORKS[base.network]}:
            raise ExplorerError(409,"Lightning chain mismatch")
        if info.get("synced_to_chain") is not True:
            raise ExplorerError(503,"Lightning node is not synced")
    elif backend=="cln":
        node=info.get("id")
        expected={"main":"bitcoin","test":"testnet","regtest":"regtest","signet":"signet"}[base.network]
        if info.get("network")!=expected:
            raise ExplorerError(409,"Lightning chain mismatch")
    else:
        raise ExplorerError(501,"unsupported Lightning backend")
    if not isinstance(node,str) or not re.fullmatch(r"(02|03)[0-9a-f]{64}",node):
        raise ExplorerError(503,"invalid Lightning node ID")
    return LightningBinding(backend,node,base)

def read_request(binding,operation):
    paths={"lnd":{"info":"/v1/getinfo","channels":"/v1/channels","balance":"/v1/balance/channels"},
           "cln":{"info":"getinfo","balance":"listfunds"}}
    route=paths.get(binding.backend,{}).get(operation)
    if route is None: raise ExplorerError(403,"operation not allowlisted")
    if binding.backend=="lnd": return {"method":"GET","path":route}
    return {"jsonrpc":"2.0","id":1,"method":route,"params":{}}

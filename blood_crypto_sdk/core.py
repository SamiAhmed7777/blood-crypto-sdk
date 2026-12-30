"""Offline explorer behavior contract; not a production server."""
from dataclasses import dataclass
import re

class ExplorerError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status

@dataclass(frozen=True)
class Identity:
    coin: str
    network: str
    genesis: str

@dataclass(frozen=True)
class Tip:
    height: int
    hash: str

def hash256(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None

def valid_tip(value):
    return (isinstance(value, Tip) and type(value.height) is int
            and 0 <= value.height <= 2**63-1 and hash256(value.hash))

@dataclass(frozen=True)
class Evidence:
    """Observed RPC metadata; no user-configured coin name."""
    genesis: str
    network: str
    protocol: str
    checkpoint: str = ""
    chain_id: int | None = None

@dataclass(frozen=True)
class RegistryEntry:
    coin: str
    evidence: Evidence

@dataclass(frozen=True)
class Detection:
    label: str
    state: str
    evidence: Evidence

BASE58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"

def base58_bytes(value, length):
    if not isinstance(value, str) or not 1 <= len(value) <= length * 2:
        raise ValueError("invalid Base58 length")
    n = 0
    for ch in value:
        if ch not in BASE58:
            raise ValueError("invalid Base58 alphabet")
        n = n * 58 + BASE58.index(ch)
    zeroes = len(value) - len(value.lstrip("1"))
    raw = b"\0" * zeroes + n.to_bytes((n.bit_length()+7)//8, "big")
    if len(raw) != length:
        raise ValueError("invalid decoded length")
    return raw

def valid_evidence(e):
    if not isinstance(e, Evidence) or not isinstance(e.network,str) or not re.fullmatch(r"[a-z0-9_-]{1,32}",e.network):
        return False
    if e.protocol == "solana-rpc":
        try: base58_bytes(e.genesis,32)
        except ValueError: return False
        return e.checkpoint == "" and e.chain_id is None
    if e.protocol == "evm-rpc":
        return (hash256(e.genesis) and type(e.chain_id) is int
                and 0 < e.chain_id < 2**256
                and (e.checkpoint == "" or hash256(e.checkpoint)))
    if e.protocol == "utxo-rpc":
        return (hash256(e.genesis) and e.chain_id is None
                and (e.checkpoint == "" or hash256(e.checkpoint)))
    return False

def classify(observed, registry):
    if not isinstance(observed,Evidence) or observed.protocol not in ("utxo-rpc","evm-rpc","solana-rpc"):
        raise ExplorerError(501, "RPC dialect not supported")
    if not valid_evidence(observed):
        raise ExplorerError(503, "invalid daemon discovery response")
    options = [p for p in registry if p.evidence == observed]
    if len(options) == 1:
        return Detection(options[0].coin,"recognized",observed)
    if len(options) > 1:
        return Detection("Unknown blockchain","ambiguous",observed)
    return Detection("Unknown blockchain","generic",observed)

def detect(backend, registry):
    try:
        observed = backend.discovery()
    except OSError as e:
        raise ExplorerError(503, "unable to discover daemon") from e
    return classify(observed,registry)

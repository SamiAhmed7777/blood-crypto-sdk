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

@dataclass(frozen=True)
class RegistryEntry:
    coin: str
    evidence: Evidence

@dataclass(frozen=True)
class Detection:
    label: str
    state: str
    evidence: Evidence

def detect(backend, registry):
    try:
        observed = backend.discovery()
    except OSError as e:
        raise ExplorerError(503, "unable to discover daemon") from e
    if (not isinstance(observed, Evidence) or not hash256(observed.genesis)
        or not re.fullmatch(r"[a-z0-9_-]{1,32}", observed.network)
        or (observed.checkpoint and not hash256(observed.checkpoint))):
        raise ExplorerError(503, "invalid daemon discovery response")
    if observed.protocol != "utxo-rpc":
        raise ExplorerError(501, "RPC dialect not supported")
    # Compare exact evidence: do not degrade to shared-genesis matching.
    choices = {p.coin for p in registry if p.evidence == observed}
    if len(choices) == 1:
        return Detection(next(iter(choices)), "recognized", observed)
    if len(choices) > 1:
        return Detection("Unknown blockchain", "ambiguous", observed)
    return Detection("Unknown blockchain", "generic", observed)

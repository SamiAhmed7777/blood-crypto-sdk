"""Solana JSON-RPC read-only reference. No signing, token movement or transport."""
from .core import Evidence, ExplorerError, base58_bytes

MAX_U64 = (1 << 64) - 1
MAIN_GENESIS = "5eykt4UsFv8P8NJdTREpY1vzqKqZKvdpKuc147dw2N9d"

def public_key(value):
    try: base58_bytes(value,32)
    except ValueError as e: raise ExplorerError(400,"invalid Solana address/hash") from e
    return value

def evidence(genesis):
    genesis=public_key(genesis)
    return Evidence(genesis,"main" if genesis==MAIN_GENESIS else "unknown","solana-rpc")

def u64(n):
    if type(n) is not int or not 0<=n<=MAX_U64:
        raise ExplorerError(503,"invalid uint64")
    return n

def request(method,params=None,id=1):
    if method not in ("getGenesisHash","getBalance","getAccountInfo","getSlot"):
        raise ExplorerError(403,"unsupported read method")
    if type(id) is not int or not 0<=id<=2**53-1:
        raise ExplorerError(400,"invalid request id")
    return {"jsonrpc":"2.0","id":id,"method":method,"params":[] if params is None else params}

def balance_request(address,min_slot=0,id=1):
    return request("getBalance",[public_key(address),{"commitment":"finalized","minContextSlot":u64(min_slot)}],id)

def account_request(address,min_slot=0,id=1):
    return request("getAccountInfo",[public_key(address),{"commitment":"finalized","minContextSlot":u64(min_slot),"encoding":"base64"}],id)

def result(reply,id):
    if (type(reply) is not dict or reply.get("jsonrpc")!="2.0" or type(reply.get("id")) is not int or reply["id"]!=id or "error" in reply or "result" not in reply):
        raise ExplorerError(503,"RPC response missing or failed")
    return reply["result"]

def balance_response(reply,id=1,min_slot=0):
    obj=result(reply,id)
    if type(obj) is not dict or type(obj.get("context")) is not dict:
        raise ExplorerError(503,"invalid balance response")
    slot=u64(obj["context"].get("slot"))
    if slot<u64(min_slot):
        raise ExplorerError(409,"stale Solana context")
    return {"lamports":u64(obj.get("value")),"slot":slot}

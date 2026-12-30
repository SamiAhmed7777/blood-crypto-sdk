"""Bounded loopback-only JSON-RPC transport for experimental daemon discovery.

Python reference; no production remote access, signing or wallet mutations.
"""
import base64, http.client, json, re
from urllib.parse import urlsplit
from .core import Evidence, ExplorerError, classify, hash256
from .solana import evidence as solana_evidence

READ_METHODS=frozenset({"getblockchaininfo","getblockhash","eth_chainId","eth_getBlockByNumber","getGenesisHash","getBalance","getAccountInfo","getSlot"})
MAX_BODY=1024*1024

class MethodUnavailable(ExplorerError):
    pass

class LoopbackRPC:
    def __init__(self,url,credentials=None,timeout=3):
        try: u=urlsplit(url); port=u.port
        except (TypeError,ValueError) as e: raise ExplorerError(400,"invalid endpoint") from e
        if (u.scheme!="http" or u.hostname not in ("127.0.0.1","::1")
                or port is None or not 1<=port<=65535 or u.username is not None or u.password is not None
                or u.path not in ("","/") or u.query or u.fragment):
            raise ExplorerError(400,"only explicit loopback HTTP RPC endpoints accepted")
        if type(timeout) not in (float,int) or not 0<timeout<=10:
            raise ExplorerError(400,"invalid timeout")
        self.host,self.port,self.timeout=u.hostname,port,timeout
        self.headers={"Content-Type":"application/json"}
        if credentials is not None:
            if (type(credentials) is not tuple or len(credentials)!=2
                or any(not isinstance(x,str) or len(x)>1024 or any(ord(c)<32 for c in x) for x in credentials)
                or ":" in credentials[0]):
                raise ExplorerError(400,"invalid credentials")
            pair=":".join(credentials).encode("utf-8")
            self.headers["Authorization"]="Basic "+base64.b64encode(pair).decode("ascii")

    def call(self,method,params=None):
        if method not in READ_METHODS:
            raise ExplorerError(403,"RPC method not allowlisted")
        payload=json.dumps({"jsonrpc":"2.0","id":1,"method":method,"params":[] if params is None else params},allow_nan=False).encode()
        if len(payload)>16384: raise ExplorerError(400,"request too large")
        conn=http.client.HTTPConnection(self.host,self.port,timeout=self.timeout)
        try:
            conn.request("POST","/",payload,self.headers)
            response=conn.getresponse()
            raw=response.read(MAX_BODY+1)
            if response.status not in (200,500) or len(raw)>MAX_BODY:
                raise ExplorerError(503,"RPC HTTP failure or oversized response")
        except (OSError,http.client.HTTPException) as e:
            raise ExplorerError(503,"RPC unavailable") from e
        finally: conn.close()
        def invalid_constant(_): raise ValueError("nonfinite")
        try: reply=json.loads(raw,parse_constant=invalid_constant)
        except (ValueError,UnicodeDecodeError) as e: raise ExplorerError(503,"invalid RPC JSON") from e
        if (type(reply) is not dict or type(reply.get("id")) is not int or reply["id"]!=1
                or reply.get("jsonrpc","2.0")!="2.0"):
            raise ExplorerError(503,"mismatched RPC response")
        error=reply.get("error")
        if error is not None:
            if isinstance(error,dict) and error.get("code")==-32601:
                raise MethodUnavailable(501,"RPC method unavailable")
            raise ExplorerError(503,"RPC error")
        if response.status!=200 or "result" not in reply: raise ExplorerError(503,"missing RPC result")
        return reply["result"]

def probe(rpc,registry):
    # Fail closed on transport/authentication/malformed responses. Only a clear
    # method-not-found permits trying a different dialect.
    try:
        info=rpc.call("getblockchaininfo")
    except MethodUnavailable:
        pass
    else:
        if not isinstance(info,dict) or not isinstance(info.get("chain"),str):
            raise ExplorerError(503,"invalid UTXO chain metadata")
        observed=Evidence(rpc.call("getblockhash",[0]), info["chain"],"utxo-rpc")
        return classify(observed,registry)
    try:
        ci=rpc.call("eth_chainId")
    except MethodUnavailable:
        pass
    else:
        if not isinstance(ci,str) or not re.fullmatch(r"0x[1-9a-f][0-9a-f]{0,63}",ci):
            raise ExplorerError(503,"invalid EVM chain id")
        block=rpc.call("eth_getBlockByNumber",["0x0",False])
        if not isinstance(block,dict) or block.get("number")!="0x0" or not isinstance(block.get("hash"),str) or not block["hash"].startswith("0x") or not hash256(block["hash"][2:]):
            raise ExplorerError(503,"invalid EVM genesis")
        g=block["hash"][2:]; chain_id=int(ci,16)
        # EVM RPC doesn't name the network; derive label only from a unique
        # verified profile fingerprint, never from chain id alone.
        candidates={p.evidence.network for p in registry if p.evidence.protocol=="evm-rpc" and p.evidence.genesis==g and p.evidence.chain_id==chain_id}
        network=next(iter(candidates)) if len(candidates)==1 else "unknown"
        return classify(Evidence(g,network,"evm-rpc",chain_id=chain_id),registry)
    try: genesis=rpc.call("getGenesisHash")
    except MethodUnavailable as e: raise ExplorerError(501,"unsupported RPC dialect") from e
    return classify(solana_evidence(genesis),registry)

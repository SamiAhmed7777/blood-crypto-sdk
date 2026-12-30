"""Offline, data-only candidate profile and brand-kit validation."""
from dataclasses import dataclass
from pathlib import Path
import json, re, struct
from .core import Evidence, ExplorerError, RegistryEntry, hash256

def fail(message):
    raise ExplorerError(400, message)

def exact(obj, fields):
    if type(obj) is not dict or set(obj) != set(fields):
        fail("unexpected or missing profile fields")

def match(value, pattern):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None

@dataclass(frozen=True)
class CoinProfile:
    id: str
    name: str
    ticker: str
    evidence: Evidence
    decimals: int
    status: str
    brand: dict | None

def load_profile(path, root):
    root = Path(root).resolve()
    p = Path(path).resolve()
    if not p.is_relative_to(root) or p.stat().st_size > 32768:
        fail("profile outside registry or too large")
    def unique(pairs):
        result={}
        for k,v in pairs:
            if k in result: fail("duplicate JSON key")
            result[k]=v
        return result
    data = json.loads(p.read_text(), object_pairs_hook=unique)
    exact(data, ["schema","id","name","ticker","network","protocol","genesis",
                 "checkpoint","decimals","status","brand"])
    if type(data["schema"]) is not int or data["schema"] != 1: fail("unknown schema")
    if not match(data["id"], r"[a-z][a-z0-9-]{1,47}") or p.stem != data["id"]: fail("invalid id")
    if not match(data["ticker"],r"[A-Z0-9]{2,12}"): fail("invalid ticker")
    if not isinstance(data["name"],str) or not 1 <= len(data["name"]) <= 60 or not data["name"].isprintable(): fail("invalid name")
    if not match(data["network"],r"[a-z0-9_-]{1,32}") or data["protocol"] != "utxo-rpc": fail("unsupported network/protocol")
    if not hash256(data["genesis"]) or (data["checkpoint"] != "" and not hash256(data["checkpoint"])): fail("invalid chain identity")
    if type(data["decimals"]) is not int or not 0 <= data["decimals"] <= 18: fail("invalid decimals")
    if data["status"] not in ("candidate","approved"): fail("invalid review status")
    brand=data["brand"]
    if data["status"]=="approved" and brand is None: fail("approved profile requires brand kit")
    if brand is not None:
        exact(brand,["logo","primary","accent","rights"])
        for color in ("primary","accent"):
            if not match(brand[color],r"#[0-9a-fA-F]{6}"): fail("invalid brand color")
        if not isinstance(brand["rights"],str) or not 1 <= len(brand["rights"]) <= 500 or not brand["rights"].isprintable(): fail("brand rights statement required")
        logo=brand["logo"]
        if not match(logo,r"brand/[a-z0-9-]+\.png") or logo != "brand/"+data["id"]+".png": fail("invalid local logo path")
        asset=(root/logo).resolve()
        if not asset.is_relative_to(root) or not asset.is_file() or asset.stat().st_size > 262144: fail("missing or oversized logo")
        raw=asset.read_bytes()
        if len(raw)<33 or raw[:8]!=b"\x89PNG\r\n\x1a\n" or raw[12:16]!=b"IHDR": fail("invalid PNG header")
        w,h=struct.unpack(">II",raw[16:24])
        if not 1<=w<=512 or not 1<=h<=512: fail("invalid logo size")
        # Native renderer must also fully decode/re-encode and validate PNG.
    return CoinProfile(data["id"],data["name"],data["ticker"],Evidence(data["genesis"],data["network"],data["protocol"],data["checkpoint"]),data["decimals"],data["status"],brand)

def approved_entries(profiles):
    seen=set(); ids=set(); result=[]
    for p in profiles:
        if p.id in ids: fail("duplicate profile id")
        ids.add(p.id)
        if p.status!="approved": continue
        if p.brand is None: fail("missing approved branding")
        if p.evidence in seen: fail("ambiguous approved chain identity")
        seen.add(p.evidence)
        result.append(RegistryEntry(p.ticker,p.evidence))
    return tuple(result)

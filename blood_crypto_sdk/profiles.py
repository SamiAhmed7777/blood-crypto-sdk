"""Offline, data-only candidate profile and brand-kit validation."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import json, re
from .branding import canonical_logo
from .core import Evidence, ExplorerError, RegistryEntry, valid_evidence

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
    logo_sha256: str | None = None
    canonical_logo_sha256: str | None = None

def load_profile(path, root):
    root = Path(root).resolve()
    p = Path(path).resolve()
    if not p.is_relative_to(root) or not p.is_file() or p.stat().st_size > 32768:
        fail("profile missing, outside registry or too large")
    def unique(pairs):
        result={}
        for k,v in pairs:
            if k in result: fail("duplicate JSON key")
            result[k]=v
        return result
    try:
        data = json.loads(p.read_text(encoding="utf-8"), object_pairs_hook=unique)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ExplorerError(400, "invalid profile JSON") from exc
    fields = ["schema","id","name","ticker","network","protocol","genesis",
              "checkpoint","decimals","status","brand"]
    if isinstance(data,dict) and data.get("protocol")=="evm-rpc": fields.append("chain_id")
    exact(data, fields)
    if type(data["schema"]) is not int or data["schema"] != 1: fail("unknown schema")
    if not match(data["id"], r"[a-z][a-z0-9-]{1,47}") or p.stem != data["id"]: fail("invalid id")
    if not match(data["ticker"],r"[A-Z0-9]{2,12}"): fail("invalid ticker")
    if not isinstance(data["name"],str) or not 1 <= len(data["name"]) <= 60 or not data["name"].isprintable(): fail("invalid name")
    evidence=Evidence(data["genesis"],data["network"],data["protocol"],data["checkpoint"],data.get("chain_id"))
    if not valid_evidence(evidence): fail("invalid chain identity or unsupported protocol")
    if type(data["decimals"]) is not int or not 0 <= data["decimals"] <= 18: fail("invalid decimals")
    if data["status"] not in ("candidate","approved"): fail("invalid review status")
    brand=data["brand"]
    logo_sha256 = canonical_logo_sha256 = None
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
        raw_logo = asset.read_bytes()
        canonical = canonical_logo(raw_logo)
        logo_sha256 = sha256(raw_logo).hexdigest()
        canonical_logo_sha256 = sha256(canonical).hexdigest()
        # Consumers must use canonical_logo output, not opaque input bytes.
    return CoinProfile(data["id"],data["name"],data["ticker"],evidence,data["decimals"],data["status"],brand,logo_sha256,canonical_logo_sha256)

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

"""Generate a candidate coin contribution without touching a node or wallet."""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
import re
import sys
import tempfile

from .branding import canonical_logo, MAX_FILE
from .core import ExplorerError
from .profiles import load_profile, approved_entries


def fail(message):
    raise ExplorerError(400, message)


def _publish(source, target):
    """Exclusive same-filesystem publication; never overwrite an existing file."""
    try:
        os.link(source, target)
    except FileExistsError as exc:
        raise ExplorerError(400, f"already exists: {target.name}") from exc


def _same_file(source, target):
    try:
        return os.path.samestat(source.stat(), target.lstat())
    except FileNotFoundError:
        return False


def _remove_own(source, target):
    if _same_file(source, target):
        target.unlink()


def create_candidate(root, *, profile_id, name, ticker, protocol, network,
                     genesis, decimals, checkpoint="", chain_id=None,
                     logo=None, primary=None, accent=None, rights=None):
    """Create a verified candidate manifest and optional canonical logo.

    No approval, activation, RPC, credentials, or private keys are involved.
    The registry is a local trusted maintainer checkout.
    """
    root = Path(root).resolve()
    if not root.is_dir():
        fail("registry directory does not exist")
    if not isinstance(profile_id, str) or not re.fullmatch(r"[a-z][a-z0-9-]{1,47}", profile_id):
        fail("invalid profile id")
    if protocol != "evm-rpc" and chain_id is not None:
        fail("chain id only applies to EVM")
    target = root / (profile_id + ".json")
    if target.exists() or target.is_symlink():
        fail("profile already exists")
    group = (logo, primary, accent, rights)
    if any(x is not None for x in group) and not all(x is not None for x in group):
        fail("logo, primary, accent and rights must be supplied together")
    brand = None
    image = None
    if logo is not None:
        logo = Path(logo)
        if not logo.is_file() or logo.stat().st_size > MAX_FILE:
            fail("missing or oversized source logo")
        image = canonical_logo(logo.read_bytes())
        brand = {"logo": f"brand/{profile_id}.png", "primary": primary,
                 "accent": accent, "rights": rights}
    data = dict(schema=1, id=profile_id, name=name, ticker=ticker, network=network,
                protocol=protocol, genesis=genesis, checkpoint=checkpoint,
                decimals=decimals, status="candidate", brand=brand)
    if protocol == "evm-rpc":
        data["chain_id"] = chain_id

    existing = [load_profile(p, root) for p in sorted(root.glob("*.json"))]
    approved_entries(existing)  # Reject a broken existing catalog.
    with tempfile.TemporaryDirectory(prefix=".candidate-", dir=root) as tmp:
        stage = Path(tmp)
        manifest = stage / target.name
        manifest.write_text(json.dumps(data, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
        if image is not None:
            staged_logo = stage / brand["logo"]
            staged_logo.parent.mkdir()
            staged_logo.write_bytes(image)
        candidate = load_profile(manifest, stage)
        if any(p.id == candidate.id or p.evidence == candidate.evidence for p in existing):
            fail("profile id or chain identity already exists")
        if image is None:
            _publish(manifest, target)
            return target
        brand_dir = root / "brand"
        if brand_dir.is_symlink():
            fail("brand directory cannot be a symbolic link")
        try:
            brand_dir.mkdir(exist_ok=True)
        except OSError as exc:
            raise ExplorerError(400, "brand directory unavailable") from exc
        asset = root / brand["logo"]
        # Publish asset first; a manifest never becomes visible with a missing
        # logo. Any failed manifest publication rolls back only our own asset.
        _publish(staged_logo, asset)
        try:
            _publish(manifest, target)
        except BaseException:
            # If the atomic link completed before an interruption, the
            # manifest and asset are already consistent; preserve both.
            if not _same_file(manifest, target):
                _remove_own(staged_logo, asset)
            raise
    return target


def main(argv=None):
    parser = ArgumentParser(description="Create a candidate coin profile, never approve or activate")
    parser.add_argument("--registry", default="profiles", type=Path)
    for flag in ("id", "name", "ticker", "network", "genesis"):
        parser.add_argument("--"+flag, required=True)
    parser.add_argument("--protocol", required=True, choices=("utxo-rpc","evm-rpc","solana-rpc"))
    parser.add_argument("--decimals", required=True, type=int)
    parser.add_argument("--checkpoint", default="")
    parser.add_argument("--chain-id", type=int)
    parser.add_argument("--logo", type=Path)
    for flag in ("primary","accent","rights"):
        parser.add_argument("--"+flag)
    args = parser.parse_args(argv)
    options = vars(args)
    root = options.pop("registry")
    options["profile_id"] = options.pop("id")
    try:
        result = create_candidate(root, **options)
    except (ExplorerError, OSError, ValueError) as exc:
        print(f"Candidate rejected: {exc}", file=sys.stderr)
        return 1
    print(f"Created {result.name} as candidate only. Run check_profiles, add source and test evidence, and open a PR for review.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

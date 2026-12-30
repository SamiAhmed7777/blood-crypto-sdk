"""Offline contributor check: python -m blood_crypto_sdk.check_profiles profiles."""
from argparse import ArgumentParser
from pathlib import Path
import sys

from .core import ExplorerError
from .profiles import load_profile, approved_entries


def main(argv=None):
    parser = ArgumentParser(description="Validate coin manifest and local logo files")
    parser.add_argument("registry", nargs="?", default="profiles", type=Path)
    args = parser.parse_args(argv)
    root = args.registry
    if not root.is_dir():
        print("Registry directory does not exist.", file=sys.stderr)
        return 1
    paths = sorted(root.glob("*.json"))
    if not paths:
        print("No coin manifests found.", file=sys.stderr)
        return 1
    profiles = []
    try:
        for path in paths:
            try:
                profiles.append(load_profile(path, root))
            except ExplorerError as exc:
                print(f"{path.name}: {exc}", file=sys.stderr)
                return 1
        approved = approved_entries(profiles)
    except (ExplorerError, OSError) as exc:
        print(f"Registry rejected: {exc}", file=sys.stderr)
        return 1
    for p in profiles:
        print(f"{p.id}: {p.status} ({p.ticker}, {p.evidence.network})")
        if p.brand is not None:
            print(f"  logo SHA256: {p.logo_sha256}; canonical PNG SHA256: {p.canonical_logo_sha256}")
    print(f"{len(profiles)} valid manifests; {len(approved)} approved; no wallet activation performed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Generate a candidate coin contribution without touching a node or wallet."""
from argparse import ArgumentParser
from contextlib import contextmanager
import errno
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import time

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


@contextmanager
def _registry_lock(root, timeout=10):
    """Serialize cooperating generators for this local checkout, crash safely.

    Never unlink the lock file: waiting processes must lock the same inode.
    Manual edits and other tools must not run concurrently with generation.
    """
    path = root / ".candidate.lock"
    if path.is_symlink():
        fail("registry lock cannot be a symbolic link")
    fd = os.open(path, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
    locked = False
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode) or not os.path.samestat(os.fstat(fd), path.lstat()):
            fail("registry lock is not a regular local file")
        if os.name == "posix":
            import fcntl
            acquire = lambda: fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            release = lambda: fcntl.flock(fd, fcntl.LOCK_UN)
        elif os.name == "nt":
            import msvcrt
            acquire = lambda: msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            release = lambda: msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        else:
            fail("this platform has no supported registry lock")
        deadline = time.monotonic() + timeout
        while not locked:
            try:
                os.lseek(fd, 0, os.SEEK_SET)
                acquire()
                locked = True
            except OSError as exc:
                if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                    raise
                if time.monotonic() >= deadline:
                    fail("registry busy; retry after the other generator finishes")
                time.sleep(0.05)
        yield
    finally:
        try:
            if locked:
                os.lseek(fd, 0, os.SEEK_SET)
                release()
        finally:
            os.close(fd)


def _regular(path, max_size):
    try:
        info = path.lstat()
        return stat.S_ISREG(info.st_mode) and info.st_size <= max_size
    except FileNotFoundError:
        return False


def _recover_asset(root, manifest, staged_logo, asset):
    """Prove exact interrupted publication; never adopt an unrelated logo."""
    if not _regular(asset, MAX_FILE) or asset.read_bytes() != staged_logo.read_bytes():
        fail(f"already exists: {asset.name}; existing asset preserved")
    matches = []
    for old in root.glob(".candidate-*"):
        if old == manifest.parent or old.is_symlink() or not old.is_dir():
            continue
        old_logo = old / "brand" / asset.name
        old_manifest = old / manifest.name
        if old_logo.parent.is_symlink() or not _regular(old_logo, MAX_FILE) or not _regular(old_manifest, 32768):
            continue
        if (old_manifest.read_bytes() == manifest.read_bytes()
                and _same_file(old_logo, asset)):
            matches.append((old_manifest, old_logo))
    if len(matches) != 1:
        fail(f"already exists: {asset.name}; no unique matching interrupted transaction")
    return matches[0]


def _clean_recovered(old_manifest, old_logo):
    """After successful commit, remove only the proven private staging links."""
    stage, brand = old_manifest.parent, old_logo.parent
    try:
        if set(stage.iterdir()) == {old_manifest, brand} and set(brand.iterdir()) == {old_logo}:
            old_manifest.unlink()
            old_logo.unlink()
            brand.rmdir()
            stage.rmdir()
    except OSError:
        # A committed manifest remains valid; a leftover staging directory
        # is ignored by the registry and never justifies deleting an asset.
        pass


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

    with _registry_lock(root):
        return _create_locked(root, data, image)


def _create_locked(root, data, image):
    target = root / (data["id"] + ".json")
    if target.exists() or target.is_symlink():
        fail("profile already exists")
    brand = data["brand"]
    existing = [load_profile(p, root) for p in sorted(root.glob("*.json"))]
    approved_entries(existing)  # Reject a broken existing catalog.
    with tempfile.TemporaryDirectory(prefix=".candidate-", dir=root) as tmp:
        stage = Path(tmp)
        manifest = stage / target.name
        manifest.write_text(json.dumps(data, indent=2, ensure_ascii=False)+"\n", encoding="utf-8", newline="\n")
        if image is not None:
            staged_logo = stage / brand["logo"]
            staged_logo.parent.mkdir()
            staged_logo.write_bytes(image)
        candidate = load_profile(manifest, stage)
        if any(p.id == candidate.id or p.evidence == candidate.evidence for p in existing):
            fail("profile id or chain identity already exists")
        if image is None:
            orphan = root / "brand" / (data["id"] + ".png")
            if orphan.exists() or orphan.is_symlink():
                fail("existing logo must be reconciled before an unbranded candidate")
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
        recovered = None
        if asset.exists() or asset.is_symlink():
            recovered = _recover_asset(root, manifest, staged_logo, asset)
        try:
            if recovered is None:
                _publish(staged_logo, asset)
            _publish(manifest, target)
        except BaseException:
            # If the atomic link completed before an interruption, the
            # manifest and asset are already consistent; preserve both.
            if recovered is None and not _same_file(manifest, target):
                _remove_own(staged_logo, asset)
            raise
        if recovered is not None:
            _clean_recovered(*recovered)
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

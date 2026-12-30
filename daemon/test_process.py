"""Black-box checks of the compiled daemon. Pass its path as argument 1."""
import hashlib
import json
from pathlib import Path
import random
import select
import struct
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
EXE = Path(__file__).with_name("blood-daemon")
BTC, MAZA, REG = "bitcoin-main", "mazacoin-main", "mazacoin-regtest"


def genesis(root, time, bits, nonce):
    return struct.pack("<I32s32sIII", 1, bytes(32), bytes.fromhex(root)[::-1], time, bits, nonce)


HEADERS = {
    BTC: genesis("4a5e1e4baab89f3a32518a88c31bc87f618f76673e2cc77ab2127b7afdeda33b",
                 1231006505, 0x1D00FFFF, 2083236893),
    MAZA: genesis("62d496378e5834989dd9594cfc168dbb76f84a39bbda18286cddc7d1d1589f4f",
                  1390747675, 0x1E0FFFF0, 2091390249),
    REG: genesis("62d496378e5834989dd9594cfc168dbb76f84a39bbda18286cddc7d1d1589f4f",
                 1390748221, 0x207FFFFF, 4),
}


def block_id(header):
    return hashlib.sha256(hashlib.sha256(header).digest()).digest()[::-1].hex()


def start(net):
    return f"open {net} {HEADERS[net].hex()}"


def tip(h, header):
    return f"OBSERVED {h} {block_id(header)}"


def append(h, header):
    return f"append {h} {block_id(header)} {header.hex()}"


def child(parent, seed):
    rng = random.Random(seed)
    return rng.randbytes(4) + bytes.fromhex(block_id(parent))[::-1] + rng.randbytes(44)


def run(*lines):
    data = b"".join((s.encode() if isinstance(s, str) else s) + b"\n" for s in lines)
    p = subprocess.run([EXE], input=data, capture_output=True, timeout=10, check=True)
    return p.stdout.decode().splitlines()


class DaemonTests(unittest.TestCase):
    def test_pinned_genesis_and_manifest_agree(self):
        for net, header in HEADERS.items():
            manifest = json.loads((ROOT / "profiles" / (net + ".json")).read_text())
            self.assertEqual(block_id(header), manifest["genesis"])
            self.assertEqual(run(start(net), "tip"), [tip(0, header)] * 2)

    def test_maza_genesis_transaction_and_conflicting_regtest_constant(self):
        # The pinned constructor uses the same coinbase for both networks.
        timestamp = b"February 5, 2014: The Black Hills are not for sale - 1868 Is The LAW!"
        script = bytes.fromhex("04ffff001d0104") + bytes([len(timestamp)]) + timestamp
        output = bytes.fromhex("4104678afdb0fe5548271967f1a67130b7105cd6a828e03909a67962e0"
                               "ea1f61deb649f6bc3f4cef38c4f35504e51ec112de5c384df7ba0b8d578a4c702b6bf11d5fac")
        tx = (struct.pack("<IB", 1, 1) + bytes(32) + bytes.fromhex("ffffffff") +
              bytes([len(script)]) + script + bytes.fromhex("ffffffff01") +
              struct.pack("<QB", 5000 * 100000000, len(output)) + output + bytes(4))
        for net in (MAZA, REG):
            self.assertEqual(block_id(tx), HEADERS[net][36:68][::-1].hex())
        conflicting = genesis("e0028eb9648db56b1ac77cf090b99048a8007e2bb64b68f092c03c7f56a662c7",
                              1390748221, 0x207FFFFF, 4)
        self.assertEqual(block_id(conflicting),
                         "263b6254bc649e805dd4c4b3192cde6060e699c45804324db3a34c2a529c977d")
        self.assertEqual(run(f"open {REG} {conflicting.hex()}", "tip"), ["ERR genesis", "ERR unbound"])

    def test_cross_network_and_binding(self):
        for net in HEADERS:
            for other, header in HEADERS.items():
                if net == other:
                    continue
                self.assertEqual(run(f"open {net} {header.hex()}", "tip", start(net), start(other), "tip"),
                                 ["ERR genesis", "ERR unbound", tip(0, HEADERS[net]),
                                  "ERR bound", tip(0, HEADERS[net])])

    def test_atomic_rejection_and_branch_switch(self):
        g = HEADERS[REG]
        a, b, wrong = child(g, 1), child(g, 2), child(HEADERS[MAZA], 3)
        bad = append(1, a).replace(block_id(a), block_id(b))
        lines = [start(REG), bad, append(1, wrong), append(2, a), "tip",
                 append(1, a), append(1, a), append(2, b), f"pop {block_id(b)}",
                 "tip", f"pop {block_id(a)}", f"pop {block_id(g)}", append(1, b), "tip"]
        self.assertEqual(run(*lines), [tip(0, g), "ERR hash", "ERR parent", "ERR height", tip(0, g),
                         tip(1, a), "ERR height", "ERR parent", "ERR stale", tip(1, a),
                         tip(0, g), "ERR genesis", tip(1, b), tip(1, b)])

    def test_bad_width_encoding_and_overflow(self):
        raw = HEADERS[BTC].hex()
        bad = [raw[:-2], raw + "00", raw.upper(), raw[:-1] + "g"]
        self.assertEqual(run(*(f"open {BTC} {x}" for x in bad), "tip"),
                         ["ERR header"] * 4 + ["ERR unbound"])
        self.assertEqual(run(start(REG), "subsidy 9610", "subsidy -1", "subsidy 2147483648",
                             "subsidy 18446744073709551616", "tip "),
                         [tip(0, HEADERS[REG]), "ERR range", "ERR height", "ERR height",
                          "ERR height", "ERR syntax"])

    def test_line_boundaries_and_recovery(self):
        self.assertEqual(run(start(MAZA), b"a" * 10000, b"tip\x00", b"\xff", b"", "tip"),
                         [tip(0, HEADERS[MAZA]), "ERR size", "ERR syntax", "ERR syntax",
                          "ERR syntax", tip(0, HEADERS[MAZA])])
        self.assertEqual(subprocess.check_output([EXE], input=start(BTC).encode(), timeout=5),
                         b"ERR truncated\n")

    def test_streaming_before_eof(self):
        with subprocess.Popen([EXE], stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0) as p:
            try:
                for line in (start(REG), "tip"):
                    p.stdin.write(line[:3].encode())
                    p.stdin.write(line[3:].encode() + b"\n")
                    self.assertTrue(select.select([p.stdout], [], [], 5)[0])
                    self.assertEqual(p.stdout.readline().decode(), tip(0, HEADERS[REG]) + "\n")
            finally:
                p.stdin.close()
                p.wait(timeout=5)
        self.assertEqual(p.returncode, 0)

    def test_reference_subsidy_vectors(self):
        for net, h, atoms in [(BTC, 210000, 2500000000), (MAZA, 1050000, 50000000000),
                              (REG, 160, 50000000000), (MAZA, 160, 500000000000)]:
            self.assertEqual(run(start(net), f"subsidy {h}")[-1], f"BASE {atoms}")

    def test_fragmented_stream_differential(self):
        for net, parent in HEADERS.items():
            lines, expected = [start(net)], [tip(0, parent)]
            for i in range(1, 257):
                parent = child(parent, i)
                lines.append(append(i, parent))
                expected.append(tip(i, parent))
            self.assertEqual(run(*lines), expected)


if __name__ == "__main__":
    if len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
        EXE = Path(sys.argv.pop(1)).resolve()
    unittest.main()

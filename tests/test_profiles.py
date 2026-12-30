import json, tempfile, unittest, struct, zlib
import contextlib, io, hashlib
from blood_crypto_sdk.branding import SIGNATURE, _chunk, canonical_logo
from pathlib import Path
from blood_crypto_sdk.core import ExplorerError
from blood_crypto_sdk.profiles import load_profile, approved_entries

class Profiles(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        self.p=self.root/"test-main.json"
        self.data=dict(schema=1,id="test-main",name="Example",ticker="EX",network="main",protocol="utxo-rpc",genesis="a"*64,checkpoint="",decimals=8,status="candidate",brand=None)
    def tearDown(self): self.tmp.cleanup()
    def load(self):
        self.p.write_text(json.dumps(self.data)); return load_profile(self.p,self.root)
    def brand(self):
        (self.root/"brand").mkdir(exist_ok=True)
        # Synthetic complete renderable RGB image.
        png=SIGNATURE+_chunk(b"IHDR",struct.pack(">IIBBBBB",2,2,8,2,0,0,0))+_chunk(b"IDAT",zlib.compress(b"\x00"+b"\x12\x34\x56"*2+b"\x00"+b"\x12\x34\x56"*2))+_chunk(b"IEND",b"")
        (self.root/"brand/test-main.png").write_bytes(png)
        self.data["brand"]={"logo":"brand/test-main.png","primary":"#123456","accent":"#abcdef","rights":"fixture only"}
    def test_candidate_never_approved(self): self.assertEqual(approved_entries([self.load()]),())
    def test_approved_requires_brand(self):
        self.data["status"]="approved"
        with self.assertRaises(ExplorerError): self.load()
    def test_brand_profile(self):
        self.brand(); self.data["status"]="approved"
        self.assertEqual(approved_entries([self.load()])[0].coin,"EX")
    def test_branded_digest_report(self):
        self.brand()
        image=self.root/"brand/test-main.png"
        stream=zlib.compress(b"\0\x12\x34\x56")
        image.write_bytes(SIGNATURE+_chunk(b"IHDR",struct.pack(">IIBBBBB",1,1,8,2,0,0,0))+_chunk(b"IDAT",stream[:2])+_chunk(b"IDAT",stream[2:])+_chunk(b"IEND",b""))
        p=self.load()
        raw=(self.root/p.brand["logo"]).read_bytes()
        self.assertEqual(p.logo_sha256,hashlib.sha256(raw).hexdigest())
        self.assertEqual(p.canonical_logo_sha256,hashlib.sha256(canonical_logo(raw)).hexdigest())
        self.assertNotEqual(p.logo_sha256,p.canonical_logo_sha256)
        from blood_crypto_sdk.check_profiles import main
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main([str(self.root)]),0)
        self.assertIn("logo SHA256: "+p.logo_sha256,out.getvalue())
        self.assertIn("canonical PNG SHA256: "+p.canonical_logo_sha256,out.getvalue())
    def test_remote_asset_rejected(self):
        self.brand(); self.data["brand"]["logo"]="https://example.com/logo.png"
        with self.assertRaises(ExplorerError): self.load()
    def test_css_rejected(self):
        self.brand(); self.data["brand"]["accent"]="url(foo)"
        with self.assertRaises(ExplorerError): self.load()
    def test_no_rights_rejected(self):
        self.brand(); self.data["brand"]["rights"]=""
        with self.assertRaises(ExplorerError): self.load()
    def test_duplicate_profile_rejected(self):
        p=self.load()
        with self.assertRaises(ExplorerError): approved_entries([p,p])
    def test_bad_genesis_rejected(self):
        self.data["genesis"]="bad"
        with self.assertRaises(ExplorerError): self.load()
    def test_extra_field_rejected(self):
        self.data["autostart"]=True
        with self.assertRaises(ExplorerError): self.load()
    def test_btc_ltc_candidates(self):
        root=Path(__file__).resolve().parents[1]/"profiles"
        profiles=[load_profile(p,root) for p in root.glob("*.json")]
        self.assertEqual({p.ticker for p in profiles},{"BTC","LTC","DOGE","ETH","SOL","MAZA"})
        self.assertFalse(approved_entries(profiles))

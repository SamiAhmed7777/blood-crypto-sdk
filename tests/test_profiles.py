import json, tempfile, unittest, struct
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
        # Synthetic header for offline validation, not a renderable logo.
        (self.root/"brand/test-main.png").write_bytes(b"\x89PNG\r\n\x1a\n"+b"\x00\x00\x00\x0dIHDR"+struct.pack(">II",32,32)+b"\x00"*9)
        self.data["brand"]={"logo":"brand/test-main.png","primary":"#123456","accent":"#abcdef","rights":"fixture only"}
    def test_candidate_never_approved(self): self.assertEqual(approved_entries([self.load()]),())
    def test_approved_requires_brand(self):
        self.data["status"]="approved"
        with self.assertRaises(ExplorerError): self.load()
    def test_brand_profile(self):
        self.brand(); self.data["status"]="approved"
        self.assertEqual(approved_entries([self.load()])[0].coin,"EX")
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

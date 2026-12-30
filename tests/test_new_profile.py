import contextlib
import io
import json
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

from blood_crypto_sdk.branding import SIGNATURE, _chunk, canonical_logo
from blood_crypto_sdk.core import ExplorerError
from blood_crypto_sdk.new_profile import create_candidate, main, _publish
from blood_crypto_sdk.profiles import load_profile, approved_entries
from blood_crypto_sdk.check_profiles import main as check


class NewProfile(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/"profiles"
        self.root.mkdir()
        self.options=dict(profile_id="example-main",name="Example",ticker="EX",protocol="utxo-rpc",
                          network="main",genesis="a"*64,decimals=8)
        self.logo=Path(self.tmp.name)/"logo.png"
        self.logo.write_bytes(SIGNATURE+_chunk(b"IHDR",struct.pack(">IIBBBBB",1,1,8,6,0,0,0))+_chunk(b"IDAT",zlib.compress(b"\0\x11\x22\x33\x44"))+_chunk(b"IEND",b""))
        self.brand=dict(logo=self.logo,primary="#123456",accent="#abcdef",rights="synthetic fixture license")
    def create(self,**kwargs):
        return create_candidate(self.root,**{**self.options,**kwargs})
    def test_utxo_candidate(self):
        path=self.create()
        p=load_profile(path,self.root)
        self.assertEqual((p.status,p.ticker,p.decimals),("candidate","EX",8))
        self.assertEqual(approved_entries([p]),())
    def test_logo_and_manifest(self):
        path=self.create(**self.brand)
        p=load_profile(path,self.root)
        self.assertEqual(p.brand["logo"],"brand/example-main.png")
        self.assertEqual((self.root/p.brand["logo"]).read_bytes(), canonical_logo(self.logo.read_bytes()))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(check([str(self.root)]),0)
    def test_evm_requires_chain_id(self):
        with self.assertRaises(ExplorerError):
            self.create(protocol="evm-rpc",decimals=18)
        p=load_profile(self.create(protocol="evm-rpc",chain_id=123,decimals=18),self.root)
        self.assertEqual(p.evidence.chain_id,123)
    def test_solana_profile(self):
        p=load_profile(self.create(protocol="solana-rpc",genesis="1"*32,decimals=9),self.root)
        self.assertEqual(p.evidence.protocol,"solana-rpc")
    def test_utxo_chain_id_rejected(self):
        with self.assertRaises(ExplorerError): self.create(chain_id=1)
    def test_no_overwrite(self):
        p=self.create(); before=p.read_bytes()
        with self.assertRaises(ExplorerError): self.create(name="Other")
        self.assertEqual(p.read_bytes(),before)
    def test_duplicate_evidence_rejected(self):
        self.create()
        with self.assertRaises(ExplorerError):
            self.create(profile_id="other-main",ticker="OTH")
        self.assertFalse((self.root/"other-main.json").exists())
    def test_invalid_fields_leave_no_manifest(self):
        for kwargs in (dict(profile_id="../escape"),dict(decimals=True),dict(genesis="bad"),dict(ticker="ex")):
            with self.assertRaises(ExplorerError): self.create(**kwargs)
        self.assertEqual(list(self.root.iterdir()),[])
    def test_partial_brand_or_invalid_image(self):
        with self.assertRaises(ExplorerError): self.create(logo=self.logo)
        self.logo.write_bytes(b"invalid")
        with self.assertRaises(ExplorerError): self.create(**self.brand)
        self.assertEqual(list(self.root.iterdir()),[])
    def test_asset_collision_no_overwrite(self):
        d=self.root/"brand"; d.mkdir(); asset=d/"example-main.png"; asset.write_bytes(b"prior")
        with self.assertRaises(ExplorerError): self.create(**self.brand)
        self.assertEqual(asset.read_bytes(),b"prior")
        self.assertFalse((self.root/"example-main.json").exists())
    def test_manifest_race_rolls_back_asset(self):
        def race(src,target):
            if target.suffix==".json":
                target.write_text("rival")
            return _publish(src,target)
        with patch("blood_crypto_sdk.new_profile._publish",side_effect=race),self.assertRaises(ExplorerError):
            self.create(**self.brand)
        self.assertEqual((self.root/"example-main.json").read_text(),"rival")
        self.assertFalse((self.root/"brand/example-main.png").exists())
    def test_interrupt_after_manifest_link_preserves_both(self):
        def interrupted(src,target):
            _publish(src,target)
            if target.suffix==".json":
                raise KeyboardInterrupt()
        with patch("blood_crypto_sdk.new_profile._publish",side_effect=interrupted),self.assertRaises(KeyboardInterrupt):
            self.create(**self.brand)
        self.assertEqual(load_profile(self.root/"example-main.json",self.root).status,"candidate")
    def test_symbolic_brand_dir_rejected(self):
        outside=Path(self.tmp.name)/"outside"; outside.mkdir()
        (self.root/"brand").symlink_to(outside,target_is_directory=True)
        with self.assertRaises(ExplorerError): self.create(**self.brand)
        self.assertEqual(list(outside.iterdir()),[])
    def test_cli(self):
        args=["--registry",str(self.root),"--id","example-main","--name","Example","--ticker","EX",
              "--protocol","utxo-rpc","--network","main","--genesis","a"*64,"--decimals","8"]
        with contextlib.redirect_stdout(io.StringIO()) as out,contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(args),0)
            self.assertEqual(main(args),1)
        self.assertIn("candidate only",out.getvalue())
        self.assertEqual(json.loads((self.root/"example-main.json").read_text())["status"],"candidate")

import contextlib
import io
import json
import subprocess
import sys
import struct
import tempfile
import time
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
        self.assertFalse([p for p in self.root.iterdir() if p.name != ".candidate.lock"])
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
    def test_interrupt_after_logo_link_rolls_back_owned_logo(self):
        def interrupted(src,target):
            _publish(src,target)
            if target.suffix==".png":
                raise KeyboardInterrupt()
        with patch("blood_crypto_sdk.new_profile._publish",side_effect=interrupted),self.assertRaises(KeyboardInterrupt):
            self.create(**self.brand)
        self.assertFalse((self.root/"brand/example-main.png").exists())
        self.assertFalse((self.root/"example-main.json").exists())
        self.assertTrue(self.create(**self.brand).is_file())
    def test_symlink_lock_refused(self):
        outside=Path(self.tmp.name)/"unrelated"; outside.write_text("preserve")
        try:
            (self.root/".candidate.lock").symlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest("symlink not supported in this test environment")
        with self.assertRaises(ExplorerError): self.create()
        self.assertEqual(outside.read_text(),"preserve")
    def test_process_death_after_logo_recovers_exact_input(self):
        script = """
import json, os, sys
from pathlib import Path
from unittest.mock import patch
from blood_crypto_sdk.new_profile import create_candidate, _publish
def die(src, target):
    _publish(src, target)
    if target.suffix == '.png':
        os._exit(73)
with patch('blood_crypto_sdk.new_profile._publish', side_effect=die):
    create_candidate(Path(sys.argv[1]), **json.loads(sys.argv[2]))
"""
        opts = {**self.options, **self.brand, "logo": str(self.logo)}
        result = subprocess.run([sys.executable,"-c",script,str(self.root),json.dumps(opts)], timeout=15)
        self.assertEqual(result.returncode,73)
        asset = self.root/"brand/example-main.png"
        self.assertEqual(asset.read_bytes(),canonical_logo(self.logo.read_bytes()))
        self.assertFalse((self.root/"example-main.json").exists())
        self.assertEqual(len(list(self.root.glob(".candidate-*"))),1)
        # Neither an altered manifest nor an unbranded retry may claim this asset.
        with self.assertRaises(ExplorerError): self.create(**self.brand,name="Different")
        with self.assertRaises(ExplorerError): self.create()
        self.assertEqual(load_profile(self.create(**self.brand),self.root).status,"candidate")
        self.assertFalse(list(self.root.glob(".candidate-*")))
        self.assertEqual(asset.read_bytes(),canonical_logo(self.logo.read_bytes()))
    def test_matching_unproven_asset_still_rejected(self):
        d=self.root/"brand"; d.mkdir()
        asset=d/"example-main.png"; asset.write_bytes(canonical_logo(self.logo.read_bytes()))
        with self.assertRaises(ExplorerError): self.create(**self.brand)
        self.assertEqual(asset.read_bytes(),canonical_logo(self.logo.read_bytes()))
    def test_two_processes_serialize_duplicate_identity_check(self):
        script = """
import json, sys, time
from pathlib import Path
from unittest.mock import patch
from blood_crypto_sdk.core import ExplorerError
from blood_crypto_sdk.new_profile import create_candidate, _publish
root, opts, mode, ready, release, started = sys.argv[1:]
Path(started).touch()
def hold(src, target):
    if mode == 'hold':
        Path(ready).touch()
        deadline=time.monotonic()+8
        while not Path(release).exists():
            if time.monotonic()>=deadline: raise TimeoutError('test release')
            time.sleep(.02)
    _publish(src,target)
try:
    with patch('blood_crypto_sdk.new_profile._publish', side_effect=hold):
        create_candidate(Path(root), **json.loads(opts))
except ExplorerError as exc:
    print(exc)
    sys.exit(2)
"""
        tmp=Path(self.tmp.name); ready=tmp/"ready"; release=tmp/"release"
        def launch(opts,mode,started):
            return subprocess.Popen([sys.executable,"-c",script,str(self.root),json.dumps(opts),mode,str(ready),str(release),str(started)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        def wait_file(path):
            deadline=time.monotonic()+5
            while not path.exists() and time.monotonic()<deadline: time.sleep(.02)
            self.assertTrue(path.exists(),str(path))
        a=launch(self.options,"hold",tmp/"started-a"); b=None
        try:
            wait_file(ready)
            b=launch({**self.options,"profile_id":"other-main","ticker":"OTH"},"other",tmp/"started-b")
            wait_file(tmp/"started-b")
            time.sleep(.2)
            self.assertIsNone(b.poll())
            self.assertFalse(list(self.root.glob("*.json")))
            release.touch()
            aout,aerr=a.communicate(timeout=12); bout,berr=b.communicate(timeout=12)
            self.assertEqual(a.returncode,0,aout+aerr)
            self.assertEqual(b.returncode,2,bout+berr)
            self.assertIn("chain identity already exists",bout)
            self.assertEqual([p.name for p in self.root.glob("*.json")],["example-main.json"])
        finally:
            release.touch()
            for proc in (a,b):
                if proc is not None:
                    if proc.poll() is None: proc.kill()
                    proc.communicate(timeout=5)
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

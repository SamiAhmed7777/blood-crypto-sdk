import unittest
from pathlib import Path
from blood_crypto_sdk.core import Evidence, RegistryEntry, ExplorerError, classify, base58_bytes
from blood_crypto_sdk.profiles import load_profile,approved_entries
from blood_crypto_sdk.solana import evidence, MAIN_GENESIS,balance_request,balance_response,account_request,request
from blood_crypto_sdk.lightning import bind,read_request

ROOT=Path(__file__).resolve().parents[1]/"profiles"
A="1"*32
BTC=Evidence("a"*64,"regtest","utxo-rpc")
NODE="02"+"a"*64

class Families(unittest.TestCase):
    def test_all_founding_candidates(self):
        p=[load_profile(f,ROOT) for f in ROOT.glob("*.json")]
        self.assertEqual({x.ticker for x in p},{"BTC","LTC","DOGE","ETH","SOL","MAZA"})
        self.assertEqual(approved_entries(p),())
    def test_maza_networks_distinct(self):
        m=load_profile(ROOT/"mazacoin-main.json",ROOT)
        r=load_profile(ROOT/"mazacoin-regtest.json",ROOT)
        self.assertNotEqual(m.evidence,r.evidence)
    def test_evm_chainid_not_optional(self):
        p=load_profile(ROOT/"ethereum-main.json",ROOT)
        with self.assertRaises(ExplorerError): classify(Evidence(p.evidence.genesis,"main","evm-rpc"),[])
    def test_evm_chainid_disambiguates_genesis(self):
        p=load_profile(ROOT/"ethereum-main.json",ROOT)
        other=Evidence(p.evidence.genesis,"main","evm-rpc",chain_id=61)
        self.assertEqual(classify(other,[RegistryEntry("ETH",p.evidence)]).state,"generic")
    def test_solana_full_genesis(self):
        self.assertEqual(len(base58_bytes(MAIN_GENESIS,32)),32)
        p=load_profile(ROOT/"solana-main.json",ROOT)
        self.assertEqual(evidence(MAIN_GENESIS),p.evidence)
        self.assertEqual(classify(p.evidence,[RegistryEntry("SOL",p.evidence)]).label,"SOL")
    def test_solana_truncated_genesis_rejected(self):
        with self.assertRaises(ExplorerError): evidence(MAIN_GENESIS[:32])
    def test_unknown_solana(self):
        self.assertEqual(classify(evidence(A),[]).state,"generic")
    def test_solana_payload_finalized(self):
        q=balance_request(A,7)
        self.assertEqual(q["params"][1],{"commitment":"finalized","minContextSlot":7})
        self.assertEqual(account_request(A)["method"],"getAccountInfo")
    def test_solana_no_send(self):
        with self.assertRaises(ExplorerError): request("sendTransaction")
    def test_solana_exact_balance(self):
        r={"jsonrpc":"2.0","id":1,"result":{"context":{"slot":10},"value":2**64-1}}
        self.assertEqual(balance_response(r,min_slot=10)["lamports"],2**64-1)
        with self.assertRaises(ExplorerError): balance_response(r,min_slot=11)
    def test_solana_rpc_failure_not_zero(self):
        for r in [{"jsonrpc":"2.0","id":1,"error":{"code":-1}},{"jsonrpc":"2.0","id":1,"result":{"context":{"slot":1},"value":False}}]:
            with self.assertRaises(ExplorerError): balance_response(r)
    def lnd(self):
        return {"identity_pubkey":NODE,"chains":[{"chain":"bitcoin","network":"regtest"}],"synced_to_chain":True}
    def test_lightning_requires_opt_in(self):
        with self.assertRaises(ExplorerError): bind(self.lnd(),"lnd",BTC,verified_coin="BTC")
    def test_lightning_read_only(self):
        b=bind(self.lnd(),"lnd",BTC,True,"BTC")
        self.assertEqual(read_request(b,"balance"),{"method":"GET","path":"/v1/balance/channels"})
        with self.assertRaises(ExplorerError): read_request(b,"pay")
    def test_lightning_chain_mismatch(self):
        with self.assertRaises(ExplorerError): bind(self.lnd(),"lnd",Evidence("a"*64,"main","utxo-rpc"),True,"BTC")
        with self.assertRaises(ExplorerError): bind(self.lnd(),"lnd",BTC,True,"MAZA")
    def test_lightning_unsynced(self):
        i=self.lnd();i["synced_to_chain"]=False
        with self.assertRaises(ExplorerError): bind(i,"lnd",BTC,True,"BTC")
    def test_cln(self):
        b=bind({"id":NODE,"network":"regtest"},"cln",BTC,True,"BTC")
        self.assertEqual(read_request(b,"balance")["method"],"listfunds")

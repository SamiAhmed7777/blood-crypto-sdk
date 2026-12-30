import json, unittest, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from blood_crypto_sdk.core import Evidence, ExplorerError, RegistryEntry
from blood_crypto_sdk.rpc import LoopbackRPC,probe
from blood_crypto_sdk.solana import MAIN_GENESIS

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        req=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.calls.append(req["method"])
        if req["method"] in self.server.methods:
            result=self.server.methods[req["method"]]
            out={"jsonrpc":"2.0","id":req["id"],"result":result}
        else:
            out={"jsonrpc":"2.0","id":req["id"],"error":{"code":-32601}}
        data=json.dumps(out).encode()
        self.send_response(200);self.end_headers();self.wfile.write(data)
    def log_message(self,*args): pass

class RPC(unittest.TestCase):
    def setUp(self):
        self.server=HTTPServer(("127.0.0.1",0),Handler)
        self.server.methods={};self.server.calls=[]
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.rpc=LoopbackRPC("http://127.0.0.1:"+str(self.server.server_port))
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join()
    def test_utxo_probe(self):
        g="a"*64
        self.server.methods={"getblockchaininfo":{"chain":"regtest"},"getblockhash":g}
        out=probe(self.rpc,[RegistryEntry("MAZA",Evidence(g,"regtest","utxo-rpc"))])
        self.assertEqual(out.label,"MAZA")
        self.assertEqual(self.server.calls,["getblockchaininfo","getblockhash"])
    def test_evm_probe(self):
        g="b"*64
        self.server.methods={"eth_chainId":"0x1","eth_getBlockByNumber":{"number":"0x0","hash":"0x"+g}}
        out=probe(self.rpc,[RegistryEntry("ETH",Evidence(g,"main","evm-rpc",chain_id=1))])
        self.assertEqual(out.label,"ETH")
    def test_solana_probe(self):
        self.server.methods={"getGenesisHash":MAIN_GENESIS}
        out=probe(self.rpc,[RegistryEntry("SOL",Evidence(MAIN_GENESIS,"main","solana-rpc"))])
        self.assertEqual(out.label,"SOL")
        self.assertEqual(self.server.calls,["getblockchaininfo","eth_chainId","getGenesisHash"])
    def test_invalid_utxo_does_not_fallback(self):
        self.server.methods={"getblockchaininfo":{},"eth_chainId":"0x1"}
        with self.assertRaises(ExplorerError): probe(self.rpc,[])
        self.assertEqual(self.server.calls,["getblockchaininfo"])
    def test_no_mutations(self):
        with self.assertRaises(ExplorerError): self.rpc.call("sendrawtransaction",["secret"])
        self.assertEqual(self.server.calls,[])
    def test_nonloopback_rejected(self):
        for url in ["https://example.com:443","http://192.0.2.1:80","http://user:pass@127.0.0.1:1","http://127.0.0.1:1/path"]:
            with self.assertRaises(ExplorerError): LoopbackRPC(url)

#!/usr/bin/env python3
"""LN Pocket: só gerar invoice no nó Lightning e expor por API.

Recorte inspirado na camada de carteiras do LNbits
(lnbits/wallets/phoenixd.py, lndrest.py, clnrest.py) e nas rotas
/api/v1/payments que o KIX Pocket POS usa. Sem usuários, sem
extensões, sem frontend, sem banco: estado em memória.
Licença MIT (ver LICENSE; aviso do LNbits mantido).
"""
import base64
import hashlib
import json
import os
import secrets
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

API_KEY = os.environ.get("API_KEY", "troque-esta-chave")
BACKEND = os.environ.get("BACKEND", "fake").lower()
PORT = int(os.environ.get("PORT", "5000"))

# payment_hash -> dict(amount, memo, bolt11, created, paid)
INVOICES = {}


def http_json(method, url, headers=None, data=None, form=False, verify=True):
    body = None
    hdrs = {"User-Agent": "ln-pocket/1.0", "Accept": "application/json"}
    hdrs.update(headers or {})
    if data is not None:
        if form:
            body = urllib.parse.urlencode(data).encode()
            hdrs["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            body = json.dumps(data).encode()
            hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
    ctx = None if verify else ssl._create_unverified_context()
    with urllib.request.urlopen(req, timeout=40, context=ctx) as r:
        return json.loads(r.read().decode() or "{}")


# --- Backends: create_invoice(sats, memo, expiry) -> (hash, bolt11)
#               invoice_paid(hash) -> bool

class FakeBackend:
    """Pra testar sem nó. Paga sozinho após FAKE_AUTO_PAY_SECONDS (0=nunca)."""
    def create_invoice(self, sats, memo, expiry):
        h = hashlib.sha256(secrets.token_bytes(32)).hexdigest()
        bolt11 = f"lnbc{sats * 10}n1fake{h[:40]}"
        return h, bolt11
    def invoice_paid(self, payment_hash):
        after = int(os.environ.get("FAKE_AUTO_PAY_SECONDS", "0"))
        inv = INVOICES.get(payment_hash)
        return bool(after and inv and time.time() - inv["created"] >= after)


class PhoenixdBackend:
    """POST /createinvoice e GET /payments/incoming/{hash} (auth Basic :senha)."""
    def __init__(self):
        self.url = os.environ["PHOENIXD_URL"].rstrip("/")
        auth = base64.b64encode(f":{os.environ['PHOENIXD_PASSWORD']}".encode()).decode()
        self.headers = {"Authorization": f"Basic {auth}"}
    def create_invoice(self, sats, memo, expiry):
        data = {"amountSat": str(sats), "description": (memo or "")[:128],
                "expirySeconds": str(expiry)}
        r = http_json("POST", f"{self.url}/createinvoice", self.headers, data, form=True)
        return r["paymentHash"], r["serialized"]
    def invoice_paid(self, payment_hash):
        try:
            r = http_json("GET", f"{self.url}/payments/incoming/{payment_hash}", self.headers)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return False
            raise
        return r.get("isPaid") is True


class LndBackend:
    """POST /v1/invoices e GET /v1/invoice/{hash} (header Grpc-Metadata-macaroon)."""
    def __init__(self):
        self.url = os.environ["LND_URL"].rstrip("/")
        self.headers = {"Grpc-Metadata-macaroon": os.environ["LND_MACAROON"]}
        self.verify = os.environ.get("LND_TLS_VERIFY", "true").lower() != "false"
    def create_invoice(self, sats, memo, expiry):
        r = http_json("POST", f"{self.url}/v1/invoices", self.headers,
                      {"value": sats, "memo": memo or "", "expiry": expiry},
                      verify=self.verify)
        return base64.b64decode(r["r_hash"]).hex(), r["payment_request"]
    def invoice_paid(self, payment_hash):
        r = http_json("GET", f"{self.url}/v1/invoice/{payment_hash}",
                      self.headers, verify=self.verify)
        return r.get("settled") is True


class ClnBackend:
    """CLN REST: POST /v1/invoice e /v1/listinvoices (header Rune)."""
    def __init__(self):
        self.url = os.environ["CLN_URL"].rstrip("/")
        self.headers = {"Rune": os.environ["CLN_RUNE"]}
        self.verify = os.environ.get("CLN_TLS_VERIFY", "true").lower() != "false"
    def create_invoice(self, sats, memo, expiry):
        label = f"bolso-{int(time.time())}-{secrets.token_hex(4)}"
        r = http_json("POST", f"{self.url}/v1/invoice", self.headers,
                      {"amount_msat": sats * 1000, "label": label,
                       "description": memo or "", "expiry": expiry},
                      verify=self.verify)
        return r["payment_hash"], r["bolt11"]
    def invoice_paid(self, payment_hash):
        r = http_json("POST", f"{self.url}/v1/listinvoices", self.headers,
                      {"payment_hash": payment_hash}, verify=self.verify)
        invs = r.get("invoices") or []
        return bool(invs and invs[0].get("status") == "paid")


class LnbitsBackend:
    """Proxy enxuto pra um LNbits existente (chave só invoice)."""
    def __init__(self):
        url = os.environ["LNBITS_URL"].rstrip("/")
        self.payments = url if url.endswith("/api/v1/payments") else url + "/api/v1/payments"
        self.headers = {"X-Api-Key": os.environ["LNBITS_API_KEY"]}
    def create_invoice(self, sats, memo, expiry):
        r = http_json("POST", self.payments, self.headers,
                      {"out": False, "amount": sats, "memo": memo or "", "expiry": expiry})
        return r["payment_hash"], r.get("payment_request") or r["bolt11"]
    def invoice_paid(self, payment_hash):
        r = http_json("GET", f"{self.payments}/{payment_hash}", self.headers)
        return r.get("paid") is True

BACKENDS = {"fake": FakeBackend, "phoenixd": PhoenixdBackend,
            "lnd": LndBackend, "cln": ClnBackend,
            "lnbits": LnbitsBackend}
wallet = BACKENDS[BACKEND]()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print(f"{self.command} {self.path}", flush=True)

    def reply(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def authed(self):
        return secrets.compare_digest(self.headers.get("X-Api-Key", ""), API_KEY)

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/health":
            return self.reply(200, {"ok": True, "backend": BACKEND})
        if not self.authed():
            return self.reply(401, {"detail": "chave inválida"})
        if path == "/api/v1/payments":
            items = sorted(INVOICES.values(), key=lambda i: -i["created"])[:50]
            # LNbits novo devolve objeto; clientes (Pocket POS) esperam objeto
            return self.reply(200, {"data": items})
        if path.startswith("/api/v1/payments/"):
            h = path.rsplit("/", 1)[-1]
            try:
                paid = wallet.invoice_paid(h)
            except Exception as e:
                return self.reply(502, {"detail": f"erro no nó: {e}"})
            inv = INVOICES.get(h, {})
            return self.reply(200, {"paid": paid, "payment_hash": h,
                                    "amount": inv.get("amount"),
                                    "memo": inv.get("memo")})
        return self.reply(404, {"detail": "não encontrado"})

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        if path != "/api/v1/payments":
            return self.reply(404, {"detail": "não encontrado"})
        if not self.authed():
            return self.reply(401, {"detail": "chave inválida"})
        try:
            req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except Exception:
            return self.reply(400, {"detail": "json inválido"})
        if req.get("out"):
            return self.reply(400, {"detail": "este servidor só recebe (out=false)"})
        sats = int(req.get("amount") or 0)
        if sats <= 0:
            return self.reply(400, {"detail": "amount em sats deve ser positivo"})
        memo = req.get("memo") or ""
        expiry = int(req.get("expiry") or 3600)
        try:
            payment_hash, bolt11 = wallet.create_invoice(sats, memo, expiry)
        except Exception as e:
            return self.reply(502, {"detail": f"erro no nó: {e}"})
        INVOICES[payment_hash] = {
            "payment_hash": payment_hash, "payment_request": bolt11,
            "amount": sats, "memo": memo, "created": time.time(), "paid": False,
        }
        return self.reply(201, {"payment_hash": payment_hash,
                                "payment_request": bolt11})


if __name__ == "__main__":
    print(f"ln-pocket backend={BACKEND} porta={PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()

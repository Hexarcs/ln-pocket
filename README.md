# LN Pocket

**Português:** [README.pt-BR.md](README.pt-BR.md)

A pocket-sized, receive-only Lightning invoice API. One Python file,
zero dependencies, no database, no users, no frontend.

LN Pocket was born as a minimal cut inspired by [LNbits](https://github.com/lnbits/lnbits):
we read its wallet layer (`lnbits/wallets/phoenixd.py`, `lndrest.py`,
`clnrest.py`) and the `/api/v1/payments` routes, and kept only the part
that asks a Lightning node to create an invoice and exposes it over HTTP.
The code here is new and small (~200 lines, Python standard library only),
released under the same MIT license, with the LNbits notice kept in
[LICENSE](LICENSE).

## What it does

- Create invoices and check whether they were paid. **Receive only** —
  paying out (`out: true`) is refused on purpose.
- API compatible with the subset used by
  [KIX Pocket POS](https://github.com/Hexarcs/KIX-Pocket-POS), so the POS
  can point at LN Pocket exactly as it points at LNbits.
- Backends: **phoenixd** (main target), **LND** REST, **Core Lightning**
  REST (clnrest), an existing **LNbits** (proxy), and `fake` for testing
  without a node.

### API

All routes except `/health` require header `X-Api-Key: <your API_KEY>`.

| Route | Description |
|---|---|
| `GET /health` | Liveness + active backend |
| `POST /api/v1/payments` | Body `{"out": false, "amount": <sats>, "memo": "..."}` → `{"payment_hash", "payment_request"}` |
| `GET /api/v1/payments/{payment_hash}` | → `{"paid": true/false, ...}` |
| `GET /api/v1/payments?limit=1` | Connection test → `[]` |

## Run with Docker

```bash
cp .env.example .env   # edit: API_KEY, BACKEND and node credentials
docker compose up -d
curl http://127.0.0.1:5000/health
```

## Run baremetal (Linux or Android/Termux)

No Docker, no packages to install — just Python 3:

```bash
cp .env.example .env   # edit it
set -a; . ./.env; set +a
python3 app.py
```

On Android, the main goal is **phoenixd + LN Pocket on the same phone**
under Termux, with the POS app pointing at `http://127.0.0.1:5000`:

```bash
bash instalar-termux.sh   # installs Python, prepares .env and rodar-termux.sh
# edit .env: API_KEY and PHOENIXD_PASSWORD
./rodar-termux.sh
```

Tips: keep a wake-lock (`termux-wake-lock`, already in the run script),
exempt Termux from battery optimization, and use Termux:Boot to start on
reboot. Docker does not run under Termux; baremetal is the way there.

## Configuration

Everything is environment variables; see [.env.example](.env.example).

| Variable | Meaning |
|---|---|
| `API_KEY` | Key **you invent** (strong, e.g. `openssl rand -hex 24`); the server does not generate one. Use the same key in the client/app, sent as `X-Api-Key` |
| `PORT` | HTTP port (default 5000) |
| `BACKEND` | `phoenixd` \| `lnd` \| `cln` \| `lnbits` \| `fake` |
| `PHOENIXD_URL`, `PHOENIXD_PASSWORD` | phoenixd HTTP API (password from `phoenix.conf`) |
| `LND_URL`, `LND_MACAROON`, `LND_TLS_VERIFY` | LND REST; an invoice macaroon is enough |
| `CLN_URL`, `CLN_RUNE`, `CLN_TLS_VERIFY` | Core Lightning REST (clnrest) |
| `LNBITS_URL`, `LNBITS_API_KEY` | Existing LNbits to proxy to |
| `FAKE_AUTO_PAY_SECONDS` | Fake backend: auto-pay after N seconds (0 = never) |

## Security

- **Invoice/read keys only, never admin.** Whatever credential LN Pocket
  holds should be able to create invoices and nothing more: LNbits
  invoice key, LND invoice macaroon, a restricted CLN rune.
- Receive-only by design: there is no code path that pays an invoice.
- State is in memory; restart forgets pending invoices (the node still
  knows them). No database to leak.
- Put it behind your own network/VPN/TLS proxy if it leaves localhost.
  The `.env` file holds secrets: never commit it.

## License

MIT. Inspired by and derived from the ideas in
[LNbits](https://github.com/lnbits/lnbits) (MIT); see [LICENSE](LICENSE).

## Architecture

### One phone: node + counter

A merchant can run everything on a single Android phone: phoenixd and
LN Pocket side by side in Termux, with the KIX Pocket POS app as the
counter. The app asks LN Pocket for an invoice using a local
invoice-only key; LN Pocket calls phoenixd with the node password,
which never leaves Termux and never reaches the counter app.

![One phone architecture](docs/diagrama-ln-pocket.png)

### Shop: one node, many counters

The same phone can serve the whole shop over the local network.
LN Pocket listens on `0.0.0.0:5050` with a fixed IP reserved on the
router (for example `192.168.0.50`). PCs run KIX-WEB-POS in the
browser and staff phones run KIX Pocket POS, all pointing at the
server phone with the invoice-only key. A stolen staff phone can only
generate QR codes that pay the shop; the phoenixd password stays on
the server phone, kept plugged in at the back of the shop.

Care: reserve a fixed IP for the server phone, never expose the port
to the internet (outside access only through VPN/Tailscale), and keep
the server phone charging with a Termux wake-lock.

![Shop local network architecture](docs/diagrama-ln-pocket-rede-local.png)

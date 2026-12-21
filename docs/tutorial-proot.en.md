# Tutorial: phoenixd + LN Pocket + KIX Pocket POS on Termux (proot Debian)

🇧🇷 Versão em português: [tutorial-proot.md](tutorial-proot.md)

An Android phone becomes a Lightning node and a checkout counter at the
same time: **phoenixd** (node) → **LN Pocket** (invoice API) →
**KIX Pocket POS** (charging app). No LNbits, no external server.

## Prerequisites

- Termux installed — **recommended from F-Droid** (the Play Store build
  is old and unmaintained; the F-Droid one is current), with proot
  Debian: `proot-distro install debian`
- **Wake-lock for stability:** run `termux-wake-lock` in a Termux session
  (outside the proot) whenever the checkout is operating — without it,
  Android may suspend/kill the sessions with the screen off and the node
  goes down in the middle of the workday. `termux-wake-unlock` releases
  it when you close.
- KIX Pocket POS installed (Play Store, or from **Hexarcs' own F-Droid
  repository**: add
  `https://hexarcs.com.br/static/fdroid/repo?fingerprint=C59E6743600F147C3F9816CEBAA807BD883FB32B0A9E31FED82B22C90B991D6E`
  in the F-Droid app and install from there — without adding the repo,
  searching "kix" on F-Droid finds nothing)
- A 12-word phoenixd seed (existing or new) — **never paste the seed in chat/screenshots**

## 1. Enter the proot and clone LN Pocket

```bash
proot-distro login debian
apt update && apt install -y git python3 wget unzip curl
git clone https://github.com/Hexarcs/ln-pocket.git
cd ln-pocket
cp .env.example .env
```

## 2. Test with the fake backend (optional, recommended)

```bash
sed -i 's/^BACKEND=.*/BACKEND=fake/' .env
sed -i 's/^API_KEY=.*/API_KEY=teste123/' .env
set -a; . ./.env; set +a
python3 app.py
```

> The `API_KEY` is **invented by you** — the server does not generate it.
> Use the same key in the app. For real use, generate a strong one:
> `openssl rand -hex 24`.

In another Termux session (swipe from the left edge → New session):

```bash
curl -H "X-Api-Key: teste123" http://127.0.0.1:5000/health
# {"ok": true, "backend": "fake"}
```

## 3. Install phoenixd and restore the seed

```bash
cd ~
wget https://github.com/ACINQ/phoenixd/releases/download/v0.9.5/phoenixd-0.9.5-linux-arm64.zip
unzip -j phoenixd-0.9.5-linux-arm64.zip
chmod +x phoenixd phoenix-cli
mkdir -p ~/.phoenix
printf 'Type the 12 words: '
read -rs SEED
echo
printf '%s\n' "$SEED" > ~/.phoenix/seed.dat
chmod 600 ~/.phoenix/seed.dat
unset SEED
./phoenixd --agree-to-terms-of-service
```

- `read -rs` does not show the words on screen.
- Make sure **no other instance** with the same seed is running
  (Phoenix mobile or another phoenixd) — a shared seed causes failures
  and can force-close the channel.
- Success = log with `connected to lightning peer` and
  `listening on http://0.0.0.0:9740`. Leave that session running.

### No seed yet? New wallet

If you **don't have a seed**, skip the `read -rs` part and start
phoenixd directly: on first run it **generates a new seed** and saves it
to `~/.phoenix/seed.dat` by itself.

```bash
mkdir -p ~/.phoenix
./phoenixd --agree-to-terms-of-service
```

- Back up the 12 words: stop phoenixd (Ctrl+C), view the file yourself
  only, no screenshots/chat — `cat ~/.phoenix/seed.dat` — write them on
  paper and keep it safe. Whoever has the seed has the money; lose the
  phone without a backup and the balance is gone.
- A new wallet starts **without a channel**. The first payments received
  serve to **open the channel** with ACINQ: the opening/liquidity fee is
  deducted from those first receipts (the log shows `autoLiquidity` and
  the fee applied), so the first amount that lands may come in smaller
  than what was charged — or just "become the channel" if it's small.
  Once the channel is open, receiving within its capacity carries no
  such fee; exceeding the inbound capacity charges liquidity again.

## 4. Connect LN Pocket to phoenixd (without showing the password)

In another proot session. The script takes the **limited** phoenixd
password (only creates invoices, cannot pay — checkout counter separate
from the vault) straight from `phoenix.conf` into `.env`, without
displaying anything:

```bash
cd ~/ln-pocket
python3 - <<'PY'
import pathlib,re
conf=pathlib.Path.home().joinpath('.phoenix/phoenix.conf').read_text()
pw=re.search(r'^http-password-limited-access=(.+)$',conf,re.M).group(1).strip()
p=pathlib.Path('.env'); t=p.read_text()
for k,v in [('BACKEND','phoenixd'),('PHOENIXD_URL','http://127.0.0.1:9740'),('PHOENIXD_PASSWORD',pw)]:
    t=re.sub(rf'^{k}=.*$',f'{k}={v}',t,flags=re.M)
p.write_text(t)
print('ok, limited password saved without showing it')
PY
chmod 600 .env
```

Restart LN Pocket (Ctrl+C in its session) and start it again:

```bash
set -a; . ./.env; set +a
python3 app.py
# ln-pocket backend=phoenixd port=5000
```

Check: `curl -H "X-Api-Key: teste123" http://127.0.0.1:5000/health`
→ `{"ok": true, "backend": "phoenixd"}`

## 5. Configure KIX Pocket POS

In the app, settings gear:

- **URL:** `http://127.0.0.1:5000`
- **API key:** the same as in `.env` (e.g. `teste123` — replace it with a strong one)

Tap **Test connection** → ✅. Generate a charge: the invoice is already
real, from your phoenixd. Receiving may charge an ACINQ liquidity fee if
it exceeds the channel's inbound capacity.

## 6. Restarting after closing Termux / rebooting the phone

The seed is **not** typed again: it is already saved in
`~/.phoenix/seed.dat` (step 3), and phoenixd reads it and
`~/.phoenix/phoenix.conf` by itself on startup.

Termux session 1 (node):

```bash
proot-distro login debian
~/phoenixd
# wait for: connected to lightning peer + listening on http://0.0.0.0:9740
# leave this session open and running
```

Termux session 2 (swipe from the left edge → New session), API:

```bash
proot-distro login debian
cd ~/ln-pocket
set -a; . ./.env; set +a
python3 app.py
# ln-pocket backend=phoenixd port=5000
```

Check before charging: in KIX Pocket POS, **Test connection** → ✅
(or `curl -H "X-Api-Key: YOUR_KEY" http://127.0.0.1:5000/health`
→ `{"ok": true, "backend": "phoenixd"}`).

- Order matters: phoenixd first, LN Pocket after. If you invert it, the
  connection test fails until the node is up.
- Don't start a second phoenixd/Phoenix with the same seed on another
  device at the same time (see the warning in step 3).
- So Android doesn't kill the sessions with the screen off, run
  `termux-wake-lock` in a Termux session (outside the proot) before
  starting; `termux-wake-unlock` releases it afterwards.

## Optional: full LNbits on another machine (vault and statement)

LN Pocket is only the checkout counter: it creates invoices and confirms
payments. It does **not** show balance or statement, nor move funds —
and running commands in the proot all the time is not viable for the
shop owner.

If you want to track the balance and move funds with a friendly screen,
install **full LNbits on another machine** (shop PC/server) pointing at
the same phoenixd as its funding backend. Then:

- **Phone (checkout counter):** phoenixd + LN Pocket + Pocket POS,
  receive-only, with the limited password.
- **Other machine (vault):** LNbits with the full phoenixd password,
  to see balance/statement, pay suppliers and withdraw.

The separation is on purpose: if the checkout phone is stolen, the thief
can only generate invoices — they can't empty the wallet. The full
password stays only on the vault machine, never on the counter device.

### Connecting LNbits to phoenixd through the GUI (local network)

This tutorial assumes a **local network**: phone and LNbits machine on
the shop's same Wi-Fi/cable. Get the phone's local IP (Settings → Wi-Fi
→ network details, something like `192.168.0.50`) and check reachability
first, from any machine on the network:

```bash
curl -i http://192.168.0.50:9740/getinfo
# HTTP 401 = reached phoenixd, only authentication is missing. Timeout = wrong IP/network.
curl -u :YOUR_FULL_PASSWORD http://192.168.0.50:9740/getinfo
# JSON with balance/channels = right password
```

The full password is the `http-password` that phoenixd generates by
itself in `~/.phoenix/phoenix.conf` (don't confuse it with LN Pocket's
limited one).

In LNbits, logged in as **superuser** → **Admin** → **Funding Sources**:

- **Funding source:** Phoenixd
- **Endpoint:** `http://192.168.0.50:9740` (the phone's local IP)
- **Key:** the full password (`http-password`)
- **Data Directory:** empty

Save and **restart LNbits** (the screen itself warns that the funding
source only takes effect after a restart). When it comes back, the
LNbits balance is the real phoenixd balance: that is the vault's
showcase.

> Outside the local network it also works — via **Tailscale** (the
> phone's `100.x` IP, same step by step) or clearnet behind a **VPS**
> with a reverse proxy — but never expose port 9740 directly to the
> internet: whoever has the full password moves the funds.

## Common problems

| Symptom | Cause / fix |
|---|---|
| `invalid key` | App restarted without reloading `.env`: Ctrl+C, `set -a; . ./.env; set +a`, start again |
| Connection test fails with a list `[{...}]` | Old LN Pocket: `git pull` and restart (the list now comes as an object `{"data":[...]}`) |
| App closes when generating an invoice | KIX Pocket POS < 1.0.2: the QR couldn't fit phoenixd's long invoice. Update |
| `mnemonic code cannot be empty` | Enter pressed before typing the seed; repeat only the `read -rs` part |
| phoenixd download stuck | Slow network; wait or try `curl -L -o phoenixd.zip <url>` |

## Security

- Seed only on the device, file `600`, never in chat/screenshots/Git.
- Limited phoenixd password in `.env` (`600`); the full password only goes to the vault machine (LNbits), never stays on the checkout phone nor in chat/screenshots/Git.
- LN Pocket only receives (`out:true` is refused) and listens locally; don't expose port 5000 on the internet.
- Replace the test `API_KEY` with a strong one before real use.

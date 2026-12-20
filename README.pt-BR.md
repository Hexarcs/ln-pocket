# LN Pocket

**English:** [README.md](README.md)

API Lightning de bolso, só pra receber: criar invoice e consultar se foi
paga. Um arquivo Python, zero dependências, sem banco, sem usuários, sem
frontend.

O LN Pocket nasceu como um recorte mínimo inspirado no
[LNbits](https://github.com/lnbits/lnbits): lemos a camada de carteiras
dele (`lnbits/wallets/phoenixd.py`, `lndrest.py`, `clnrest.py`) e as
rotas `/api/v1/payments`, e ficou só o trecho que manda o nó Lightning
gerar a invoice e disponibiliza por HTTP. O código aqui é novo e enxuto
(~200 linhas, só biblioteca padrão do Python), sob a mesma licença MIT,
com o aviso do LNbits mantido no [LICENSE](LICENSE).

## O que faz

- Cria invoice e consulta pagamento. **Só recebe** — pagar
  (`out: true`) é recusado de propósito.
- API compatível com o trecho usado pelo
  [KIX Pocket POS](https://github.com/Hexarcs/KIX-Pocket-POS): o POS
  aponta pro LN Pocket do mesmo jeito que aponta pro LNbits.
- Backends: **phoenixd** (alvo principal), **LND** REST, **Core
  Lightning** REST (clnrest), um **LNbits** existente (proxy) e `fake`
  pra testar sem nó.

### API

Todas as rotas, menos `/health`, exigem o header `X-Api-Key: <sua API_KEY>`.

| Rota | Descrição |
|---|---|
| `GET /health` | Vivo + backend ativo |
| `POST /api/v1/payments` | Corpo `{"out": false, "amount": <sats>, "memo": "..."}` → `{"payment_hash", "payment_request"}` |
| `GET /api/v1/payments/{payment_hash}` | → `{"paid": true/false, ...}` |
| `GET /api/v1/payments?limit=1` | Teste de conexão → `[]` |

## Rodar com Docker

```bash
cp .env.example .env   # edite: API_KEY, BACKEND e credenciais do nó
docker compose up -d
curl http://127.0.0.1:5000/health
```

## Rodar baremetal (Linux ou Android/Termux)

Sem Docker e sem instalar pacote: só Python 3.

```bash
cp .env.example .env   # edite
set -a; . ./.env; set +a
python3 app.py
```

No Android, o objetivo principal é **phoenixd + LN Pocket no mesmo
celular**, no Termux, com o app do POS apontando pra
`http://127.0.0.1:5000`:

```bash
bash instalar-termux.sh   # instala Python, prepara .env e rodar-termux.sh
# edite o .env: API_KEY e PHOENIXD_PASSWORD
./rodar-termux.sh
```

Dicas: wake-lock (`termux-wake-lock`, já vai no script), tirar o Termux
da otimização de bateria e usar o Termux:Boot pra subir no reinício.
Docker não roda no Termux; lá é baremetal mesmo.

## Configuração

Tudo por variável de ambiente; veja o [.env.example](.env.example).

| Variável | Significado |
|---|---|
| `API_KEY` | Chave que **você inventa** (forte, ex.: `openssl rand -hex 24`); o servidor não gera. Use a mesma no cliente/app, que a manda em `X-Api-Key` |
| `PORT` | Porta HTTP (padrão 5000) |
| `BACKEND` | `phoenixd` \| `lnd` \| `cln` \| `lnbits` \| `fake` |
| `PHOENIXD_URL`, `PHOENIXD_PASSWORD` | API HTTP do phoenixd (senha do `phoenix.conf`) |
| `LND_URL`, `LND_MACAROON`, `LND_TLS_VERIFY` | LND REST; macaroon de invoice basta |
| `CLN_URL`, `CLN_RUNE`, `CLN_TLS_VERIFY` | Core Lightning REST (clnrest) |
| `LNBITS_URL`, `LNBITS_API_KEY` | LNbits existente pra fazer proxy |
| `FAKE_AUTO_PAY_SECONDS` | Backend fake: paga sozinho após N segundos (0 = nunca) |

## Segurança

- **Só chave de invoice/leitura, nunca admin.** A credencial que o LN
  Pocket guarda deve criar invoice e nada mais: chave invoice do LNbits,
  macaroon de invoice do LND, rune restrita do CLN.
- Só recebe por desenho: não existe caminho de código que pague invoice.
- Estado em memória; reiniciar esquece as invoices pendentes (o nó
  continua sabendo delas). Sem banco pra vazar.
- Se sair do localhost, coloque atrás da sua rede/VPN/proxy TLS. O
  `.env` guarda segredo: nunca commite.

## Licença

MIT. Inspirado e derivado das ideias do
[LNbits](https://github.com/lnbits/lnbits) (MIT); veja o [LICENSE](LICENSE).

## Arquitetura

### Um celular só: nó + frente de caixa

O comerciante roda tudo num celular Android só: phoenixd e LN Pocket
lado a lado no Termux, com o app KIX Pocket POS como frente de caixa.
O app pede a invoice ao LN Pocket com uma chave local só-invoice; o
LN Pocket chama o phoenixd com a senha do nó, que nunca sai do Termux
e nunca chega ao app do caixa.

![Arquitetura um celular](docs/diagrama-ln-pocket.png)

### Loja: um nó, vários caixas

O mesmo celular atende a loja inteira pela rede local. O LN Pocket
escuta em `0.0.0.0:5050` com IP fixo reservado no roteador (por
exemplo `192.168.0.50`). PCs rodam o KIX-WEB-POS no navegador e
celulares de funcionários rodam o KIX Pocket POS, todos apontando pro
celular-servidor com a chave só-invoice. Celular de funcionário
roubado só gera QR que paga pra loja; a senha do phoenixd fica só no
celular-servidor, guardado no fundo da loja sempre na tomada.

Cuidados: IP fixo pro celular-servidor, nunca expor a porta pra
internet (fora só com VPN/Tailscale) e wake-lock no Termux.

![Arquitetura loja rede local](docs/diagrama-ln-pocket-rede-local.png)

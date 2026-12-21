# Tutorial: phoenixd + LN Pocket + KIX Pocket POS no Termux (proot Debian)

🇺🇸 English version: [tutorial-proot.en.md](tutorial-proot.en.md)

Um celular Android vira nó Lightning e frente de caixa ao mesmo tempo:
**phoenixd** (nó) → **LN Pocket** (API de invoices) → **KIX Pocket POS** (app de cobrança).
Sem LNbits, sem servidor externo.

## Pré-requisitos

- Termux instalado — **recomendado baixar do F-Droid** (a versão da Play
  Store é antiga e sem manutenção; a do F-Droid é a atual), com proot
  Debian: `proot-distro install debian`
- **Wake-lock pra estabilidade:** rode `termux-wake-lock` numa sessão do
  Termux (fora do proot) sempre que o caixa for operar — sem ele, o
  Android pode suspender/matar as sessões com a tela apagada e o nó cai
  no meio do expediente. `termux-wake-unlock` libera quando fechar.
- KIX Pocket POS instalado (Play Store, ou pelo **repositório F-Droid
  próprio da Hexarcs**: adicione
  `https://hexarcs.com.br/static/fdroid/repo?fingerprint=C59E6743600F147C3F9816CEBAA807BD883FB32B0A9E31FED82B22C90B991D6E`
  no app do F-Droid e instale por lá — sem o repo adicionado, buscar
  "kix" no F-Droid não encontra)
- Seed de 12 palavras do phoenixd (existente ou nova) — **nunca cole a seed em chat/print**

## 1. Entrar no proot e clonar o LN Pocket

```bash
proot-distro login debian
apt update && apt install -y git python3 wget unzip curl
git clone https://github.com/Hexarcs/ln-pocket.git
cd ln-pocket
cp .env.example .env
```

## 2. Testar com backend fake (opcional, recomendado)

```bash
sed -i 's/^BACKEND=.*/BACKEND=fake/' .env
sed -i 's/^API_KEY=.*/API_KEY=teste123/' .env
set -a; . ./.env; set +a
python3 app.py
```

> A `API_KEY` **você inventa** — o servidor não gera. Use a mesma chave no app.
> Pra valer, gere uma forte: `openssl rand -hex 24`.

Em outra sessão do Termux (arrasta da borda esquerda → New session):

```bash
curl -H "X-Api-Key: teste123" http://127.0.0.1:5000/health
# {"ok": true, "backend": "fake"}
```

## 3. Instalar o phoenixd e restaurar a seed

```bash
cd ~
wget https://github.com/ACINQ/phoenixd/releases/download/v0.9.5/phoenixd-0.9.5-linux-arm64.zip
unzip -j phoenixd-0.9.5-linux-arm64.zip
chmod +x phoenixd phoenix-cli
mkdir -p ~/.phoenix
printf 'Digite as 12 palavras: '
read -rs SEED
echo
printf '%s\n' "$SEED" > ~/.phoenix/seed.dat
chmod 600 ~/.phoenix/seed.dat
unset SEED
./phoenixd --agree-to-terms-of-service
```

- `read -rs` não mostra as palavras na tela.
- Garanta que **nenhuma outra instância** com a mesma seed esteja rodando
  (Phoenix mobile ou outro phoenixd) — seed compartilhada causa falha e pode
  dar force-close do canal.
- Sucesso = log com `connected to lightning peer` e
  `listening on http://0.0.0.0:9740`. Deixe essa sessão rodando.

### Sem seed ainda? Carteira nova

Se você **não tem seed**, pule a parte do `read -rs` e suba o phoenixd
direto: na primeira vez ele **gera uma seed nova** e salva em
`~/.phoenix/seed.dat` sozinho.

```bash
mkdir -p ~/.phoenix
./phoenixd --agree-to-terms-of-service
```

- Faça backup das 12 palavras: pare o phoenixd (Ctrl+C), veja o arquivo
  só você, sem print/chat — `cat ~/.phoenix/seed.dat` — anote em papel
  e guarde. Quem tem a seed tem o dinheiro; perdeu o celular sem backup,
  perdeu o saldo.
- Carteira nova começa **sem canal**. Os primeiros pagamentos recebidos
  servem pra **abrir o canal** com a ACINQ: a taxa de abertura/liquidez
  é descontada desses primeiros recebimentos (o log mostra
  `autoLiquidity` e a taxa aplicada), então o primeiro valor que cai
  pode vir menor que o cobrado — ou só "virar canal" se for pequeno.
  Depois do canal aberto, receber dentro da capacidade dele é sem essa
  taxa; passar da capacidade inbound cobra liquidez de novo.

## 4. Ligar o LN Pocket no phoenixd (sem mostrar senha)

Em outra sessão do proot. O script pega a senha **limitada** do phoenixd
(só cria invoice, não paga — frente de caixa separada do cofre) direto do
`phoenix.conf` pro `.env`, sem exibir nada:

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
print('ok, senha limitada gravada sem mostrar')
PY
chmod 600 .env
```

Reinicie o LN Pocket (Ctrl+C na sessão dele) e suba de novo:

```bash
set -a; . ./.env; set +a
python3 app.py
# ln-pocket backend=phoenixd porta=5000
```

Confira: `curl -H "X-Api-Key: teste123" http://127.0.0.1:5000/health`
→ `{"ok": true, "backend": "phoenixd"}`

## 5. Configurar o KIX Pocket POS

No app, engrenagem de configuração:

- **URL:** `http://127.0.0.1:5000`
- **API key:** a mesma do `.env` (ex.: `teste123` — troque por uma forte)

Toque em **Testar conexão** → ✅. Gere uma cobrança: a invoice já é real,
do teu phoenixd. Receber pode cobrar taxa de liquidez da ACINQ se passar da
capacidade inbound do canal.

## 6. Religar depois de fechar o Termux / reiniciar o celular

A seed **não** se digita de novo: ela já ficou salva em
`~/.phoenix/seed.dat` (passo 3), e o phoenixd lê ela e o
`~/.phoenix/phoenix.conf` sozinho ao subir.

Sessão 1 do Termux (nó):

```bash
proot-distro login debian
~/phoenixd
# esperar: connected to lightning peer + listening on http://0.0.0.0:9740
# deixar essa sessão aberta e rodando
```

Sessão 2 do Termux (arrasta da borda esquerda → New session), API:

```bash
proot-distro login debian
cd ~/ln-pocket
set -a; . ./.env; set +a
python3 app.py
# ln-pocket backend=phoenixd porta=5000
```

Confira antes de cobrar: no KIX Pocket POS, **Testar conexão** → ✅
(ou `curl -H "X-Api-Key: SUA_CHAVE" http://127.0.0.1:5000/health`
→ `{"ok": true, "backend": "phoenixd"}`).

- Ordem importa: phoenixd primeiro, LN Pocket depois. Se inverter, o
  teste de conexão falha até o nó subir.
- Não suba um segundo phoenixd/Phoenix com a mesma seed em outro
  aparelho ao mesmo tempo (ver aviso do passo 3).
- Pra o Android não matar as sessões com a tela apagada, rode
  `termux-wake-lock` numa sessão do Termux (fora do proot) antes de
  começar; `termux-wake-unlock` libera depois.

## Opcional: LNbits completo em outra máquina (cofre e extrato)

O LN Pocket é só frente de caixa: cria invoice e confirma pagamento.
Ele **não** mostra saldo, extrato nem movimenta fundos — e ficar dando
comando no proot toda hora não é viável pro dono do comércio.

Se quiser acompanhar saldo e movimentar os fundos com tela amigável,
instale o **LNbits completo em outra máquina** (PC/servidor da loja)
apontando pro mesmo phoenixd como backend de funding. Aí:

- **Celular (frente de caixa):** phoenixd + LN Pocket + Pocket POS,
  só recebendo, com a senha limitada.
- **Outra máquina (cofre):** LNbits com a senha completa do phoenixd,
  pra ver saldo/extrato, pagar fornecedor e sacar.

A separação é de propósito: se o celular do caixa for roubado, o ladrão
só consegue gerar invoice — não esvazia a carteira. A senha completa
fica só na máquina do cofre, nunca no aparelho do balcão.

### Ligando o LNbits no phoenixd pela GUI (rede local)

Este tutorial assume **rede local**: celular e máquina do LNbits no
mesmo Wi-Fi/cabo da loja. Pegue o IP local do celular (Configurações →
Wi-Fi → detalhes da rede, algo como `192.168.0.50`) e confira o alcance
antes, de qualquer máquina da rede:

```bash
curl -i http://192.168.0.50:9740/getinfo
# HTTP 401 = alcançou o phoenixd, só falta autenticação. Timeout = IP/rede errados.
curl -u :SUA_SENHA_COMPLETA http://192.168.0.50:9740/getinfo
# JSON com saldo/canais = senha certa
```

A senha completa é o `http-password` que o phoenixd gera sozinho em
`~/.phoenix/phoenix.conf` (não confunda com a limitada do LN Pocket).

No LNbits, logado como **superuser** → **Admin** → **Funding Sources**:

- **Funding source:** Phoenixd
- **Endpoint:** `http://192.168.0.50:9740` (IP local do celular)
- **Key:** a senha completa (`http-password`)
- **Data Directory:** vazio

Salve e **reinicie o LNbits** (a própria tela avisa que funding source
só vale após restart). Ao voltar, o saldo do LNbits passa a ser o saldo
real do phoenixd: essa é a vitrine do cofre.

> Fora da rede local também dá — via **Tailscale** (IP `100.x` do
> celular, mesmo passo a passo) ou clearnet atrás de uma **VPS** com
> proxy reverso — mas nunca exponha a porta 9740 direto na internet:
> quem tem a senha completa movimenta os fundos.

## Problemas comuns

| Sintoma | Causa / solução |
|---|---|
| `chave inválida` | App reiniciado sem recarregar o `.env`: Ctrl+C, `set -a; . ./.env; set +a`, sobe de novo |
| Teste de conexão falha com lista `[{...}]` | LN Pocket antigo: `git pull` e reinicia (lista agora vem como objeto `{"data":[...]}`) |
| App fecha ao gerar invoice | KIX Pocket POS < 1.0.2: QR não cabia invoice longa do phoenixd. Atualize |
| `mnemonic code cannot be empty` | Enter apertado antes de digitar a seed; repita só a parte do `read -rs` |
| Download do phoenixd travado | Rede lenta; aguarde ou tente `curl -L -o phoenixd.zip <url>` |

## Segurança

- Seed só no aparelho, arquivo `600`, nunca em chat/print/Git.
- Senha limitada do phoenixd no `.env` (`600`); a senha completa só sai pra máquina do cofre (LNbits), nunca fica no celular do caixa nem em chat/print/Git.
- LN Pocket só recebe (`out:true` é recusado) e escuta local; não exponha a porta 5000 na internet.
- Troque a `API_KEY` de teste por uma forte antes de usar pra valer.

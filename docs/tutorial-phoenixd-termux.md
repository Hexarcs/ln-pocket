# Tutorial: phoenixd no celular com Termux + proot

Objetivo: rodar o nó Lightning phoenixd num celular Android comum, sem
root, pra usar com o LN Pocket e o KIX Pocket POS. O nó é seu, no seu
aparelho, com a sua seed. Tempo estimado: 20–40 minutos na primeira vez.

> Aviso honesto: celular como nó é pra loja pequena e aprendizado.
> Ele precisa ficar ligado, carregando e com internet. Faça backup da
> seed: perder o celular sem backup é perder os sats do nó.

## 1. Instalar o Termux

Instale o Termux pelo **F-Droid** (a versão da Play Store é antiga e
quebrada): https://f-droid.org/packages/com.termux/

Instale também o **Termux:Boot** pelo F-Droid, pra o nó voltar sozinho
quando o celular reiniciar.

## 2. Preparar o Termux

Abra o Termux e rode:

```bash
pkg update && pkg upgrade -y
pkg install -y proot-distro wget unzip
termux-wake-lock
```

O `termux-wake-lock` impede o Android de matar o processo com a tela
apagada. Nas configurações do Android, tire o Termux da otimização de
bateria (Configurações → Apps → Termux → Bateria → Sem restrições).

## 3. Instalar um Linux dentro do Termux (proot)

O phoenixd é um binário Linux comum; o proot cria um Linux de verdade
dentro do Termux, sem root:

```bash
proot-distro install debian
proot-distro login debian
```

Você cai num shell Debian. Daqui pra frente, os comandos são dentro dele.

## 4. Baixar e instalar o phoenixd

Dentro do Debian:

```bash
apt update && apt install -y wget unzip ca-certificates
cd /root
wget https://github.com/ACINQ/phoenixd/releases/latest/download/phoenixd-0.6.0-linux-arm64.zip
unzip phoenixd-*-linux-arm64.zip
cd phoenixd-*-linux-arm64
./phoenixd --help
```

> Confira a versão mais recente em
> https://github.com/ACINQ/phoenixd/releases e ajuste o nome do arquivo.
> Celular Android comum é `linux-arm64`. Se o seu for x86_64 (raro),
> baixe o pacote `linux-x64`.

## 5. Primeira execução e backup da seed

```bash
./phoenixd
```

Na primeira vez ele cria a carteira e mostra a **seed de 12 palavras**.
Anote no papel, fora do celular. Sem ela, não há recuperação.

Ele também cria a pasta `~/.phoenix/` com o arquivo `phoenix.conf`,
onde fica a senha da API (`http-password`). É essa senha que o
LN Pocket usa pra falar com o nó — ela é a chave do cofre, não
compartilhe com funcionário nenhum.

Deixe rodando e abra outra sessão do Termux (deslize da esquerda)
pra continuar.

## 6. Testar o nó

Na outra sessão, entre no Debian de novo e teste a API local:

```bash
proot-distro login debian
cd /root/phoenixd-*-linux-arm64
./phoenix-cli getinfo
./phoenix-cli createinvoice --amountSat=21 --description="teste"
```

Se voltar um bolt11, o nó está vivo.

## 7. Ligar o LN Pocket

Com o phoenixd rodando (porta 9740), suba o LN Pocket no Termux
(fora do proot, Python puro):

```bash
pkg install -y python
# baixe o LN Pocket e entre na pasta
cp .env.example .env
nano .env
```

No `.env`:

```
BACKEND=phoenixd
PHOENIXD_URL=http://127.0.0.1:9740
PHOENIXD_PASSWORD=<a senha do phoenix.conf>
API_KEY=<uma chave que você inventa, só pra gerar invoice>
PORT=5050
```

```bash
python3 app.py
```

Confira no navegador do celular: `http://127.0.0.1:5050/health`

## 8. Configurar o caixa

No KIX Pocket POS (neste celular ou em outro da loja):

- URL: `http://127.0.0.1:5050` no mesmo aparelho, ou
  `http://192.168.0.50:5050` (IP fixo deste celular na rede da loja)
  pros outros caixas.
- Chave: a `API_KEY` que você inventou — ela só gera cobrança.
  A senha do phoenixd nunca vai pro app do caixa.

Gere uma cobrança de 21 sats, pague de outra carteira e veja o PAGO.

## 9. Subir sozinho ao ligar o celular

Com o Termux:Boot instalado, crie o script de boot:

```bash
mkdir -p ~/.termux/boot
cat > ~/.termux/boot/start-node.sh <<'EOF'
#!/data/data/com.termux/files/usr/bin/bash
termux-wake-lock
proot-distro login debian -- bash -c 'cd /root/phoenixd-*-linux-arm64 && ./phoenixd' &
sleep 10
cd ~/ln-pocket && python3 app.py &
EOF
chmod +x ~/.termux/boot/start-node.sh
```

Reinicie o celular e confira o `/health` depois de alguns minutos.

## Problemas comuns

- **Processo morre com a tela apagada**: wake-lock ligado e Termux fora
  da otimização de bateria.
- **Outros caixas não acham o servidor**: IP do celular mudou — reserve
  IP fixo no roteador; confira se os aparelhos estão na mesma rede Wi-Fi
  (rede de visitante costuma isolar os aparelhos).
- **Não exponha a porta 5050 pra internet**: dentro da loja, rede local;
  de fora, só com VPN/Tailscale.
- **Saldo e liquidez**: phoenixd cria canais automaticamente, com taxa
  na primeira liquidez. Comece com pouco, teste, depois aumente.

---

Decisão de foco (2026-12-18): no início, só phoenixd. LND Neutrino,
Alby Hub/LDK e CLN ficam pra depois — o tutorial e o suporte começam
pelo caminho mais leve pro celular do comerciante.

## Quanto custa montar o canal (taxas ACINQ, dez/2026)

Não são 20 mil sats fixos:

- Criar o canal: 1.000 sats, uma vez só.
- Receber sem liquidez de entrada suficiente: 1% do valor + taxa de
  mineração do splice que amplia o canal (mínimo citado de 3.000 sats
  nessa taxa — recebimento pequeno sem canal sai caro).
- Receber cabendo na capacidade: grátis. Enviar: 0,4% + 4 sats.

Os "20 mil" aparecem no primeiro recebimento grande: 2 milhões de sats
de primeira = 20 mil de taxa de liquidez (1%) + 1.000 do canal +
mineração.

Pro comerciante: monte a capacidade uma vez, num tamanho que caiba no
movimento da loja (liquidez de entrada adiantada), e depois receber
dentro dela é grátis — em vez de pagar splice a cada venda grande.

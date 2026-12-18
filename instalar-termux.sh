#!/data/data/com.termux/files/usr/bin/bash
# LN Pocket no Termux, ao lado do phoenixd.
# Uso: bash instalar-termux.sh   (depois edite .env e rode ./rodar-termux.sh)
set -e
cd "$(dirname "$0")"

pkg update -y
pkg install -y python curl

if [ ! -f .env ]; then
  cp .env.example .env
  # No celular, o phoenixd está no mesmo aparelho: localhost direto.
  sed -i 's|^BACKEND=.*|BACKEND=phoenixd|' .env
  sed -i 's|^PHOENIXD_URL=.*|PHOENIXD_URL=http://127.0.0.1:9740|' .env
  echo
  echo ">>> Edite o .env: defina API_KEY e PHOENIXD_PASSWORD"
  echo ">>> (a senha fica no arquivo phoenix.conf do phoenixd, campo http-password)"
fi

cat > rodar-termux.sh <<'EOS'
#!/data/data/com.termux/files/usr/bin/bash
cd "$(dirname "$0")"
set -a; . ./.env; set +a
# Segura o Android de matar o processo com a tela apagada:
termux-wake-lock 2>/dev/null || true
exec python3 app.py
EOS
chmod +x rodar-termux.sh

echo
echo "Pronto. Suba o phoenixd, depois: ./rodar-termux.sh"
echo "Teste: curl http://127.0.0.1:5000/health"

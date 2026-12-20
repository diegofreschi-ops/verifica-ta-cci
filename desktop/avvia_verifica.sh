#!/usr/bin/env bash
# ---------------------------------------------------------------------------
#  Avvio di "Verifica TA CCI" su Linux (Ubuntu e simili)
#
#  Uso:   ./avvia_verifica.sh               avvia il programma
#         ./avvia_verifica.sh --crea-icona  aggiunge l'icona al menu applicazioni
#         ./avvia_verifica.sh --browser     apre nel browser predefinito
#  (la prima volta, se serve:  chmod +x avvia_verifica.sh)
#
#  Deve stare nella stessa cartella di verifica_collegamento_analizzatore.py.
#  Serve solo Python 3.8+ (già presente su Ubuntu). L'interfaccia si apre in una
#  finestra dedicata di Chrome/Chromium/Edge/Brave; se non ci sono, nel browser
#  predefinito (es. Firefox).
# ---------------------------------------------------------------------------
set -u

SCRIPT_PY="verifica_collegamento_analizzatore.py"
DIR="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
cd "$DIR" || { echo "Impossibile accedere alla cartella $DIR"; exit 1; }

errore() {
    echo ""
    echo "ERRORE: $*"
    if [ ! -t 0 ] && command -v zenity >/dev/null 2>&1; then
        zenity --error --title="Verifica TA CCI" --text="$*" 2>/dev/null
    elif [ ! -t 0 ] && command -v notify-send >/dev/null 2>&1; then
        notify-send "Verifica TA CCI" "$*"
    fi
    exit 1
}

[ -f "$SCRIPT_PY" ] || errore "non trovo $SCRIPT_PY nella cartella $DIR.
Metti avvia_verifica.sh e $SCRIPT_PY nella stessa cartella."

# --- crea la voce nel menu applicazioni ------------------------------------
if [ "${1:-}" = "--crea-icona" ]; then
    ICONE="$HOME/.local/share/icons"; MENU="$HOME/.local/share/applications"
    mkdir -p "$ICONE" "$MENU"
    cat > "$ICONE/verifica-ta-cci.svg" <<'SVG'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 192 192">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#22d3ee"/><stop offset="1" stop-color="#8b5cf6"/></linearGradient></defs>
<rect x="8" y="8" width="176" height="176" rx="42" fill="#0f1520"/>
<rect x="8" y="8" width="176" height="176" rx="42" fill="none" stroke="url(#g)" stroke-width="5"/>
<path d="M104 30 52 108h40l-8 54 56-80H100l4-52z" fill="url(#g)"/></svg>
SVG
    cat > "$MENU/verifica-ta-cci.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Verifica TA CCI
Comment=Verifica del collegamento dell'analizzatore al punto di consegna
Exec="$DIR/avvia_verifica.sh"
Path=$DIR
Icon=$ICONE/verifica-ta-cci.svg
Terminal=false
Categories=Utility;Science;
EOF
    chmod +x "$DIR/avvia_verifica.sh" "$MENU/verifica-ta-cci.desktop"
    command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$MENU" >/dev/null 2>&1
    echo "Icona creata: cerca \"Verifica TA CCI\" nel menu delle applicazioni."
    echo "(Se sposti la cartella del programma, rilancia ./avvia_verifica.sh --crea-icona)"
    exit 0
fi

# --- cerca un Python 3.8+ ---------------------------------------------------
PY=""
for cand in python3 python3.14 python3.13 python3.12 python3.11 python3.10 python3.9 python3.8 python; do
    command -v "$cand" >/dev/null 2>&1 || continue
    if "$cand" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then
        PY="$(command -v "$cand")"; break
    fi
done
[ -n "$PY" ] || errore "Python 3.8 o successivo non trovato.
Su Ubuntu installalo con:  sudo apt install python3"

if [ -z "${DISPLAY:-}" ] && [ -z "${WAYLAND_DISPLAY:-}" ]; then
    echo "Attenzione: non risulta un desktop grafico attivo (DISPLAY non impostato)."
    echo "Avvia il programma dalla sessione desktop, oppure usa:"
    echo "   $PY $SCRIPT_PY --non-aprire     e apri l'indirizzo indicato in un browser."
fi

echo "Avvio di Verifica TA CCI con $("$PY" --version 2>&1)..."
echo "(il programma si chiude da solo quando chiudi la sua finestra)"
exec "$PY" "$SCRIPT_PY" "$@"

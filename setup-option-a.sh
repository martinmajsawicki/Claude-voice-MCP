#!/bin/bash
# Setup Opcja A: Natywna /voice + macOS say
# Najszybsza opcja — zero dodatkowych narzedzi

set -e

echo "=== Opcja A: Claude Code /voice + macOS say ==="
echo ""

# 1. Sprawdz wersje Claude Code
echo "[1/4] Sprawdzam wersje Claude Code..."
if ! command -v claude &>/dev/null; then
    echo "BLAD: Claude Code nie jest zainstalowany."
    echo "Zainstaluj: npm install -g @anthropic-ai/claude-code"
    exit 1
fi

VERSION=$(claude --version 2>/dev/null || echo "unknown")
echo "  Wersja: $VERSION"
echo "  (wymagana >= 2.1.69 dla /voice)"

# 2. Sprawdz glos Zosia
echo ""
echo "[2/4] Sprawdzam glos Zosia (macOS TTS)..."
if say -v Zosia "Test" 2>/dev/null; then
    echo "  Zosia dziala!"
else
    echo "  Zosia nie jest zainstalowana. Instalacja:"
    echo "  System Settings > Accessibility > Spoken Content > System Voice > Manage Voices > Polish > Zosia"
    echo ""
    echo "  Sprawdzam dostepne polskie glosy..."
    say -v '?' | grep -i "pl_PL" || echo "  Brak polskich glosow. Zainstaluj Zosia w System Settings."
fi

# 3. Konfiguracja Claude Code
echo ""
echo "[3/4] Konfiguracja Claude Code..."
SETTINGS_DIR="$HOME/.claude"
SETTINGS_FILE="$SETTINGS_DIR/settings.json"

if [ -f "$SETTINGS_FILE" ]; then
    echo "  Plik settings.json istnieje: $SETTINGS_FILE"
    echo "  Sprawdz czy zawiera:"
    echo '    "language": "pl"'
    echo '    "voiceEnabled": true'
else
    echo "  Brak settings.json. Utworze po potwierdzeniu."
fi

echo ""
echo "  Aby wlaczyc recznie w Claude Code:"
echo "  1. Wpisz /config"
echo '  2. Ustaw language na "pl"'
echo "  3. Wpisz /voice aby wlaczyc dyktowanie"
echo "  4. Przytrzymaj Space i mow po polsku"

# 4. Test TTS
echo ""
echo "[4/4] Test TTS..."
say -v Zosia "Czesc! Jestem Zosia, twoj asystent glosowy." 2>/dev/null || echo "  Nie mozna przetestowac TTS (brak glosu Zosia)"

echo ""
echo "=== Setup zakonczony ==="
echo ""
echo "Nastepne kroki:"
echo "  1. Otworz Claude Code: claude"
echo "  2. Wpisz: /voice"
echo "  3. Przytrzymaj Space i mow po polsku"
echo "  4. Aby uslyszec odpowiedz: skopiuj tekst i uzyj ./scripts/speak.sh"

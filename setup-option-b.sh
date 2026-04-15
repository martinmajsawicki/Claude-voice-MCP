#!/bin/bash
# Setup Opcja B: VoiceMode MCP — pelna dwukierunkowa rozmowa
# Wymaga: brew, python 3.10+

set -e

echo "=== Opcja B: VoiceMode MCP ==="
echo ""

# 1. Sprawdz zaleznosci systemowe
echo "[1/5] Sprawdzam zaleznosci systemowe..."

MISSING=()
command -v ffmpeg &>/dev/null || MISSING+=("ffmpeg")
command -v node &>/dev/null || MISSING+=("node")

# Sprawdz portaudio
if ! brew list portaudio &>/dev/null 2>&1; then
    MISSING+=("portaudio")
fi

if [ ${#MISSING[@]} -gt 0 ]; then
    echo "  Brakujace pakiety: ${MISSING[*]}"
    echo "  Instaluje..."
    brew install "${MISSING[@]}"
else
    echo "  Wszystkie zaleznosci OK"
fi

# 2. Sprawdz Python
echo ""
echo "[2/5] Sprawdzam Python..."
PYTHON_VERSION=$(python3 --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+')
echo "  Python: $PYTHON_VERSION"

if ! command -v uv &>/dev/null; then
    echo "  Instaluje uv (package manager)..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    echo "  uv zainstalowany. Moze byc potrzebny restart shella."
else
    echo "  uv: OK"
fi

# 3. Instalacja VoiceMode
echo ""
echo "[3/5] Instalacja VoiceMode..."
echo ""
echo "  Masz dwie opcje instalacji:"
echo ""
echo "  OPCJA 1 — Plugin (w Claude Code):"
echo "    claude plugin marketplace add mbailey/voicemode"
echo "    claude plugin install voicemode@voicemode"
echo "    (potem w sesji Claude Code): /voicemode:install"
echo ""
echo "  OPCJA 2 — MCP server (z terminala):"
echo "    uvx voice-mode-install"
echo "    claude mcp add --scope user voicemode -- uvx --refresh voice-mode"
echo ""

read -p "Zainstalowac jako MCP server teraz? (y/n): " INSTALL_MCP
if [ "$INSTALL_MCP" = "y" ]; then
    echo "  Uruchamiam voice-mode-install..."
    uvx voice-mode-install
    claude mcp add --scope user voicemode -- uvx --refresh voice-mode
    echo "  VoiceMode MCP zainstalowany!"
fi

# 4. Konfiguracja trybu lokalnego vs cloud
echo ""
echo "[4/5] Konfiguracja backend..."
echo ""
echo "  TRYB LOKALNY (prywatnosc, bez API key):"
echo "    VoiceMode uzyje whisper.cpp (STT) + Kokoro (TTS)"
echo "    Modele zostana pobrane automatycznie przy pierwszym uzyciu"
echo ""
echo "  TRYB CLOUD (lepsza jakosc):"
echo "    Wymaga OPENAI_API_KEY"
echo "    VoiceMode uzyje OpenAI Whisper (STT) + OpenAI TTS (TTS)"
echo ""

if [ -n "$OPENAI_API_KEY" ]; then
    echo "  OPENAI_API_KEY wykryty — tryb cloud dostepny"
else
    echo "  OPENAI_API_KEY nie ustawiony — uzyje trybu lokalnego"
    echo "  Aby ustawic: export OPENAI_API_KEY=your-key"
fi

# 5. Instrukcje uzycia
echo ""
echo "[5/5] Gotowe!"
echo ""
echo "=== Jak uzywac ==="
echo ""
echo "  Jako plugin:"
echo "    1. Otworz Claude Code: claude"
echo "    2. Wpisz: /voicemode:converse"
echo "    3. Mow! VoiceMode wykryje cisze automatycznie"
echo ""
echo "  Jako MCP:"
echo "    1. claude converse"
echo "    2. Mow naturalnie"
echo ""
echo "  Przerwanie odpowiedzi: zacznij mowic w trakcie"
echo ""
echo "Wiecej: https://github.com/mbailey/voicemode"

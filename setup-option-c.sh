#!/bin/bash
# Setup Opcja C: Custom Pipeline — mlx-whisper + Piper TTS
# 100% lokalne, pelna kontrola

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
MODELS_DIR="$SCRIPT_DIR/models"

echo "=== Opcja C: Custom Pipeline (mlx-whisper + Piper) ==="
echo ""

# 1. Sprawdz mlx-whisper
echo "[1/5] Sprawdzam mlx-whisper..."
if python3 -c "import mlx_whisper" 2>/dev/null; then
    echo "  mlx-whisper: OK"
else
    echo "  mlx-whisper nie znaleziony. Instaluje..."
    pip install mlx-whisper
fi

# 2. Instalacja Piper TTS
echo ""
echo "[2/5] Instalacja Piper TTS..."
if command -v piper &>/dev/null || python3 -c "import piper" 2>/dev/null; then
    echo "  piper-tts: OK"
else
    echo "  Instaluje piper-tts..."
    pip install piper-tts
fi

# 3. Pobieranie polskich modeli glosowych
echo ""
echo "[3/5] Pobieranie polskich modeli glosowych..."
mkdir -p "$MODELS_DIR/piper"

VOICES=(
    "pl_PL-darkman-medium"
    "pl_PL-gosia-medium"
)

BASE_URL="https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/pl/pl_PL"

for VOICE in "${VOICES[@]}"; do
    # Wyodrebnij nazwe glosu i jakosc
    # Format: pl_PL-NAME-QUALITY
    NAME=$(echo "$VOICE" | sed 's/pl_PL-//' | sed 's/-[^-]*$//')
    QUALITY=$(echo "$VOICE" | grep -oE '[^-]+$')

    ONNX_FILE="$MODELS_DIR/piper/${VOICE}.onnx"
    JSON_FILE="$MODELS_DIR/piper/${VOICE}.onnx.json"

    if [ -f "$ONNX_FILE" ] && [ -f "$JSON_FILE" ]; then
        echo "  $VOICE: juz pobrany"
    else
        echo "  Pobieram $VOICE..."
        curl -L -o "$ONNX_FILE" \
            "${BASE_URL}/${NAME}/${QUALITY}/${VOICE}.onnx" 2>/dev/null || echo "  UWAGA: Nie udalo sie pobrac $VOICE.onnx"
        curl -L -o "$JSON_FILE" \
            "${BASE_URL}/${NAME}/${QUALITY}/${VOICE}.onnx.json" 2>/dev/null || echo "  UWAGA: Nie udalo sie pobrac $VOICE.onnx.json"
    fi
done

# 4. Instalacja dodatkowych zaleznosci
echo ""
echo "[4/5] Instalacja dodatkowych zaleznosci..."
pip install sounddevice numpy 2>/dev/null || echo "  sounddevice/numpy juz zainstalowane"
brew list ffmpeg &>/dev/null || brew install ffmpeg

# 5. Test
echo ""
echo "[5/5] Testowanie..."

# Test TTS
echo "  Test Piper TTS..."
GOSIA_MODEL="$MODELS_DIR/piper/pl_PL-gosia-medium.onnx"
if [ -f "$GOSIA_MODEL" ]; then
    echo "Czesc, jestem Gosia. Twoj lokalny asystent glosowy." | \
        piper --model "$GOSIA_MODEL" --output_file /tmp/voice-test.wav 2>/dev/null && \
        afplay /tmp/voice-test.wav 2>/dev/null && \
        echo "  TTS dziala!" || echo "  TTS wymaga dodatkowej konfiguracji"
    rm -f /tmp/voice-test.wav
else
    echo "  Model Gosia nie pobrany — pomijam test TTS"
fi

# Test STT
echo "  Test mlx-whisper..."
python3 -c "import mlx_whisper; print('  mlx-whisper OK')" 2>/dev/null || echo "  mlx-whisper wymaga sprawdzenia"

echo ""
echo "=== Setup zakonczony ==="
echo ""
echo "Uzycie:"
echo "  Pelna petla rozmowy:  python3 $SCRIPT_DIR/scripts/voice-loop.py"
echo "  Tylko STT (sluchaj):  $SCRIPT_DIR/scripts/listen.sh"
echo "  Tylko TTS (mow):      echo 'tekst' | $SCRIPT_DIR/scripts/speak.sh"
echo ""
echo "Modele Piper: $MODELS_DIR/piper/"

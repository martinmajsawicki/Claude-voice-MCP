#!/bin/bash
# speak.sh — TTS wrapper z auto-detekcja backendu
# Uzycie: echo "tekst" | ./speak.sh
#         ./speak.sh "tekst do przeczytania"
#         ./speak.sh --backend piper "tekst"
#         ./speak.sh --backend say "tekst"
#         ./speak.sh --backend openai "tekst"

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
MODELS_DIR="$(dirname "$SCRIPT_DIR")/models/piper"
DEFAULT_PIPER_MODEL="pl_PL-gosia-medium"
BACKEND=""

# Parsuj argumenty
while [[ $# -gt 0 ]]; do
    case $1 in
        --backend)
            BACKEND="$2"
            shift 2
            ;;
        --model)
            DEFAULT_PIPER_MODEL="$2"
            shift 2
            ;;
        --list-backends)
            echo "Dostepne backendy:"
            echo "  say     — macOS Zosia (wbudowany, robotyczny)"
            echo "  piper   — Piper TTS (lokalny, naturalny)"
            echo "  openai  — OpenAI TTS API (cloud, najlepsza jakosc)"
            exit 0
            ;;
        --help|-h)
            echo "Uzycie: echo 'tekst' | $0 [--backend say|piper|openai] [--model nazwa]"
            echo "        $0 [opcje] 'tekst do przeczytania'"
            echo ""
            echo "Opcje:"
            echo "  --backend    Wybierz backend TTS (say, piper, openai)"
            echo "  --model      Model Piper (domyslnie: pl_PL-gosia-medium)"
            echo "  --list-backends  Pokaz dostepne backendy"
            exit 0
            ;;
        *)
            TEXT="$1"
            shift
            ;;
    esac
done

# Odczytaj tekst z stdin jesli nie podano jako argument
if [ -z "$TEXT" ]; then
    TEXT=$(cat)
fi

if [ -z "$TEXT" ]; then
    echo "Blad: Brak tekstu do przeczytania" >&2
    exit 1
fi

# Auto-detekcja backendu
if [ -z "$BACKEND" ]; then
    if command -v piper &>/dev/null && [ -f "$MODELS_DIR/${DEFAULT_PIPER_MODEL}.onnx" ]; then
        BACKEND="piper"
    elif [ "$(uname)" = "Darwin" ]; then
        BACKEND="say"
    elif [ -n "$OPENAI_API_KEY" ]; then
        BACKEND="openai"
    else
        echo "Blad: Nie znaleziono zadnego backendu TTS" >&2
        echo "Zainstaluj Piper (pip install piper-tts) lub uzyj macOS (say)" >&2
        exit 1
    fi
fi

case "$BACKEND" in
    say)
        # macOS TTS z glosem Zosia
        say -v Zosia "$TEXT"
        ;;
    piper)
        MODEL_PATH="$MODELS_DIR/${DEFAULT_PIPER_MODEL}.onnx"
        if [ ! -f "$MODEL_PATH" ]; then
            echo "Blad: Model $MODEL_PATH nie istnieje" >&2
            echo "Uruchom setup-option-c.sh aby pobrac modele" >&2
            exit 1
        fi
        TMPFILE=$(mktemp /tmp/speak-XXXXXX.wav)
        echo "$TEXT" | piper --model "$MODEL_PATH" --output_file "$TMPFILE" 2>/dev/null
        afplay "$TMPFILE" 2>/dev/null || aplay "$TMPFILE" 2>/dev/null
        rm -f "$TMPFILE"
        ;;
    openai)
        if [ -z "$OPENAI_API_KEY" ]; then
            echo "Blad: OPENAI_API_KEY nie ustawiony" >&2
            exit 1
        fi
        TMPFILE=$(mktemp /tmp/speak-XXXXXX.mp3)
        curl -s "https://api.openai.com/v1/audio/speech" \
            -H "Authorization: Bearer $OPENAI_API_KEY" \
            -H "Content-Type: application/json" \
            -d "{\"model\":\"tts-1\",\"input\":\"$TEXT\",\"voice\":\"nova\"}" \
            -o "$TMPFILE"
        afplay "$TMPFILE" 2>/dev/null || mpv "$TMPFILE" 2>/dev/null
        rm -f "$TMPFILE"
        ;;
    *)
        echo "Blad: Nieznany backend '$BACKEND'" >&2
        echo "Dostepne: say, piper, openai" >&2
        exit 1
        ;;
esac

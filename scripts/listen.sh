#!/bin/bash
# listen.sh — STT wrapper z mlx-whisper
# Nagrywa audio z mikrofonu i transkrybuje na tekst
# Uzycie: ./listen.sh
#         ./listen.sh --duration 10
#         ./listen.sh --file nagranie.wav

set -e

DURATION=5
AUDIO_FILE=""
MODEL="mlx-community/whisper-small-mlx"
LANGUAGE="pl"

while [[ $# -gt 0 ]]; do
    case $1 in
        --duration|-d)
            DURATION="$2"
            shift 2
            ;;
        --file|-f)
            AUDIO_FILE="$2"
            shift 2
            ;;
        --model|-m)
            MODEL="$2"
            shift 2
            ;;
        --language|-l)
            LANGUAGE="$2"
            shift 2
            ;;
        --help|-h)
            echo "Uzycie: $0 [opcje]"
            echo ""
            echo "Opcje:"
            echo "  --duration N   Czas nagrywania w sekundach (domyslnie: 5)"
            echo "  --file PATH    Transkrybuj istniejacy plik audio"
            echo "  --model NAME   Model Whisper (domyslnie: whisper-large-v3-mlx)"
            echo "  --language CODE Jezyk (domyslnie: pl)"
            exit 0
            ;;
        *)
            echo "Nieznana opcja: $1" >&2
            exit 1
            ;;
    esac
done

# Nagrywanie jesli nie podano pliku
if [ -z "$AUDIO_FILE" ]; then
    AUDIO_FILE=$(mktemp /tmp/listen-XXXXXX.wav)
    CLEANUP=true

    echo "Nagrywam przez ${DURATION}s... (mow teraz)" >&2

    # macOS: uzyj rec (SoX) lub ffmpeg
    if command -v rec &>/dev/null; then
        rec -q "$AUDIO_FILE" trim 0 "$DURATION" 2>/dev/null
    elif command -v ffmpeg &>/dev/null; then
        ffmpeg -f avfoundation -i ":0" -t "$DURATION" -y -loglevel quiet "$AUDIO_FILE" 2>/dev/null
    else
        # Fallback: Python sounddevice
        python3 -c "
import sounddevice as sd
import numpy as np
import wave
fs = 16000
duration = $DURATION
print('Nagrywam...', flush=True)
audio = sd.rec(int(duration * fs), samplerate=fs, channels=1, dtype='int16')
sd.wait()
with wave.open('$AUDIO_FILE', 'w') as wf:
    wf.setnchannels(1)
    wf.setsampwidth(2)
    wf.setframerate(fs)
    wf.writeframes(audio.tobytes())
" 2>/dev/null
    fi

    echo "Nagrywanie zakonczone." >&2
else
    CLEANUP=false
fi

# Transkrypcja z mlx-whisper
echo "Transkrybuje..." >&2

python3 -c "
import mlx_whisper
import json

result = mlx_whisper.transcribe(
    '$AUDIO_FILE',
    path_or_hf_repo='$MODEL',
    language='$LANGUAGE'
)
print(result['text'].strip())
" 2>/dev/null

# Cleanup
if [ "$CLEANUP" = true ]; then
    rm -f "$AUDIO_FILE"
fi

# Rozwiazywanie problemow

## STT (Speech-to-Text)

### `/voice` nie dziala w Claude Code

**Objaw:** `/voice` zwraca blad lub nie reaguje na Space

**Rozwiazania:**
1. Sprawdz wersje: `claude --version` (wymagana >= 2.1.69)
2. Zaloguj sie kontem Claude.ai: `/login` (API key nie wystarczy)
3. Daj uprawnienia do mikrofonu: System Settings > Privacy & Security > Microphone > [twoj terminal]
4. Sprawdz czy key-repeat jest wlaczony w systemie

### `/voice` transkrybuje po angielsku

**Objaw:** mowisz po polsku, ale tekst pojawia sie po angielsku

**Rozwiazanie:**
```bash
# W Claude Code wpisz /config i ustaw:
# language: pl
# Lub edytuj ~/.claude/settings.json:
{
  "language": "pl"
}
```

### mlx-whisper nie rozpoznaje polskiego

**Objaw:** transkrypcja jest niepoprawna lub pusta

**Rozwiazania:**
1. Uzyj wiekszego modelu: `whisper-large-v3-mlx` (najlepszy dla PL)
2. Sprawdz parametr language: `--language pl`
3. Sprawdz jakosc nagrania: `afplay /tmp/listen-*.wav`
4. Upewnij sie ze mikrofon dziala: System Settings > Sound > Input

### Nagrywanie nie dziala

**Objaw:** brak dzwieku w nagranym pliku

**Rozwiazania:**
1. Sprawdz uprawnienia mikrofonu dla terminala
2. Zainstaluj SoX: `brew install sox`
3. Zainstaluj ffmpeg: `brew install ffmpeg`
4. Sprawdz input device: `python3 -c "import sounddevice; print(sounddevice.query_devices())"`

---

## TTS (Text-to-Speech)

### macOS `say -v Zosia` nie dziala

**Objaw:** `say: voice not found`

**Rozwiazanie:**
1. Zainstaluj glos Zosia:
   - System Settings > Accessibility > Spoken Content
   - Kliknij "System Voice" > "Manage Voices..."
   - Znajdz "Polish" > zaznacz "Zosia"
   - Poczekaj na pobranie (~200MB)
2. Sprawdz dostepne glosy: `say -v '?' | grep pl_PL`

### Piper TTS nie generuje dzwieku

**Objaw:** piper zwraca blad lub cichy plik

**Rozwiazania:**
1. Sprawdz czy model istnieje: `ls models/piper/`
2. Sprawdz czy oba pliki sa obecne: `.onnx` i `.onnx.json`
3. Przetestuj recznie:
   ```bash
   echo "test" | piper --model models/piper/pl_PL-gosia-medium.onnx --output_file /tmp/test.wav
   afplay /tmp/test.wav
   ```
4. Pobierz modele ponownie: `./setup-option-c.sh`

### OpenAI TTS zwraca blad

**Objaw:** curl zwraca 401 lub pusty plik

**Rozwiazania:**
1. Sprawdz API key: `echo $OPENAI_API_KEY`
2. Sprawdz saldo: https://platform.openai.com/usage
3. Przetestuj:
   ```bash
   curl https://api.openai.com/v1/audio/speech \
     -H "Authorization: Bearer $OPENAI_API_KEY" \
     -H "Content-Type: application/json" \
     -d '{"model":"tts-1","input":"Test polskiego glosu","voice":"nova"}' \
     -o /tmp/test.mp3 && afplay /tmp/test.mp3
   ```

---

## VoiceMode MCP

### VoiceMode nie instaluje sie

**Objaw:** `uvx voice-mode-install` zwraca blad

**Rozwiazania:**
1. Zainstaluj uv: `curl -LsSf https://astral.sh/uv/install.sh | sh`
2. Sprawdz Python: `python3 --version` (wymagany 3.10-3.14)
3. Zainstaluj zaleznosci: `brew install ffmpeg portaudio`

### VoiceMode nie slyszec odpowiedzi

**Objaw:** Claude odpowiada tekstem ale nie glosem

**Rozwiazania:**
1. Sprawdz czy TTS backend jest skonfigurowany
2. Uzyj trybu `converse`: `claude converse` lub `/voicemode:converse`
3. Sprawdz glosnosc systemu

### VoiceMode — polski nie jest rozpoznawany

**Objaw:** mowa polska jest transkrybowana jako inny jezyk

**Rozwiazania:**
1. VoiceMode uzywa Whisper ktory auto-detektuje jezyk
2. Mow wyraznie i dluzej (krotkie frazy moga byc zle rozpoznane)
3. Jesli uzywasz cloud: OpenAI Whisper dobrze radzi sobie z polskim
4. Jesli uzywasz local: upewnij sie ze whisper.cpp ma model multilingual

---

## Ogolne

### Python packages konfliktuja

**Rozwiazanie:** Uzyj virtualenv:
```bash
python3 -m venv ~/.venvs/voice-assistant
source ~/.venvs/voice-assistant/bin/activate
pip install mlx-whisper piper-tts sounddevice numpy
```

### Latencja jest za duza

**Optymalizacje:**
1. Uzyj mniejszego modelu Whisper: `whisper-small` zamiast `large-v3`
2. Zmniejsz czas nagrywania: `--duration 3`
3. Uzyj cloud STT (OpenAI) zamiast local
4. Uzyj macOS `say` (najszybszy TTS) zamiast Piper

### Mikrofon laguje lub trzeszczy

**Rozwiazania:**
1. Zamknij inne aplikacje uzywajace mikrofonu (Zoom, Teams)
2. Uzyj zewnetrznego mikrofonu (AirPods, headset)
3. Sprawdz sample rate: powinien byc 16000 Hz dla Whisper

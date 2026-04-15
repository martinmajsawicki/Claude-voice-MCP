# Claude Voice MCP Quickstart

## English

### Why Terminal.app?

macOS microphone permissions are granted per app. In this project, microphone capture is expected to work from Terminal.app or iTerm2, not from arbitrary subprocess contexts.

### First-time setup

```bash
# Check whether the microphone works
python3 -c "import sounddevice as sd; a=sd.rec(16000,samplerate=16000,channels=1,dtype='float32'); sd.wait(); print('Mic OK:', max(abs(a[:,0])))"

# Check whether Zosia speaks
say -v Zosia "Microphone test"

# Install Python dependencies
pip install -r requirements.txt

# Check whether voice-mcp is registered
claude mcp list

# If it is missing, register it:
claude mcp add --scope user voice-mcp -- python3 /ABSOLUTE/PATH/TO/scripts/voice-mcp.py
```

If the microphone returns `0.0`, go to:

`System Settings > Privacy & Security > Microphone > Terminal.app = ON`

### Daily use

```bash
voice
voice --fast
voice --haiku
voice --opus
voice --fast --haiku
```

This starts the recorder in the background and launches Claude Code with the voice setup.

Practical limits of the current MCP flow:

- one listen round is up to `60 s` by default
- the utterance closes after `1.5 s` of silence
- speech shorter than `0.5 s` is ignored
- audio runs at `16 kHz`

When Claude loads, say or type:

```text
rozmawiajmy
```

### End the session

- `Ctrl+C` or `/exit` in Claude Code
- or manually stop the recorder with `voice --stop`

### Diagnostics

```bash
voice --status
voice --restart
```

### Session naming

At the end of a conversation, say:

```text
nazwij te sesje
```

Claude can create a summary file in `sessions/`.

## Polska wersja

### Dlaczego Terminal.app?

macOS przyznaje dostęp do mikrofonu osobno dla każdej aplikacji. W tym projekcie nagrywanie działa z Terminal.app albo iTerm2, a nie z dowolnego kontekstu subprocessów.

### Pierwsza konfiguracja

```bash
# Sprawdz czy mikrofon dziala
python3 -c "import sounddevice as sd; a=sd.rec(16000,samplerate=16000,channels=1,dtype='float32'); sd.wait(); print('Mic OK:', max(abs(a[:,0])))"

# Sprawdz czy Zosia mowi
say -v Zosia "Test mikrofonu"

# Zainstaluj zaleznosci Pythona
pip install -r requirements.txt

# Sprawdz czy voice-mcp jest zarejestrowany
claude mcp list

# Jesli nie ma, zarejestruj:
claude mcp add --scope user voice-mcp -- python3 /ABSOLUTE/PATH/TO/scripts/voice-mcp.py
```

Jeśli mikrofon zwraca `0.0`, przejdź do:

`System Settings > Privacy & Security > Microphone > Terminal.app = ON`

### Codzienna praca

```bash
voice
voice --fast
voice --haiku
voice --opus
voice --fast --haiku
```

To uruchamia recorder w tle i startuje Claude Code z konfiguracją głosową.

Praktyczne limity obecnej ścieżki MCP:

- pojedynczy nasłuch trwa domyślnie do `60 s`
- wypowiedź zamyka się po `1.5 s` ciszy
- mowa krótsza niż `0.5 s` jest ignorowana
- audio działa w `16 kHz`

Po załadowaniu Claude powiedz albo wpisz:

```text
rozmawiajmy
```

### Zakończenie sesji

- `Ctrl+C` albo `/exit` w Claude Code
- albo ręczne zatrzymanie recordera przez `voice --stop`

### Diagnostyka

```bash
voice --status
voice --restart
```

### Nazwanie sesji

Na końcu rozmowy powiedz:

```text
nazwij te sesje
```

Claude może wtedy utworzyć plik podsumowania w `sessions/`.

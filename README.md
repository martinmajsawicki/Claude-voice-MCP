# Claude Voice MCP

Speak to Claude Code and hear spoken answers back on macOS.

Built in March 2026 by Marcin Maj Sawicki + Claude.

## English

### What it is

Claude Voice MCP is a macOS-focused voice layer for Claude Code. It adds three voice tools through MCP:

- `speak()` to read text aloud with the macOS Polish voice
- `listen()` to capture speech from the microphone and transcribe it locally
- `converse()` to speak and then listen in one round trip

This is not a separate chatbot. Claude Code still works on files, runs commands, and uses its normal tools. The difference is that it can also talk and listen during that work.

### Why it exists

This setup works especially well when you are alone and want to keep looking at the screen, reading something, and dictating something at the same time. It does not always make work faster, but it often makes the workflow smoother. You can also tune the pace by choosing the model you talk to:

- `voice --haiku` for faster exchanges
- `voice --opus` for stronger reasoning with more latency

The ideal future version would likely use a strong local conversational model, but on this laptop the current hybrid setup is more practical.

### When it is useful

This project is most useful in situations where typing would interrupt the task more than speaking.

Examples:

- your hands are busy turning pages in a paper book while you want to ask Claude short questions about what you are reading
- you are reading something from another device and using your hands for that device, so speaking is easier than switching back to the keyboard
- you have a stream of short review comments, editorial notes, or design remarks that are faster to dictate than to type one by one
- you want quick spoken status updates while continuing to look at code, notes, diagrams, or a document
- you want to capture small observations continuously instead of batching them into a longer writing session later

Typical use cases include review notes, feedback on a live draft, short research questions, project check-ins, and lightweight dictation while working through material in real time.

### How it works

```text
voice (bash)
  -> generates VOICE_SESSION_TOKEN
  -> starts voice-recorder.py in the background
  -> starts a watchdog that restarts the recorder if needed
  -> launches Claude Code with a voice-oriented system prompt
       <-> voice-mcp.py (MCP server: speak / listen / converse)
            speak()    -> macOS say -v Zosia
            listen()   -> auth -> Unix socket -> recorder -> VAD + Whisper -> text
            converse() -> speak() + listen()
```

Speech-to-text runs locally with `mlx-whisper`. Text-to-speech uses macOS `say`, so the basic path stays local and simple.

### Current limits and timing

The current MCP path has a few important operational limits that come directly from the code:

- audio is captured at `16 kHz`
- VAD works on `512`-sample chunks, which is about `32 ms` per decision step
- an utterance ends after `1.5 s` of silence
- speech shorter than `0.5 s` is ignored
- the default maximum duration of a single listen round is `60 s`
- the recorder watchdog checks health every `3 s`

In practice, this means the tool is best for short to medium spoken turns rather than long uninterrupted dictation. A single spoken turn can be fairly long, but it should still be treated as roughly a one-minute unit, not a multi-minute monologue.

### Requirements

- macOS on Apple Silicon
- Terminal.app or iTerm2 with microphone permission
- Python 3.10+
- Claude Code CLI logged into a Claude.ai account
- a Polish macOS voice installed, for example `Zosia`

Python dependencies:

```bash
pip install -r requirements.txt
```

### Setup

Register the MCP server:

```bash
claude mcp add --scope user voice-mcp -- python3 /ABSOLUTE/PATH/TO/scripts/voice-mcp.py
```

Then run:

```bash
voice
```

Optional speed / model flags:

```bash
voice --fast
voice --haiku
voice --opus
voice --fast --haiku
```

When Claude starts, say or type:

```text
rozmawiajmy
```

### Diagnostics

```bash
voice --status
voice --restart
voice --stop
voice --sessions
```

### Security notes

- each session uses a random socket auth token
- suspicious microphone input is checked against prompt-injection patterns
- speech-to-text runs locally
- text-to-speech runs locally with macOS voices

### Repository layout

```text
Claude-voice-MCP/
├── voice
├── README.md
├── QUICKSTART.md
├── CLAUDE.md
├── requirements.txt
├── config/
├── docs/
├── models/
└── scripts/
```

## Polska wersja

### Czym jest ten projekt

Claude Voice MCP to warstwa głosowa dla Claude Code na macOS. Dodaje przez MCP trzy narzędzia:

- `speak()` do czytania odpowiedzi na głos przez systemowy głos macOS
- `listen()` do nasłuchu z mikrofonu i lokalnej transkrypcji
- `converse()` do połączenia mówienia i słuchania w jednym kroku

To nie jest osobny chatbot. Claude Code dalej pracuje na plikach, uruchamia komendy i korzysta ze swoich zwykłych narzędzi. Różnica polega na tym, że w czasie tej pracy może też mówić i słuchać.

### Po co to powstało

Ten styl pracy szczególnie dobrze sprawdza się wtedy, gdy jesteś sam i chcesz jednocześnie na coś patrzeć, coś czytać i coś podyktować. Nie zawsze przyspiesza pracę, ale często daje większą płynność. Tempo można też regulować doborem modelu:

- `voice --haiku` dla szybszych wymian
- `voice --opus` dla mocniejszego rozumowania kosztem czasu

Docelowo najlepszy byłby mocny model lokalny do rozmowy, ale na tym laptopie obecna hybryda jest po prostu praktyczniejsza.

### Kiedy to jest przydatne

Ten projekt najbardziej przydaje się wtedy, gdy pisanie bardziej przeszkadzałoby w zadaniu niż mówienie.

Przykłady:

- masz zajęte ręce, bo przewracasz strony papierowej książki, a chcesz zadawać Claude krótkie pytania do tego, co właśnie czytasz
- odczytujesz coś z innego urządzenia i używasz do niego rąk, więc łatwiej mówić niż wracać do klawiatury
- masz serię krótkich uwag recenzenckich, redakcyjnych albo projektowych, które szybciej podyktować niż wpisywać jedna po drugiej
- chcesz dostawać krótkie głosowe statusy, jednocześnie dalej patrząc na kod, notatki, diagram albo dokument
- chcesz łapać drobne obserwacje na bieżąco, zamiast odkładać je na późniejszą sesję pisania

Typowe zastosowania to uwagi recenzenckie, feedback do roboczego dokumentu, krótkie pytania researchowe, szybkie podsumowania stanu projektu i lekkie dyktowanie podczas pracy z materiałem na żywo.

### Jak to działa

```text
voice (bash)
  -> generuje VOICE_SESSION_TOKEN
  -> uruchamia voice-recorder.py w tle
  -> uruchamia watchdog, który w razie potrzeby restartuje recorder
  -> startuje Claude Code z promptem głosowym
       <-> voice-mcp.py (MCP server: speak / listen / converse)
            speak()    -> macOS say -v Zosia
            listen()   -> auth -> Unix socket -> recorder -> VAD + Whisper -> tekst
            converse() -> speak() + listen()
```

Rozpoznawanie mowy działa lokalnie przez `mlx-whisper`. Synteza mowy korzysta z `say` w macOS, więc podstawowa ścieżka jest lokalna i prosta.

### Obecne limity i czasy działania

Aktualna ścieżka MCP ma kilka ważnych ograniczeń operacyjnych, które wynikają bezpośrednio z kodu:

- audio jest próbkowane w `16 kHz`
- VAD działa na chunkach po `512` próbek, czyli około `32 ms` na krok decyzyjny
- wypowiedź kończy się po `1.5 s` ciszy
- mowa krótsza niż `0.5 s` jest ignorowana
- domyślny maksymalny czas pojedynczego nasłuchu to `60 s`
- watchdog recordera sprawdza stan co `3 s`

W praktyce oznacza to, że narzędzie najlepiej nadaje się do krótkich i średnich tur mówionych, a nie do bardzo długiego, nieprzerwanego dyktowania. Jedna wypowiedź może być całkiem długa, ale nadal warto myśleć o niej raczej jak o turze do około minuty niż jak o wielominutowym monologu.

### Wymagania

- macOS na Apple Silicon
- Terminal.app albo iTerm2 z dostępem do mikrofonu
- Python 3.10+
- Claude Code CLI zalogowany do Claude.ai
- zainstalowany polski głos w macOS, na przykład `Zosia`

Zależności Pythona:

```bash
pip install -r requirements.txt
```

### Konfiguracja

Zarejestruj serwer MCP:

```bash
claude mcp add --scope user voice-mcp -- python3 /ABSOLUTE/PATH/TO/scripts/voice-mcp.py
```

Potem uruchom:

```bash
voice
```

Opcjonalne flagi szybkości / modelu:

```bash
voice --fast
voice --haiku
voice --opus
voice --fast --haiku
```

Po starcie Claude powiedz albo wpisz:

```text
rozmawiajmy
```

### Diagnostyka

```bash
voice --status
voice --restart
voice --stop
voice --sessions
```

### Uwagi bezpieczeństwa

- każda sesja używa losowego tokenu autoryzacji socketu
- podejrzane treści z mikrofonu są sprawdzane pod kątem wzorców prompt injection
- rozpoznawanie mowy działa lokalnie
- synteza mowy działa lokalnie przez głosy macOS

### Struktura repozytorium

```text
Claude-voice-MCP/
├── voice
├── README.md
├── QUICKSTART.md
├── CLAUDE.md
├── requirements.txt
├── config/
├── docs/
├── models/
└── scripts/
```

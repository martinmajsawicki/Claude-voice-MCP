# Tryb ciąglej rozmowy — design doc

## Cel

Hands-free rozmowa z Claude Code: włączasz tryb → rozmawiasz bez naciskania przycisków → wyłączasz.

## Audyt kompatybilności istniejących opcji

| Wymaganie | Opcja A: `/voice` | Opcja B: VoiceMode MCP | Opcja C: Custom |
|---|---|---|---|
| Hands-free (bez przycisków) | **NIE** — wymaga Space | **CZĘŚCIOWO** — Claude-driven loop, nie system-driven | **TAK** — pełna kontrola |
| VAD (auto-koniec wypowiedzi) | **NIE** | **TAK** — WebRTC VAD | **TAK** — Silero VAD |
| Barge-in (przerwanie TTS) | **N/A** | **NIE** — PR#238 otwarty, nie zmergowany | **TAK** — do zaimplementowania |
| Filtrowanie co mówić | **N/A** | **NIE** — mówi cokolwiek Claude poda | **TAK** — 3 warstwy |
| Polski TTS | **TAK** — Zosia (robotyczny) | **NIE** — Kokoro nie wspiera PL | **TAK** — Piper (4 głosy PL) |
| Polski STT | **TAK** — cloud | **TAK** — Whisper multilingual | **TAK** — mlx-whisper |
| Continuous loop | **NIE** | **CZĘŚCIOWO** — zależy od promptu | **TAK** — system-driven |

### Werdykt

- **Opcja A: ODPADA** — wymaga trzymania Space, zero dwukierunkowości
- **Opcja B: NIE SPEŁNIA WYMAGAŃ** — brak polskiego TTS, brak barge-in (PR niezmerowany),
  pętla zależy od LLM a nie systemu, brak filtrowania warstw audio
- **Opcja C: JEDYNA VIABLE** — pełna kontrola nad VAD, barge-in, warstwami, polskim TTS

**Decyzja: budujemy Opcję C jako jedyną ścieżkę do docelowego trybu ciągłej rozmowy.**

VoiceMode MCP może być przydatny jako inspiracja architektoniczna, ale nie jako runtime.

---

## Architektura

```
                    ┌─────────────────────────────────┐
                    │      CONTINUOUS VOICE LOOP       │
                    │                                  │
 [Mikrofon] ──────►│  VAD (Silero) ── cisza 1.5s? ──►│──── mlx-whisper ──► tekst
                    │       │                          │         │
                    │       │ mowa wykryta             │         │
                    │       │ podczas TTS?             │         ▼
                    │       │                          │   Claude Code CLI
                    │       ▼                          │    (claude -p)
                    │  BARGE-IN                        │         │
                    │  → stop TTS                      │         │
                    │  → nagrywaj                      │         ▼
                    │                                  │   Output Parser
 [Głośnik] ◄───────│  TTS (Piper/say/OpenAI) ◄───────│──── Klasyfikator
                    │                                  │    warstw audio
                    └─────────────────────────────────┘
```

## 1. Rozpoznawanie końca wypowiedzi (VAD)

### Mechanizm: Silero VAD + próg ciszy

- **Silero VAD** — 16KB model, działa na CPU, <1ms latencja
- **Próg ciszy:** 1.5s bez mowy → koniec wypowiedzi
- **Safety word:** "gotowe" lub "koniec" — hard-trigger (np. kiedy user myśli 3s między zdaniami)
- **Minimalny czas wypowiedzi:** 0.5s — ignoruj krótsze dźwięki (kaszlnięcia, westchnienia)

### Flow nagrywania

```
IDLE (nasłuchuj VAD)
  │
  ├─ mowa wykryta → START nagrywania
  │                    │
  │                    ├─ cisza < 1.5s → kontynuuj nagrywanie
  │                    ├─ cisza >= 1.5s → STOP → transkrybuj → wyślij do Claude
  │                    └─ safety word → STOP → transkrybuj → wyślij do Claude
  │
  └─ brak mowy → kontynuuj nasłuchiwanie
```

### Parametry konfiguracyjne

```python
VAD_THRESHOLD = 0.5        # czułość VAD (0.0-1.0)
SILENCE_DURATION = 1.5     # sekundy ciszy = koniec wypowiedzi
MIN_SPEECH_DURATION = 0.5  # ignoruj dźwięki krótsze niż 0.5s
SAFETY_WORDS = ["gotowe", "koniec", "wyślij"]
```

## 2. Wtrącenia / barge-in

### Trzy scenariusze

| Scenariusz | Detekcja | Reakcja |
|---|---|---|
| TTS gra odpowiedź | VAD wykrywa mowę | Stop TTS → nagrywaj → transkrybuj → wyślij |
| Claude wykonuje operację | VAD wykrywa mowę | Nagrywaj → dodaj do kolejki wtrąceń |
| Claude idle | VAD wykrywa mowę | Normalny flow |

### Strategia: kolejka wtrąceń (faza 1)

```
Wtrącenie podczas operacji Claude:
  1. Nagrywaj i transkrybuj wtrącenie
  2. Zapisz w kolejce: {"text": "...", "timestamp": "..."}
  3. Po zakończeniu operacji Claude:
     - Dołącz wtrącenia do kontekstu
     - Wyślij: "User wtrącił w trakcie: '{wtrącenie}'. Uwzględnij to."
```

### Strategia: kill + retry (faza 2, upgrade)

```
Wtrącenie "krytyczne" (np. "stop", "nie", "anuluj"):
  1. Wykryj keyword w transkrypcji
  2. SIGINT do procesu Claude CLI
  3. Wyślij nowy prompt z kontekstem:
     "Wykonywałeś [operacja] ale user przerwał mówiąc: '[wtrącenie]'"
```

### Słowa kluczowe przerwania (kill triggers)

```python
KILL_TRIGGERS = ["stop", "anuluj", "przerwij", "nie nie nie", "cancel"]
```

## 3. Warstwy wokalizacji

### Warstwa 1: ZAWSZE mów (verbatim)

- Finalna odpowiedź tekstowa do usera
- Pytania Claude ("Który plik?", "Chcesz kontynuować?")
- Błędy i ostrzeżenia
- Potwierdzenia ("Gotowe, zmieniłem 3 pliki")

### Warstwa 2: SKRÓCONY status (1-zdaniowe streszczenie)

- "Czytam plik auth.ts..."
- "Edytuję 3 pliki..."
- "Uruchamiam testy..."
- "Szukam w kodzie..."

NIE czytaj pełnej zawartości tool calls — tylko streszczenie akcji.

### Warstwa 3: CISZA (nigdy nie mów)

- Zawartość czytanych plików
- Diffy kodu i edycje
- Logi z terminala i output komend
- Wewnętrzne rozumowanie Claude

### Klasyfikacja output

```python
def classify_output(chunk: str) -> int:
    """Zwraca warstwę wokalizacji: 1, 2 lub 3."""

    # Warstwa 3: tool outputs (cisza)
    if is_tool_output(chunk):
        return 3

    # Warstwa 2: tool calls (streszczenie)
    if is_tool_call(chunk):
        return 2

    # Warstwa 1: tekst odpowiedzi (mów)
    return 1

def summarize_tool_call(tool_name: str, args: dict) -> str:
    """Generuje krótkie streszczenie tool call."""
    summaries = {
        "Read": f"Czytam {args.get('file_path', 'plik')}...",
        "Edit": f"Edytuję {args.get('file_path', 'plik')}...",
        "Write": f"Tworzę {args.get('file_path', 'plik')}...",
        "Bash": f"Uruchamiam komendę...",
        "Grep": f"Szukam w kodzie...",
        "Glob": f"Szukam plików...",
    }
    return summaries.get(tool_name, f"Wykonuję {tool_name}...")
```

## 4. Stany maszyny (state machine)

```
┌──────────┐     mowa       ┌────────────┐    cisza 1.5s    ┌──────────────┐
│          │  wykryta        │            │  lub safety word │              │
│  IDLE    ├────────────────►│ RECORDING  ├─────────────────►│ TRANSCRIBING │
│          │                 │            │                  │              │
└────┬─────┘                 └─────┬──────┘                  └──────┬───────┘
     │                             │                                │
     │                             │ barge-in                       │ tekst gotowy
     │                             │ (TTS gra)                      │
     │                             │                                ▼
     │                             ▼                         ┌──────────────┐
     │                      ┌─────────────┐                  │              │
     │                      │  STOP TTS   │                  │ SENDING TO   │
     │                      │  + RECORD   │                  │ CLAUDE       │
     │                      └─────────────┘                  │              │
     │                                                       └──────┬───────┘
     │                                                              │
     │         odpowiedź                                            │
     │         zakończona     ┌──────────────┐    odpowiedź         │
     │◄───────────────────────│              │◄─────────────────────┘
     │                        │ SPEAKING     │
     │                        │ (TTS output) │
     │                        │              │
     │                        └──────┬───────┘
     │                               │
     │         barge-in              │
     │         (mowa wykryta)        │
     │                               ▼
     │                        ┌──────────────┐
     │                        │ INTERRUPTED  │
     │                        │ → stop TTS   │
     └────────────────────────│ → RECORDING  │
                              └──────────────┘
```

## 5. Zależności

```
silero-vad          # VAD (Voice Activity Detection)
mlx-whisper         # STT (już zainstalowany)
piper-tts           # TTS (lub say/openai)
sounddevice         # audio I/O
numpy               # audio processing
```

## 6. Fazy implementacji

### Faza 1: MVP continuous mode
- [x] VAD z Silero + próg ciszy 1.5s
- [x] Continuous recording loop
- [x] Klasyfikacja output (3 warstwy)
- [x] Podstawowy barge-in (stop TTS)
- [ ] Kolejka wtrąceń (bufor podczas operacji Claude)

### Faza 2: Polish & UX
- [ ] Safety words ("gotowe", "koniec")
- [ ] Kill triggers ("stop", "anuluj")
- [ ] Dźwiękowe cue (beep na start/stop nagrywania)
- [ ] Konfiguracja czułości VAD
- [ ] Streaming TTS (nie czekaj na pełną odpowiedź)

### Faza 3: Advanced
- [ ] Streaming transcription (whisper.cpp --stream zamiast batch)
- [ ] Semantic endpoint detection (czy zdanie jest kompletne?)
- [ ] Multi-turn context window (pamiętaj historię rozmowy)
- [ ] Integracja z Claude Code hooks (auto-trigger na events)

# Voice + AI na macOS — przeglad rynku (marzec 2026)

Research przeprowadzony 29 marca 2026. Cel: znalezc gotowe rozwiazania i sciezki ulepszenia
naszego voice assistant (Silero VAD + mlx-whisper + macOS say + Claude CLI).

---

## Gotowe rozwiazania do obserwowania

### MCP Servers (integracja z Claude Code)

**VoiceMode MCP** — github.com/mbailey/voicemode
- Najdojrzalszy MCP voice server. Whisper.cpp (STT) + Kokoro (TTS). Smart silence detection.
- Problem: Kokoro nie wspiera polskiego TTS. Barge-in niezmerowany (PR otwarty).
- Obserwuj: czy dodadza polski TTS i czy zmerguja barge-in.

**voice-mcp (shreyaskarnik)** — github.com/shreyaskarnik/voice-mcp
- Apple Silicon first. Voxtral-Mini-4B + Kokoro via mlx-audio. Calkowicie lokalne.
- Problem: STT wspiera 13 jezykow, polski NIE jest wsrod nich.

**mcp-voice-hooks (johnmatthewtennant)** — github.com/johnmatthewtennant/mcp-voice-hooks
- Interesujace podejscie: Web Speech API (przegladarka) do STT, macOS voices do TTS.
- Najblizsza implementacja barge-in — voice input przez hooks, nie blokuje sesji Claude.
- Zero instalacji, zero API keys.

### Frameworki do voice agents

**Pipecat** — github.com/pipecat-ai/pipecat
- Najdojrzalszy framework do budowania voice agentow. Python, open source.
- ROZWIAZUJE problem barge-in: VAD wykrywa mowe → natychmiast anuluje TTS → nowe nagrywanie.
- SmartTurn v3 — AI model (65ms local inference) ktory rozpoznaje czy user skonczyl mowic
  (zamiast naiwnego progu ciszy). Rozwiazuje problem "mysle miedzy zdaniami".
- Demo macOS local: github.com/kwindla/macos-local-voice-agents
  - Silero VAD + MLX Whisper + Kokoro TTS + SmartTurn + local LLM
  - Latencja voice-to-voice: <800ms na M-series Mac
- To jest NAJLEPSZA sciezka rozwoju jesli chcemy zaawansowany barge-in i turn detection.

**mac-echo (realtime-ai)** — github.com/realtime-ai/mac-echo
- Natywna appka macOS. SenseVoice (STT) + CosyVoice (TTS) via MLX.
- Obsluguje przerywanie TTS. EN/ZH/JA/KO — brak polskiego.

### Hooks-based (output-only voice)

**AgentVibes (paulpreibisch)** — github.com/paulpreibisch/AgentVibes
- 19 osobowosci glosowych dla Claude Code. ElevenLabs (cloud) + Piper (fallback).
- Hooks: TTS na start/koniec taskow. Nie jest pelna petla rozmowy (tylko output).

### VS Code

**VoxPilot** — on-device voice-to-code. Moonshine ASR (27-65MB ONNX). Tylko angielski.

---

## Lepsze modele STT (Speech-to-Text)

### Parakeet v3 (NVIDIA) — KLUCZOWE ODKRYCIE

- **Wspiera polski** (25 jezykow europejskich)
- Lepsza jakosc niz Whisper large-v3 na jezykach europejskich
- 110x realtime factor na M4 Pro
- Dostepny jako `parakeet-mlx` (github.com/senstella/parakeet-mlx)
- Wersja ze streamingiem: github.com/EliFuzz/parakeet-mlx (dodaje noise reduction)
- **Rekomendacja**: przetestowac jako zamiennik mlx-whisper dla polskiego

### WhisperKit (argmax)

- Natywny Swift, Apple Neural Engine + MLX. Streaming, ~0.45s latencja.
- ICML 2025. github.com/argmaxinc/WhisperKit.
- Wspiera polski (Whisper models). Ale wymaga Swift, nie Python.

### Podsumowanie STT

| Model | Polski | Streaming | Apple Silicon | Latencja |
|---|---|---|---|---|
| mlx-whisper small (obecny) | Tak | Nie | Tak (MLX) | 0.8s/5s audio |
| **Parakeet v3 (parakeet-mlx)** | **Tak** | Czesciowo | **Tak (MLX)** | **Szybszy niz Whisper** |
| WhisperKit | Tak | Tak | Tak (ANE+MLX) | 0.45s mean |
| Voxtral-Mini-4B | Nie (13 langs) | Tak | Tak (mlx-audio) | 240ms-2.4s |

---

## Lepsze modele TTS (Text-to-Speech)

### Chatterbox Multilingual (Resemble AI) — KLUCZOWE ODKRYCIE

- **Wspiera polski** (23 jezyki)
- Licencja MIT, open source
- Jakosc bliska ElevenLabs
- Klonowanie glosu z 3-sekundowego sampla
- Kontrola emocji w mowie
- github.com/resemble-ai/chatterbox
- Dostepny przez mlx-audio
- **Rekomendacja**: przetestowac jako zamiennik Zosi — drastyczna poprawa jakosci

### XTTS-v2 (Coqui)

- 17 jezykow, w tym polski. Klonowanie glosu. Streaming <200ms.
- Coqui jako firma zamknieta (grudzien 2025), ale modele dalej dostepne.

### Podsumowanie TTS

| Model | Polski | Jakosc | Klonowanie | Licencja |
|---|---|---|---|---|
| macOS Zosia (obecny) | Tak | Slaba (robot) | Nie | Systemowy |
| Piper PL | Tak | Srednia | Nie | Open source |
| **Chatterbox Multilingual** | **Tak** | **Bardzo dobra** | **Tak (3s)** | **MIT** |
| XTTS-v2 | Tak | Dobra | Tak (6s) | CPML |
| Kokoro-82M | Nie | Dobra | Nie | Apache 2.0 |
| ElevenLabs (cloud) | Tak | Najlepsza | Tak | Platny |

---

## Co mozna poprawic w naszym pipeline

### 1. Natychmiastowe ulepszenia (drop-in)
- **Chatterbox zamiast Zosi** — drastycznie lepszy polski glos, loklany, MIT
- **Parakeet v3 zamiast whisper-small** — lepsza jakosc polskiego STT

### 2. Architektoniczne (wieksze zmiany)
- **SmartTurn zamiast naiwnego progu ciszy** — AI rozpoznaje koniec wypowiedzi (65ms)
- **Sentence-level TTS streaming** — czytaj odpowiedz w trakcie generowania, nie po zakonczeniu
- **Pipecat jako framework** — gotowa architektura barge-in, turn detection, pipeline management

### 3. Barge-in
- **Sluchawki (AirPods)** — najprostsze rozwiazanie, eliminuje echo
- **Pipecat model** — natychmiastowe anulowanie TTS na VAD trigger
- **AEC (Acoustic Echo Cancellation)** — speexdsp, ale brak gotowego Python wrappera na macOS

---

## Zrodla

- VoiceMode MCP: github.com/mbailey/voicemode
- voice-mcp: github.com/shreyaskarnik/voice-mcp
- mcp-voice-hooks: github.com/johnmatthewtennant/mcp-voice-hooks
- Pipecat: github.com/pipecat-ai/pipecat
- macOS local voice agents: github.com/kwindla/macos-local-voice-agents
- Parakeet MLX: github.com/senstella/parakeet-mlx
- Parakeet MLX streaming: github.com/EliFuzz/parakeet-mlx
- Chatterbox: github.com/resemble-ai/chatterbox
- mlx-audio: github.com/Blaizzy/mlx-audio
- AgentVibes: github.com/paulpreibisch/AgentVibes
- WhisperKit: github.com/argmaxinc/WhisperKit
- SmartTurn: github.com/pipecat-ai/smart-turn
- mac-echo: github.com/realtime-ai/mac-echo

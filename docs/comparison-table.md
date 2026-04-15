# Szczegolowe porownanie opcji Voice Assistant

## Macierz decyzyjna

| Kryterium | Opcja A: Natywna | Opcja B: VoiceMode MCP | Opcja C: Custom Pipeline |
|---|---|---|---|
| **Czas setup** | 5 min | 15 min | 30-60 min |
| **STT engine** | Claude Code cloud | Whisper cloud/local | mlx-whisper (local) |
| **TTS engine** | macOS Zosia | Kokoro/OpenAI | Piper / mlx-audio |
| **Jakosc polskiego STT** | Dobra | Dobra-Swietna | Swietna (large-v3) |
| **Jakosc polskiego TTS** | Slaba (robotyczny) | Srednia-Dobra | Srednia |
| **Dwukierunkowosc** | Nie | Tak | Tak |
| **Latencja STT** | ~1-2s | ~1-3s | ~2-4s (local) |
| **Latencja TTS** | <0.5s | ~1-2s | ~1-3s |
| **Prywatnosc** | STT = cloud | Opcja full local | 100% local |
| **Koszt** | $0 | $0-$20/mies | $0 |
| **API keys wymagane** | Nie (Claude.ai auth) | Opcjonalnie OpenAI | Nie |
| **Offline** | Nie | Opcjonalnie | Tak |
| **Kustomizacja** | Minimalna | Srednia | Pelna |
| **Stabilnosc** | Bardzo dobra | Dobra | Zalezy od implementacji |

## Kiedy ktora opcja?

### Opcja A — najlepsza gdy:
- Chcesz zaczac w 5 minut
- Glownie piszesz, glos to dodatek
- Nie przeszkadza Ci robotyczny glos
- Potrzebujesz tylko STT (mowisz do Claude)

### Opcja B — najlepsza gdy:
- Chcesz prawdziwej rozmowy (mowisz i slyszysz)
- Akceptujesz dependency na VoiceMode
- Masz (lub chcesz) OpenAI API key dla lepszej jakosci
- Zalezy Ci na smart silence detection

### Opcja C — najlepsza gdy:
- Prywatnosc jest priorytetem
- Chcesz pelnej kontroli nad pipeline
- Masz Apple Silicon i chcesz wykorzystac mlx
- Lubisz budowac wlasne narzedzia
- Planujesz customowy workflow (np. nagrywanie spotkan)

## Mozliwosci upgrade'u

```
Opcja A (MVP)
  |
  +---> Dodaj Piper TTS (lepsza jakosc mowy)
  |       = Opcja A + lepszy TTS
  |
  +---> Przejdz na VoiceMode MCP
  |       = Opcja B (pelna rozmowa)
  |
  +---> Dodaj cloud TTS (ElevenLabs/OpenAI)
          = Premium jakosc glosu

Opcja C (Custom)
  |
  +---> Podmien TTS na ElevenLabs API
  |       = Najlepsza jakosc polskiego
  |
  +---> Dodaj VAD (Voice Activity Detection)
  |       = Automatyczne wykrywanie mowy
  |
  +---> Integracja z Claude Code hooks
          = Automatyczne czytanie odpowiedzi
```

## Benchmark latencji (szacunkowy, Apple Silicon M1+)

| Operacja | Local | Cloud |
|---|---|---|
| Nagrywanie 5s audio | 5s | 5s |
| STT (mlx-whisper large-v3) | 2-4s | - |
| STT (OpenAI Whisper API) | - | 1-2s |
| STT (Claude /voice) | - | 1-2s |
| Claude Code odpowiedz | 2-10s | 2-10s |
| TTS (Piper local) | 0.5-1s | - |
| TTS (macOS say) | <0.5s | - |
| TTS (OpenAI tts-1) | - | 1-2s |
| TTS (ElevenLabs) | - | 1-3s |
| **Calkowity cykl (local)** | **10-20s** | - |
| **Calkowity cykl (cloud)** | - | **5-15s** |

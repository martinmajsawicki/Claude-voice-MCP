# Przeglad polskich modeli TTS

## Modele lokalne (offline)

### 1. macOS Zosia (wbudowany)

- **Typ:** systemowy syntezator mowy macOS
- **Glos:** zenski, Zosia
- **Jakosc:** niska — robotyczny, ale zrozumialy
- **Latencja:** <0.5s
- **Setup:** System Settings > Accessibility > Spoken Content > Manage Voices > Polish
- **Uzycie:** `say -v Zosia "tekst"`
- **Zalety:** zero setup, zero kosztow, natychmiastowy
- **Wady:** brzmi jak robot z lat 2000

### 2. Piper TTS (VITS/ONNX)

- **Repo:** https://github.com/rhasspy/piper
- **Format:** ONNX (szybki, lekki)
- **Polskie glosy:**

| Model | Plec | Jakosc | Rozmiar | Opis |
|---|---|---|---|---|
| `pl_PL-darkman-medium` | Meski | Srednia | ~60MB | Naturalny, spokojny |
| `pl_PL-gosia-medium` | Zenski | Srednia | ~60MB | Wyrazisty, czysty |
| `pl_PL-mc_speech-medium` | Meski | Srednia | ~60MB | Prezenterski |
| `pl_PL-mls_6892-low` | Meski | Niska | ~20MB | Podstawowy |

- **Instalacja:** `pip install piper-tts`
- **Uzycie:** `echo "tekst" | piper --model pl_PL-gosia-medium.onnx --output_file out.wav`
- **Sample:** https://rhasspy.github.io/piper-samples/
- **HuggingFace:** https://huggingface.co/rhasspy/piper-voices
- **Zalety:** szybki, lekki, offline, wiele glosow
- **Wady:** jakosc srednia (nie dorownuje cloud)

### 3. Kokoro TTS (82M parametrow)

- **Repo:** https://huggingface.co/hexgrad/Kokoro-82M
- **Parametry:** 82M (bardzo lekki)
- **Polski:** ograniczone wsparcie — glownie angielski, ale niektore implementacje dodaja PL
- **Instalacja:** dostepny przez mlx-audio lub dedykowane repo
- **Uzycie z mlx-audio:** `pip install mlx-audio`
- **Zalety:** ultra-lekki, szybki na CPU
- **Wady:** polski nie jest priorytetowym jezykiem

### 4. mlx-audio (Apple Silicon)

- **Repo:** https://github.com/Blaizzy/mlx-audio
- **Framework:** Apple MLX (zoptymalizowany dla M1/M2/M3/M4)
- **Modele:** Kokoro, Parakeet, inne
- **Polski:** wsparcie przez Parakeet v3 (25 jezykow europejskich)
- **Instalacja:** `pip install mlx-audio`
- **Zalety:** natywne przyspieszenie Apple Silicon, do 40% szybciej
- **Wady:** mlody projekt, wsparcie PL zalezy od modelu

### 5. Coqui TTS (XTTS v2)

- **Repo:** https://github.com/coqui-ai/TTS
- **Polski:** wspierany przez XTTS v2 (multilingual)
- **Klonowanie glosu:** tak (z 6s sampla)
- **Instalacja:** `pip install TTS`
- **Zalety:** klonowanie glosu, dobre wsparcie wielojezyczne
- **Wady:** ciezszy, wolniejszy, projekt nie jest aktywnie rozwijany

---

## Modele cloud (API)

### 1. ElevenLabs

- **URL:** https://elevenlabs.io/text-to-speech/polish
- **Jakosc polskiego:** najlepsza na rynku
- **Glosy:** 30+ polskich glosow
- **Klonowanie:** tak (Professional Voice Cloning)
- **Free tier:** 10 minut/miesiac
- **Plany:** od $5/mies (Starter) do $1320/mies (Business)
- **API:** REST, WebSocket streaming
- **Latencja:** 1-3s (Flash/Turbo: <1s)
- **Zalety:** najlepsza jakosc, klonowanie, streaming
- **Wady:** koszt, wymaga internetu

### 2. OpenAI TTS

- **URL:** https://developers.openai.com/api/docs/guides/text-to-speech
- **Model:** `tts-1` (realtime) / `tts-1-hd` (wysoka jakosc)
- **Glosy:** alloy, ash, coral, echo, fable, onyx, nova, sage, shimmer
- **Polski:** wspierany (auto-detekcja jezyka)
- **Jakosc PL:** dobra — poprawne akcenty, lekki zachodni akcent
- **Cena:** $15/1M znakow (tts-1), $30/1M (tts-1-hd)
- **Latencja:** 1-2s
- **Zalety:** prosty API, dobra jakosc, streaming
- **Wady:** nie ma natywnych polskich glosow (uniwersalne)

### 3. Google Cloud TTS

- **URL:** https://cloud.google.com/text-to-speech
- **Polski:** wspierany (WaveNet + Neural2)
- **Glosy:** kilka polskich glosow (meskie + zenskie)
- **Free tier:** 1M znakow/miesiac (standard), 1M (WaveNet)
- **Cena:** od $4/1M znakow
- **Zalety:** hojny free tier, dobra jakosc
- **Wady:** wymaga Google Cloud account

### 4. Microsoft Azure TTS

- **URL:** https://azure.microsoft.com/en-us/products/ai-services/text-to-speech
- **Polski:** wspierany (Neural voices)
- **Glosy:** Agnieszka, Marek, Zofia (Neural)
- **Free tier:** 500K znakow/miesiac
- **Zalety:** dobre polskie glosy, SSML support
- **Wady:** wymaga Azure account

---

## Rekomendacja wg priorytetu

### Priorytet: jakosc glosu
1. ElevenLabs (cloud) — bezkonkurencyjna jakosc PL
2. OpenAI TTS (cloud) — dobra jakosc, prosty setup
3. Piper gosia (local) — najlepsza opcja offline

### Priorytet: prywatnosc / offline
1. Piper TTS — sprawdzony, stabilny
2. mlx-audio — natywne Apple Silicon
3. macOS Zosia — zero setup

### Priorytet: latencja
1. macOS Zosia — natychmiastowy
2. Piper TTS — 0.5-1s local
3. OpenAI tts-1 — 1-2s z streamingiem

### Priorytet: koszt $0
1. macOS Zosia — wbudowany
2. Piper TTS — open source
3. mlx-audio — open source

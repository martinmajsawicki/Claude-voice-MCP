#!/usr/bin/env python3
"""
voice-loop.py — Continuous hands-free voice conversation with Claude Code

Architecture:
  [Mic] → VAD (Silero ONNX) → mlx-whisper → Claude Code CLI → Output Classifier → TTS (Piper/say) → [Speaker]
    ^                                                                                      |
    |                                           barge-in: speech during TTS stops playback <+
    +--- system-driven continuous loop (no buttons) ----------------------------------------+

Usage:
    python voice-loop.py                      # default: Piper TTS
    python voice-loop.py --tts say            # macOS Zosia
    python voice-loop.py --tts openai         # OpenAI TTS API
    python voice-loop.py --silence 2.0        # longer silence threshold
    python voice-loop.py --no-barge-in        # disable barge-in
"""

import argparse
import io
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import wave
from pathlib import Path

import numpy as np
import sounddevice as sd

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

SCRIPT_DIR = Path(__file__).parent.resolve()
MODELS_DIR = SCRIPT_DIR.parent / "models" / "piper"
VAD_MODEL_PATH = SCRIPT_DIR.parent / "models" / "silero_vad.onnx"
VAD_MODEL_URL = "https://github.com/snakers4/silero-vad/raw/master/src/silero_vad/data/silero_vad.onnx"

SAMPLE_RATE = 16000
VAD_CHUNK_SAMPLES = 512  # Silero VAD v5: exactly 512 samples at 16kHz (32ms)
VAD_CONTEXT_SIZE = 64  # Silero prepends 64 samples of context

DEFAULT_SILENCE_DURATION = 1.5  # seconds of silence = end of utterance
DEFAULT_MIN_SPEECH = 0.5  # ignore speech shorter than this
DEFAULT_VAD_THRESHOLD = 0.5
DEFAULT_WHISPER_MODEL = "mlx-community/whisper-small-mlx"
DEFAULT_PIPER_MODEL = "pl_PL-gosia-medium"
DEFAULT_LANGUAGE = "pl"

SAFETY_WORDS = ["gotowe", "koniec", "wyślij"]
KILL_TRIGGERS = ["stop", "anuluj", "przerwij", "cancel"]

# ANSI colors
C_RESET = "\033[0m"
C_DIM = "\033[2m"
C_GREEN = "\033[32m"
C_CYAN = "\033[36m"
C_YELLOW = "\033[33m"
C_RED = "\033[31m"
C_BOLD = "\033[1m"

# ---------------------------------------------------------------------------
# Silero VAD (ONNX)
# ---------------------------------------------------------------------------

class SileroVAD:
    """Silero VAD v5 via ONNX runtime — no torchaudio dependency.

    Matches the official OnnxWrapper API:
    - Input: 512 samples at 16kHz, prepended with 64 samples context
    - State: float32 [2, batch_size, 128]
    - Output: speech probability [0, 1]
    """

    def __init__(self, model_path: str, threshold: float = DEFAULT_VAD_THRESHOLD):
        import onnxruntime
        opts = onnxruntime.SessionOptions()
        opts.inter_op_num_threads = 1
        opts.intra_op_num_threads = 1
        self.session = onnxruntime.InferenceSession(
            str(model_path), providers=["CPUExecutionProvider"], sess_options=opts
        )
        self.threshold = threshold
        self._state = np.zeros((2, 1, 128), dtype=np.float32)
        self._context = np.zeros((1, VAD_CONTEXT_SIZE), dtype=np.float32)
        self._sr = np.array(SAMPLE_RATE, dtype=np.int64)

    def reset(self):
        self._state = np.zeros((2, 1, 128), dtype=np.float32)
        self._context = np.zeros((1, VAD_CONTEXT_SIZE), dtype=np.float32)

    def is_speech(self, audio_chunk: np.ndarray) -> bool:
        """Check if 512-sample audio chunk contains speech. Float32, 16kHz."""
        if len(audio_chunk) != VAD_CHUNK_SAMPLES:
            return False

        chunk = audio_chunk.reshape(1, -1).astype(np.float32)
        # Prepend context (last 64 samples from previous chunk)
        x = np.concatenate([self._context, chunk], axis=1)

        ort_inputs = {
            "input": x,
            "state": self._state,
            "sr": self._sr,
        }
        out, new_state = self.session.run(None, ort_inputs)
        self._state = new_state
        # Update context with last 64 samples
        self._context = chunk[:, -VAD_CONTEXT_SIZE:]

        prob = float(out[0][0])
        return prob > self.threshold


def ensure_vad_model() -> Path:
    """Download Silero VAD ONNX model if not present."""
    VAD_MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not VAD_MODEL_PATH.exists():
        print(f"{C_DIM}  Pobieram model Silero VAD...{C_RESET}")
        urllib.request.urlretrieve(VAD_MODEL_URL, str(VAD_MODEL_PATH))
    return VAD_MODEL_PATH


# ---------------------------------------------------------------------------
# TTS backends
# ---------------------------------------------------------------------------

class TTSPlayer:
    """Manages TTS playback with barge-in support."""

    def __init__(self, backend: str, piper_model: str = DEFAULT_PIPER_MODEL):
        self.backend = backend
        self.piper_model = piper_model
        self._process: subprocess.Popen | None = None
        self._interrupted = False

    @property
    def is_playing(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def interrupt(self):
        """Stop current TTS playback (barge-in)."""
        if self.is_playing:
            self._interrupted = True
            self._process.terminate()
            try:
                self._process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self._process.kill()
            self._process = None

    def speak(self, text: str) -> bool:
        """Speak text. Returns True if completed, False if interrupted."""
        if not text.strip():
            return True

        self._interrupted = False

        if self.backend == "say":
            return self._speak_say(text)
        elif self.backend == "piper":
            return self._speak_piper(text)
        elif self.backend == "openai":
            return self._speak_openai(text)
        return True

    def _speak_say(self, text: str) -> bool:
        self._process = subprocess.Popen(
            ["say", "-v", "Zosia", text],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        self._process.wait()
        result = not self._interrupted
        self._process = None
        return result

    def _speak_piper(self, text: str) -> bool:
        model_path = MODELS_DIR / f"{self.piper_model}.onnx"
        if not model_path.exists():
            print(f"{C_RED}  Model {model_path} nie istnieje. Uruchom setup-option-c.sh{C_RESET}")
            return True

        tmp = tempfile.mktemp(suffix=".wav")
        try:
            proc = subprocess.run(
                ["piper", "--model", str(model_path), "--output_file", tmp],
                input=text, capture_output=True, text=True, timeout=30
            )
            if proc.returncode != 0:
                return True

            self._process = subprocess.Popen(
                ["afplay", tmp],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
            self._process.wait()
            result = not self._interrupted
            self._process = None
            return result
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

    def _speak_openai(self, text: str) -> bool:
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            print(f"{C_RED}  OPENAI_API_KEY nie ustawiony{C_RESET}")
            return True

        tmp = tempfile.mktemp(suffix=".mp3")
        try:
            subprocess.run([
                "curl", "-s", "https://api.openai.com/v1/audio/speech",
                "-H", f"Authorization: Bearer {api_key}",
                "-H", "Content-Type: application/json",
                "-d", json.dumps({"model": "tts-1", "input": text, "voice": "nova"}),
                "-o", tmp
            ], capture_output=True, timeout=30)

            self._process = subprocess.Popen(
                ["afplay", tmp],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
            self._process.wait()
            result = not self._interrupted
            self._process = None
            return result
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)


# ---------------------------------------------------------------------------
# Output classifier (3 vocalization layers)
# ---------------------------------------------------------------------------

# Patterns matching Claude Code tool-use output markers
TOOL_CALL_PATTERNS = [
    r"^Reading file",
    r"^Editing file",
    r"^Writing file",
    r"^Running:",
    r"^Searching",
    r"^Created file",
    r"^Modified file",
    r"^\s*\d+\s*│",       # line-number prefixed code output
    r"^[─━┌┐└┘├┤┬┴┼╭╮╰╯]",  # box-drawing chars (tool output borders)
    r"^```",               # code blocks
    r"^\s*\+\s",           # diff additions
    r"^\s*-\s",            # diff removals
    r"^> ",                # quoted tool output
]

TOOL_STATUS_PATTERNS = [
    r"^(Reading|Editing|Writing|Creating|Running|Searching|Installing|Building)",
    r"^(Checking|Analyzing|Compiling|Testing|Deploying)",
    r"^\s*(\.\.\.)",
]

_tool_call_re = [re.compile(p) for p in TOOL_CALL_PATTERNS]
_tool_status_re = [re.compile(p) for p in TOOL_STATUS_PATTERNS]


def classify_line(line: str) -> int:
    """Classify a line of Claude output into vocalization layer.
    1 = speak verbatim, 2 = summarize, 3 = silence."""
    stripped = line.strip()
    if not stripped:
        return 3

    # Layer 3: tool outputs (code, diffs, file contents)
    for pat in _tool_call_re:
        if pat.search(stripped):
            return 3

    # Layer 2: tool status announcements
    for pat in _tool_status_re:
        if pat.search(stripped):
            return 2

    # Layer 1: everything else (Claude's actual response text)
    return 1


def classify_output(text: str) -> list[tuple[int, str]]:
    """Classify full Claude output into segments with layers."""
    segments: list[tuple[int, str]] = []
    current_layer = 0
    current_lines: list[str] = []

    for line in text.split("\n"):
        layer = classify_line(line)
        if layer != current_layer:
            if current_lines and current_layer > 0:
                segments.append((current_layer, "\n".join(current_lines)))
            current_layer = layer
            current_lines = [line]
        else:
            current_lines.append(line)

    if current_lines and current_layer > 0:
        segments.append((current_layer, "\n".join(current_lines)))

    return segments


def summarize_status(text: str) -> str:
    """Generate short audio summary for layer-2 status lines."""
    lines = [l.strip() for l in text.strip().split("\n") if l.strip()]
    if not lines:
        return ""
    # Just take the first status line, truncate
    first = lines[0]
    if len(first) > 80:
        first = first[:77] + "..."
    return first


# ---------------------------------------------------------------------------
# STT (mlx-whisper)
# ---------------------------------------------------------------------------

def transcribe(audio_data: np.ndarray, model: str, language: str) -> str:
    """Transcribe audio numpy array using mlx-whisper."""
    import mlx_whisper

    # Save to temp WAV for mlx-whisper
    tmp = tempfile.mktemp(suffix=".wav")
    try:
        with wave.open(tmp, "w") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(SAMPLE_RATE)
            int16_data = (audio_data * 32767).astype(np.int16)
            wf.writeframes(int16_data.tobytes())

        result = mlx_whisper.transcribe(
            tmp, path_or_hf_repo=model, language=language
        )
        return result["text"].strip()
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


# ---------------------------------------------------------------------------
# Claude Code integration
# ---------------------------------------------------------------------------

def send_to_claude(prompt: str, interjections: list[str] | None = None,
                   allowed_tools: list[str] | None = None,
                   disallowed_tools: list[str] | None = None,
                   system_prompt: str | None = None) -> str:
    """Send prompt to Claude Code CLI."""
    if interjections:
        context = " ".join(interjections)
        prompt = f"{prompt}\n\n[Uwaga: w trakcie poprzedniej operacji user powiedzial: \"{context}\"]"

    cmd = ["claude", "-p", prompt]
    if allowed_tools:
        cmd.extend(["--allowedTools", ",".join(allowed_tools)])
    if disallowed_tools:
        cmd.extend(["--disallowedTools", ",".join(disallowed_tools)])
    if system_prompt:
        cmd.extend(["--append-system-prompt", system_prompt])

    result = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    return result.stdout.strip()


# ---------------------------------------------------------------------------
# Continuous recording with VAD
# ---------------------------------------------------------------------------

class ContinuousRecorder:
    """Records audio continuously, using VAD to detect speech boundaries."""

    def __init__(self, vad: SileroVAD, silence_duration: float, min_speech: float):
        self.vad = vad
        self.silence_duration = silence_duration
        self.min_speech = min_speech
        self._buffer: list[np.ndarray] = []
        self._is_speaking = False
        self._silence_start: float = 0
        self._speech_start: float = 0
        self._result: np.ndarray | None = None
        self._done = threading.Event()
        self._abort = threading.Event()

    def _audio_callback(self, indata: np.ndarray, frames: int, time_info, status):
        """Called by sounddevice for each audio chunk."""
        if self._abort.is_set():
            raise sd.CallbackAbort()

        audio = indata[:, 0].copy()  # mono
        is_speech = self.vad.is_speech(audio)
        now = time.monotonic()

        if is_speech:
            if not self._is_speaking:
                self._is_speaking = True
                self._speech_start = now
                self._buffer.clear()
            self._silence_start = 0
            self._buffer.append(audio)

        elif self._is_speaking:
            self._buffer.append(audio)  # keep recording during short pauses
            if self._silence_start == 0:
                self._silence_start = now
            elif now - self._silence_start >= self.silence_duration:
                # Silence threshold reached — utterance complete
                speech_duration = now - self._speech_start
                if speech_duration >= self.min_speech:
                    self._result = np.concatenate(self._buffer)
                self._done.set()
                raise sd.CallbackAbort()

    def record_utterance(self, timeout: float = 60.0) -> np.ndarray | None:
        """Block until a complete utterance is recorded. Returns float32 audio or None."""
        self.vad.reset()
        self._buffer.clear()
        self._is_speaking = False
        self._silence_start = 0
        self._result = None
        self._done.clear()
        self._abort.clear()

        stream = sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="float32",
            blocksize=VAD_CHUNK_SAMPLES,
            callback=self._audio_callback,
        )

        with stream:
            self._done.wait(timeout=timeout)

        # If the timeout is reached mid-utterance, return the captured audio
        # so the user does not lose a long response entirely.
        if self._result is None and self._is_speaking and self._buffer:
            speech_duration = time.monotonic() - self._speech_start
            if speech_duration >= self.min_speech:
                self._result = np.concatenate(self._buffer)

        return self._result

    def abort(self):
        """Abort current recording."""
        self._abort.set()
        self._done.set()


# ---------------------------------------------------------------------------
# Barge-in monitor
# ---------------------------------------------------------------------------

class BargeInMonitor:
    """Monitors mic during TTS playback for barge-in."""

    def __init__(self, vad: SileroVAD, tts: TTSPlayer):
        self.vad = vad
        self.tts = tts
        self._speech_detected = False
        self._monitoring = False

    def _monitor_callback(self, indata: np.ndarray, frames: int, time_info, status):
        if not self._monitoring:
            raise sd.CallbackAbort()

        audio = indata[:, 0].copy()
        if self.vad.is_speech(audio):
            self._speech_detected = True
            self.tts.interrupt()
            self._monitoring = False
            raise sd.CallbackAbort()

    def monitor_during_playback(self) -> bool:
        """Monitor mic while TTS plays. Returns True if speech was detected (barge-in)."""
        self.vad.reset()
        self._speech_detected = False
        self._monitoring = True

        stream = sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="float32",
            blocksize=VAD_CHUNK_SAMPLES,
            callback=self._monitor_callback,
        )

        with stream:
            # Wait until TTS finishes or barge-in
            while self.tts.is_playing and self._monitoring:
                time.sleep(0.05)

        self._monitoring = False
        return self._speech_detected


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Continuous hands-free voice conversation with Claude Code"
    )
    parser.add_argument("--tts", choices=["piper", "say", "openai"],
                       default="say", help="TTS backend (default: say)")
    parser.add_argument("--piper-model", default=DEFAULT_PIPER_MODEL,
                       help="Piper voice model")
    parser.add_argument("--whisper-model", default=DEFAULT_WHISPER_MODEL,
                       help="Whisper model for STT")
    parser.add_argument("--language", default=DEFAULT_LANGUAGE,
                       help="Transcription language")
    parser.add_argument("--silence", type=float, default=DEFAULT_SILENCE_DURATION,
                       help="Silence threshold in seconds (default: 1.5)")
    parser.add_argument("--vad-threshold", type=float, default=DEFAULT_VAD_THRESHOLD,
                       help="VAD sensitivity 0.0-1.0 (default: 0.5)")
    parser.add_argument("--barge-in", action="store_true",
                       help="Enable barge-in (off by default — causes issues without headphones)")
    parser.add_argument("--no-barge-in", action="store_true",
                       help="(deprecated, barge-in is off by default)")
    parser.add_argument("--allow-tools", nargs="+", default=None,
                       help="Tools to allow in Claude CLI (e.g. WebSearch WebFetch)")
    parser.add_argument("--disallow-tools", nargs="+", default=None,
                       help="Tools to block in Claude CLI (e.g. Edit Write Bash)")
    parser.add_argument("--system-prompt", default=None,
                       help="Path to system prompt file for Claude CLI")
    args = parser.parse_args()

    # --- Initialize ---
    print(f"\n{C_BOLD}{'=' * 55}")
    print(f"  Voice Loop — Claude Code po polsku (continuous mode)")
    print(f"{'=' * 55}{C_RESET}")

    print(f"{C_DIM}  Inicjalizacja...{C_RESET}")

    # VAD
    vad_path = ensure_vad_model()
    vad = SileroVAD(str(vad_path), threshold=args.vad_threshold)
    print(f"{C_DIM}  VAD: Silero ONNX (prog ciszy: {args.silence}s){C_RESET}")

    # TTS
    tts = TTSPlayer(backend=args.tts, piper_model=args.piper_model)
    print(f"{C_DIM}  TTS: {args.tts}{C_RESET}")

    # STT
    print(f"{C_DIM}  STT: mlx-whisper ({args.whisper_model.split('/')[-1]}){C_RESET}")

    # Barge-in
    barge_in = BargeInMonitor(SileroVAD(str(vad_path)), tts) if args.barge_in else None
    print(f"{C_DIM}  Barge-in: {'ON' if barge_in else 'OFF'}{C_RESET}")

    # System prompt
    system_prompt_text = None
    if args.system_prompt:
        sp_path = Path(args.system_prompt)
        if sp_path.exists():
            system_prompt_text = sp_path.read_text().strip()
            print(f"{C_DIM}  System prompt: {sp_path.name}{C_RESET}")
        else:
            print(f"{C_RED}  System prompt nie znaleziony: {sp_path}{C_RESET}")

    # Recorder
    recorder = ContinuousRecorder(vad, args.silence, DEFAULT_MIN_SPEECH)

    print(f"\n{C_GREEN}{C_BOLD}  Gotowe! Mow kiedy chcesz. Ctrl+C aby zakonczyc.{C_RESET}")
    print(f"{C_DIM}  Nasluchuje...{C_RESET}\n")

    interjection_queue: list[str] = []

    while True:
        try:
            # --- 1. Listen (VAD-based, no button) ---
            audio = recorder.record_utterance(timeout=120)

            if audio is None:
                continue

            duration = len(audio) / SAMPLE_RATE
            print(f"\n{C_CYAN}  Nagrano {duration:.1f}s audio{C_RESET}")

            # --- 2. Transcribe ---
            print(f"{C_DIM}  Transkrybuje...{C_RESET}", end="", flush=True)
            user_text = transcribe(audio, args.whisper_model, args.language)
            print(f"\r{' ' * 40}\r", end="")  # clear status line

            if not user_text or len(user_text) < 2:
                print(f"{C_DIM}  (cisza){C_RESET}")
                continue

            # Check for safety words
            lower = user_text.lower().strip()
            for sw in SAFETY_WORDS:
                lower = lower.replace(sw, "").strip()

            print(f"{C_GREEN}{C_BOLD}  Ty:{C_RESET} {user_text}")

            # Check kill triggers (skip sending to Claude)
            if any(kt in user_text.lower() for kt in KILL_TRIGGERS):
                print(f"{C_YELLOW}  [przerwanie]{C_RESET}")
                tts.speak("Przerwano.")
                continue

            # --- 3. Send to Claude ---
            print(f"{C_DIM}  Claude mysli...{C_RESET}", end="", flush=True)
            response = send_to_claude(user_text, interjection_queue or None,
                                     allowed_tools=args.allow_tools,
                                     disallowed_tools=args.disallow_tools,
                                     system_prompt=system_prompt_text)
            interjection_queue.clear()
            print(f"\r{' ' * 40}\r", end="")

            if not response:
                print(f"{C_DIM}  (brak odpowiedzi){C_RESET}")
                continue

            # --- 4. Classify & vocalize ---
            segments = classify_output(response)

            for layer, text in segments:
                if layer == 1:
                    # Speak verbatim
                    print(f"{C_CYAN}{C_BOLD}  Claude:{C_RESET} {text}")

                    if barge_in:
                        # Start TTS in background, monitor for barge-in
                        # Wait briefly for TTS to start producing audio
                        # before monitoring — avoids false barge-in from
                        # speaker output leaking into microphone
                        tts_thread = threading.Thread(
                            target=tts.speak, args=(text,), daemon=True
                        )
                        tts_thread.start()

                        # Give TTS a moment to start, then begin monitoring
                        # with a grace period where VAD is suppressed
                        time.sleep(0.5)

                        # Only monitor if TTS is still playing
                        if tts.is_playing:
                            interrupted = barge_in.monitor_during_playback()
                        else:
                            interrupted = False

                        tts_thread.join(timeout=30)

                        if interrupted:
                            print(f"{C_YELLOW}  [barge-in — przerwano TTS]{C_RESET}")
                            break
                    else:
                        tts.speak(text)

                elif layer == 2:
                    # Short status summary
                    summary = summarize_status(text)
                    if summary:
                        print(f"{C_DIM}  [{summary}]{C_RESET}")
                        tts.speak(summary)

                else:
                    # Layer 3: silence — just print dimmed
                    for line in text.split("\n")[:3]:  # max 3 lines preview
                        print(f"{C_DIM}  | {line[:80]}{C_RESET}")
                    if text.count("\n") > 3:
                        print(f"{C_DIM}  | ...({text.count(chr(10))} linii){C_RESET}")

            print(f"\n{C_DIM}  Nasluchuje...{C_RESET}")

        except KeyboardInterrupt:
            print(f"\n\n{C_BOLD}  Do zobaczenia!{C_RESET}\n")
            tts.interrupt()
            break
        except subprocess.TimeoutExpired:
            print(f"\n{C_RED}  Timeout — Claude nie odpowiedzial{C_RESET}")
        except Exception as e:
            print(f"\n{C_RED}  Blad: {e}{C_RESET}")
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    main()

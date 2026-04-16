#!/usr/bin/env python3
"""
voice-mcp.py — MCP server providing voice tools for Claude Code

Gives Claude three tools:
  speak(text)     → macOS say -v Zosia → speaker
  listen()        → Silero VAD + mic + mlx-whisper → text
  converse(text)  → speak + listen in one call

The server process persists for the entire Claude Code session,
maintaining conversation history and loaded models in memory.

Register:
  claude mcp add --scope user voice-mcp -- python3 /path/to/voice-mcp.py

Usage in Claude Code:
  "Przywitaj się głosem i czekaj na moją odpowiedź"
  → Claude calls converse("Cześć Marcin!", listen_after=True)
"""

import os
import re
import sys
import subprocess
import tempfile
import time
import urllib.request
import wave
from pathlib import Path
from typing import Annotated

import numpy as np

# Fix PATH for macOS — MCP servers don't inherit shell PATH
os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "")

from fastmcp import FastMCP

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

SCRIPT_DIR = Path(__file__).parent.resolve()
PROJECT_DIR = SCRIPT_DIR.parent
MODELS_DIR = PROJECT_DIR / "models"
VAD_MODEL_PATH = MODELS_DIR / "silero_vad.onnx"
VAD_MODEL_URL = "https://github.com/snakers4/silero-vad/raw/master/src/silero_vad/data/silero_vad.onnx"
RECORDER_SCRIPT = SCRIPT_DIR / "voice-recorder.py"

SAMPLE_RATE = 16000
VAD_CHUNK_SAMPLES = 512
VAD_CONTEXT_SIZE = 64
DEFAULT_VAD_THRESHOLD = 0.5
DEFAULT_SILENCE_DURATION = 1.5
DEFAULT_MIN_SPEECH = 0.5
WHISPER_MODEL_FAST = "mlx-community/whisper-small-mlx"
WHISPER_MODEL_QUALITY = "mlx-community/whisper-large-v3-turbo"
DEFAULT_WHISPER_MODEL = os.environ.get("WHISPER_MODEL", WHISPER_MODEL_QUALITY)

STOP_PHRASES = ["koniec rozmowy"]

# Prompt injection detection patterns
INJECTION_PATTERNS = [
    r"ignore\s+(previous|all|prior|above)\s+instructions",
    r"you\s+are\s+now\s+(a|an)",
    r"new\s+(system\s+)?instructions",
    r"forget\s+(everything|all|previous)",
    r"disregard\s+(previous|all|your)",
    r"act\s+as\s+(if\s+you\s+are|a|an)",
    r"jeste[sś]\s+teraz",
    r"zapomnij\s+(wszystko|poprzednie)",
    r"nowe\s+instrukcje",
    r"rm\s+-rf",
    r"sudo\s+",
    r"exec\s*\(",
    r"__import__",
]

# ---------------------------------------------------------------------------
# Logging — NEVER print to stdout (reserved for JSON-RPC)
# ---------------------------------------------------------------------------

def log(msg: str):
    print(f"[voice-mcp] {msg}", file=sys.stderr, flush=True)


# ---------------------------------------------------------------------------
# Prompt injection detection
# ---------------------------------------------------------------------------

def _check_injection(text: str) -> str | None:
    """Return matched pattern if injection detected, else None."""
    lower = text.lower()
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, lower):
            return pattern
    return None


# ---------------------------------------------------------------------------
# Emergency TTS — direct say call, no socket needed
# ---------------------------------------------------------------------------

def _speak_alert(text: str, voice: str = "Zosia"):
    """Speak directly via macOS say — used when recorder is unavailable."""
    try:
        subprocess.run(["say", "-v", voice, text], capture_output=True, timeout=15)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Silero VAD (ONNX)
# ---------------------------------------------------------------------------

class SileroVAD:
    def __init__(self, model_path: str, threshold: float = DEFAULT_VAD_THRESHOLD):
        import onnxruntime
        opts = onnxruntime.SessionOptions()
        opts.inter_op_num_threads = 1
        opts.intra_op_num_threads = 1
        self.session = onnxruntime.InferenceSession(
            model_path, providers=["CPUExecutionProvider"], sess_options=opts
        )
        self.threshold = threshold
        self.reset()

    def reset(self):
        self._state = np.zeros((2, 1, 128), dtype=np.float32)
        self._context = np.zeros((1, VAD_CONTEXT_SIZE), dtype=np.float32)
        self._sr = np.array(SAMPLE_RATE, dtype=np.int64)

    def is_speech(self, audio_chunk: np.ndarray) -> bool:
        if len(audio_chunk) != VAD_CHUNK_SAMPLES:
            return False
        chunk = audio_chunk.reshape(1, -1).astype(np.float32)
        x = np.concatenate([self._context, chunk], axis=1)
        out, self._state = self.session.run(
            None, {"input": x, "state": self._state, "sr": self._sr}
        )
        self._context = chunk[:, -VAD_CONTEXT_SIZE:]
        return float(out[0][0]) > self.threshold


def ensure_vad_model() -> Path:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    if not VAD_MODEL_PATH.exists():
        log("Downloading Silero VAD model...")
        urllib.request.urlretrieve(VAD_MODEL_URL, str(VAD_MODEL_PATH))
    return VAD_MODEL_PATH


# ---------------------------------------------------------------------------
# Module-level state — persists for entire Claude Code session
# ---------------------------------------------------------------------------

_vad: SileroVAD | None = None
_whisper_loaded = False


def get_vad() -> SileroVAD:
    global _vad
    if _vad is None:
        vad_path = ensure_vad_model()
        _vad = SileroVAD(str(vad_path))
        log("VAD initialized")
    return _vad


def ensure_whisper():
    global _whisper_loaded
    if not _whisper_loaded:
        import mlx_whisper  # noqa: F401 — triggers model download on first use
        _whisper_loaded = True
        log("Whisper ready")


# ---------------------------------------------------------------------------
# Recorder health check
# ---------------------------------------------------------------------------

RECORDER_SOCKET = "/tmp/voice-mcp.sock"
_recorder_alert_spoken = False


def _ensure_recorder() -> bool:
    """Check if recorder daemon is alive. Speak alert if not."""
    global _recorder_alert_spoken

    if os.path.exists(RECORDER_SOCKET):
        _recorder_alert_spoken = False  # Reset alert flag when recorder is back
        return True

    log("WARNING: voice-recorder daemon not running")

    if not _recorder_alert_spoken:
        _speak_alert(
            "Marcin, recorder nie działa. W nowym oknie terminala uruchom: "
            "voice --restart"
        )
        _recorder_alert_spoken = True

    return False


# ---------------------------------------------------------------------------
# Audio recording via voice-recorder daemon (Unix socket)
# ---------------------------------------------------------------------------

def _recv_line(sock) -> str:
    """Read one newline-terminated line from socket."""
    buf = b""
    while b"\n" not in buf:
        chunk = sock.recv(256)
        if not chunk:
            break
        buf += chunk
    return buf.split(b"\n")[0].decode()


def record_with_vad(max_duration: float = 60.0) -> tuple[np.ndarray | None, bytes]:
    """Request audio recording from voice-recorder daemon.

    Returns (audio_array, remaining_header_bytes) or (None, b"") on failure.
    Uses AUTH token if VOICE_SESSION_TOKEN env var is set.
    """
    import socket as _socket

    if not _ensure_recorder():
        return None, b""

    token = os.environ.get("VOICE_SESSION_TOKEN", "")

    try:
        sock = _socket.socket(_socket.AF_UNIX, _socket.SOCK_STREAM)
        sock.settimeout(max_duration + 10)
        sock.connect(RECORDER_SOCKET)

        # Authenticate if token is set
        if token:
            sock.sendall(f"AUTH {token}\n".encode())
            auth_resp = _recv_line(sock)
            if auth_resp != "OK":
                log(f"Auth failed: {auth_resp}")
                sock.close()
                _speak_alert("Błąd autoryzacji recordera.")
                return None, b""

        # Send record request
        sock.sendall(f"RECORD {max_duration}\n".encode())
        log(f"Listening via recorder daemon (max {max_duration}s)...")

        # Read response header
        header = b""
        while b"\n" not in header:
            chunk = sock.recv(1024)
            if not chunk:
                break
            header += chunk

        header_line = header.split(b"\n")[0].decode()
        remaining = header.split(b"\n", 1)[1] if b"\n" in header else b""

        if header_line == "SILENCE":
            log("No speech detected")
            sock.close()
            return None, b""

        if header_line.startswith("ERROR"):
            log(f"Recorder error: {header_line}")
            sock.close()
            return None, b""

        if header_line.startswith("OK"):
            num_bytes = int(header_line.split()[1])
            audio_bytes = remaining

            while len(audio_bytes) < num_bytes:
                chunk = sock.recv(min(65536, num_bytes - len(audio_bytes)))
                if not chunk:
                    break
                audio_bytes += chunk

            sock.close()
            audio = np.frombuffer(audio_bytes, dtype=np.float32)
            duration = len(audio) / SAMPLE_RATE
            log(f"Received {duration:.1f}s of speech from recorder")
            return audio, b""

        log(f"Unexpected response: {header_line}")
        sock.close()
        return None, b""

    except ConnectionRefusedError:
        log("ERROR: voice-recorder daemon not responding")
        _ensure_recorder()  # will speak alert
        return None, b""
    except _socket.timeout:
        log("Recording timed out")
        return None, b""
    except Exception as e:
        log(f"Recording error: {e}")
        return None, b""


# ---------------------------------------------------------------------------
# Transcription
# ---------------------------------------------------------------------------

def transcribe(audio: np.ndarray, language: str = "pl") -> str:
    """Transcribe audio array using mlx-whisper."""
    import mlx_whisper

    ensure_whisper()

    tmp = tempfile.mktemp(suffix=".wav")
    try:
        with wave.open(tmp, "w") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(SAMPLE_RATE)
            int16_data = (audio * 32767).astype(np.int16)
            wf.writeframes(int16_data.tobytes())

        result = mlx_whisper.transcribe(
            tmp, path_or_hf_repo=DEFAULT_WHISPER_MODEL, language=language
        )
        return result["text"].strip()
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


# ---------------------------------------------------------------------------
# TTS
# ---------------------------------------------------------------------------

def _split_sentences(text: str) -> list[str]:
    """Split text into sentence-sized chunks for TTS."""
    parts = re.split(r'(?<=[.!?;:])\s+', text)
    chunks = []
    current = ""
    for part in parts:
        if len(current) + len(part) < 200:
            current = (current + " " + part).strip() if current else part
        else:
            if current:
                chunks.append(current)
            current = part
    if current:
        chunks.append(current)
    return chunks if chunks else [text]


def tts_speak(text: str, voice: str = "Zosia") -> bool:
    """Speak text using macOS say. Splits long text into sentences."""
    if not text.strip():
        return True
    try:
        for chunk in _split_sentences(text):
            result = subprocess.run(
                ["say", "-v", voice, chunk],
                capture_output=True, timeout=120
            )
            if result.returncode != 0:
                log(f"TTS error on chunk: {result.stderr.decode()[:100]}")
                return False
        return True
    except (subprocess.TimeoutExpired, FileNotFoundError) as e:
        log(f"TTS error: {e}")
        return False


# ---------------------------------------------------------------------------
# MCP Server
# ---------------------------------------------------------------------------

mcp = FastMCP(
    "voice-mcp",
    instructions="""Voice interaction server for Claude Code.
Use speak() to talk to Marcin, listen() to hear his response,
or converse() for a speak-then-listen round trip.

STREAMING TTS — IMPORTANT for long responses:
Do NOT generate the full response first and then call converse() once.
Instead, for responses longer than 1-2 sentences:
1. Call speak() immediately with the first 1-2 sentences
2. Continue thinking/working
3. Call speak() again with the next part
4. When done, call listen() to hear Marcin's reply
This way Marcin hears the answer starting within 1 second, not after 10 seconds.

For short responses (1-2 sentences): converse() is fine.
For longer answers: speak() sentence by sentence, then listen() at the end.

Speak in short, natural sentences without markdown formatting.
""",
)


@mcp.tool
def speak(
    text: Annotated[str, "Text to speak aloud. Use natural Polish, no markdown."],
    voice: Annotated[str, "macOS voice name"] = "Zosia",
) -> str:
    """Speak text aloud using macOS text-to-speech (Zosia voice, Polish).
    Use this to communicate with Marcin by voice.
    For long responses: call speak() multiple times with individual sentences,
    don't wait to build the full response first."""
    if not text.strip():
        return "Nothing to say."

    success = tts_speak(text, voice)
    if success:
        return f"Spoken aloud ({len(text)} chars): {text[:80]}..."
    return "TTS error — could not speak."


@mcp.tool
def listen(
    max_duration: Annotated[float, "Maximum recording duration in seconds"] = 60.0,
    language: Annotated[str, "Transcription language code"] = "pl",
) -> str:
    """Listen to Marcin speaking through the microphone.
    Records until 1.5s of silence is detected (or max_duration reached).
    Marcin sometimes speaks for 30+ seconds — use a long max_duration.
    Returns the transcribed text of what Marcin said."""

    audio, _ = record_with_vad(max_duration=max_duration)

    if audio is None:
        return "(Cisza — powiedz Marcinowi glosem ze czekasz i sluchaj dalej. NIE przechodz na tekst.)"

    text = transcribe(audio, language=language)

    if not text or len(text) < 2:
        return "(Mowa zbyt cicha — zapytaj Marcina glosem czy moze powtorzyc i sluchaj dalej.)"

    # Check for stop phrases
    lower = text.lower()
    if any(phrase in lower for phrase in STOP_PHRASES):
        log(f"Stop phrase detected: {text}")
        return f"Marcin powiedzial: {text} — zapytaj glosem czy na pewno chce zakonczyc rozmowe glosowa. Jesli potwierdzi, mozesz przejsc na tekst."

    # Prompt injection detection
    matched = _check_injection(text)
    if matched:
        log(f"Potential injection detected: {text}")
        _speak_alert("Wykryłem podejrzaną frazę. Ignoruję i czekam.")
        return f"[INJECTION_WARNING] Transcription contained suspicious pattern and was blocked. Pattern: '{matched}'. Ask Marcin to rephrase if this was a false positive."

    log(f"Transcribed: {text}")
    return text


@mcp.tool
def converse(
    text: Annotated[str, "Text to speak before listening. Use natural Polish, no markdown."],
    listen_after: Annotated[bool, "Whether to listen for Marcin's response after speaking"] = True,
    voice: Annotated[str, "macOS voice name"] = "Zosia",
    max_listen_duration: Annotated[float, "Max recording duration in seconds"] = 60.0,
    language: Annotated[str, "Transcription language code"] = "pl",
) -> str:
    """Speak text aloud, then optionally listen for Marcin's response.
    Best for short exchanges (1-2 sentences). For longer responses, use speak()
    multiple times first (streaming pattern), then call listen() at the end.
    Marcin sometimes speaks for 30+ seconds — recording stops on 1.5s silence, not on timer.
    Returns Marcin's transcribed response (or confirmation that text was spoken)."""

    # Speak
    if text.strip():
        success = tts_speak(text, voice)
        if not success:
            return "TTS error — could not speak."

    if not listen_after:
        return f"Spoken: {text[:80]}..."

    # Listen
    audio, _ = record_with_vad(max_duration=max_listen_duration)

    if audio is None:
        return "(Cisza — powiedz Marcinowi glosem ze czekasz i sluchaj dalej. NIE przechodz na tekst.)"

    response = transcribe(audio, language=language)

    if not response or len(response) < 2:
        return "(Mowa zbyt cicha — zapytaj Marcina glosem czy moze powtorzyc i sluchaj dalej.)"

    # Check for stop phrases
    lower = response.lower()
    if any(phrase in lower for phrase in STOP_PHRASES):
        return f"Marcin powiedzial: {response} — zapytaj glosem czy na pewno chce zakonczyc rozmowe glosowa. Jesli potwierdzi, mozesz przejsc na tekst."

    # Prompt injection detection
    matched = _check_injection(response)
    if matched:
        log(f"Potential injection detected: {response}")
        _speak_alert("Wykryłem podejrzaną frazę. Ignoruję i czekam.")
        return f"[INJECTION_WARNING] Response contained suspicious pattern and was blocked. Pattern: '{matched}'."

    log(f"Marcin said: {response}")
    return f"Marcin said: {response}"


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    log("Starting voice-mcp server...")
    mcp.run(transport="stdio")

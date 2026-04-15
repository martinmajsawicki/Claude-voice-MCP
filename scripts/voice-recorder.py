#!/usr/bin/env python3
"""
voice-recorder.py — Audio recording daemon with microphone access

Runs as a foreground process in Terminal.app (which has mic permissions).
Listens on a Unix socket for recording requests from voice-mcp.py.

Protocol (over Unix socket):
  If VOICE_SESSION_TOKEN is set:
    Client sends: "AUTH <token>\n"
    Server sends: "OK\n"  (or "ERROR unauthorized\n")
  Client sends: "RECORD <max_duration_seconds>\n"
  Server sends: "OK <num_bytes>\n" + raw float32 audio bytes
            or: "SILENCE\n" (no speech detected)
            or: "ERROR <message>\n"

Usage:
  python3 voice-recorder.py              # start daemon
  python3 voice-recorder.py --test       # record 5s and print result

The daemon MUST run in a terminal that has microphone permissions.
"""

import os
import sys
import socket
import time
import urllib.request
from pathlib import Path

import numpy as np
import sounddevice as sd

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

SOCKET_PATH = "/tmp/voice-mcp.sock"
SAMPLE_RATE = 16000
VAD_CHUNK_SAMPLES = 512
VAD_CONTEXT_SIZE = 64
DEFAULT_VAD_THRESHOLD = 0.5
DEFAULT_SILENCE_DURATION = 1.5
DEFAULT_MIN_SPEECH = 0.5

SCRIPT_DIR = Path(__file__).parent.resolve()
MODELS_DIR = SCRIPT_DIR.parent / "models"
VAD_MODEL_PATH = MODELS_DIR / "silero_vad.onnx"
VAD_MODEL_URL = "https://github.com/snakers4/silero-vad/raw/master/src/silero_vad/data/silero_vad.onnx"

# ANSI colors
C_RESET = "\033[0m"
C_DIM = "\033[2m"
C_GREEN = "\033[32m"
C_CYAN = "\033[36m"
C_YELLOW = "\033[33m"
C_BOLD = "\033[1m"

# ---------------------------------------------------------------------------
# Silero VAD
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
        print(f"{C_DIM}  Downloading Silero VAD...{C_RESET}")
        urllib.request.urlretrieve(VAD_MODEL_URL, str(VAD_MODEL_PATH))
    return VAD_MODEL_PATH


# ---------------------------------------------------------------------------
# Recording with VAD
# ---------------------------------------------------------------------------

def record_with_vad(
    vad: SileroVAD,
    max_duration: float = 60.0,
    silence_duration: float = DEFAULT_SILENCE_DURATION,
    min_speech: float = DEFAULT_MIN_SPEECH,
) -> np.ndarray | None:
    vad.reset()
    buffer: list[np.ndarray] = []
    is_speaking = False
    silence_start = 0.0
    speech_start = 0.0
    recording = True
    result_audio: np.ndarray | None = None

    def callback(indata: np.ndarray, frames: int, time_info, status):
        nonlocal is_speaking, silence_start, speech_start, recording, result_audio
        audio = indata[:, 0].copy()
        is_speech = vad.is_speech(audio)
        now = time.monotonic()

        if is_speech:
            if not is_speaking:
                is_speaking = True
                speech_start = now
                buffer.clear()
            silence_start = 0
            buffer.append(audio)
        elif is_speaking:
            buffer.append(audio)
            if silence_start == 0:
                silence_start = now
            elif now - silence_start >= silence_duration:
                if now - speech_start >= min_speech:
                    result_audio = np.concatenate(buffer)
                recording = False
                raise sd.CallbackAbort()

    stream = sd.InputStream(
        samplerate=SAMPLE_RATE, channels=1, dtype="float32",
        blocksize=VAD_CHUNK_SAMPLES, callback=callback,
    )
    with stream:
        start = time.monotonic()
        while recording and (time.monotonic() - start) < max_duration:
            time.sleep(0.05)

    # If we hit max_duration while the user is still speaking, keep the
    # captured audio instead of discarding the whole utterance.
    if result_audio is None and is_speaking and buffer:
        speech_duration = time.monotonic() - speech_start
        if speech_duration >= min_speech:
            result_audio = np.concatenate(buffer)

    return result_audio


# ---------------------------------------------------------------------------
# Socket server
# ---------------------------------------------------------------------------

def _recv_line(conn: socket.socket, timeout: float = 5.0) -> str:
    """Read one newline-terminated line from socket."""
    conn.settimeout(timeout)
    buf = b""
    try:
        while b"\n" not in buf:
            chunk = conn.recv(256)
            if not chunk:
                break
            buf += chunk
    except socket.timeout:
        pass
    return buf.split(b"\n")[0].decode().strip()


def handle_client(conn: socket.socket, vad: SileroVAD):
    expected_token = os.environ.get("VOICE_SESSION_TOKEN", "")
    try:
        # Auth check
        if expected_token:
            auth_line = _recv_line(conn)
            if not auth_line.startswith("AUTH "):
                conn.sendall(b"ERROR unauthorized - AUTH required\n")
                print(f"{C_YELLOW}  Auth rejected: missing AUTH command{C_RESET}", flush=True)
                return
            provided_token = auth_line.split(None, 1)[1] if " " in auth_line else ""
            if provided_token != expected_token:
                conn.sendall(b"ERROR unauthorized - invalid token\n")
                print(f"{C_YELLOW}  Auth rejected: invalid token{C_RESET}", flush=True)
                return
            conn.sendall(b"OK\n")

        # Read RECORD command
        cmd_line = _recv_line(conn)
        if not cmd_line.startswith("RECORD"):
            conn.sendall(b"ERROR unknown command\n")
            return

        parts = cmd_line.split()
        max_duration = float(parts[1]) if len(parts) > 1 else 60.0

        print(f"{C_CYAN}  Recording (max {max_duration:.0f}s)...{C_RESET}", flush=True)
        audio = record_with_vad(vad, max_duration=max_duration)

        if audio is None:
            conn.sendall(b"SILENCE\n")
            print(f"{C_DIM}  No speech detected{C_RESET}", flush=True)
        else:
            audio_bytes = audio.astype(np.float32).tobytes()
            header = f"OK {len(audio_bytes)}\n".encode()
            conn.sendall(header)
            conn.sendall(audio_bytes)
            duration = len(audio) / SAMPLE_RATE
            print(f"{C_GREEN}  Recorded {duration:.1f}s{C_RESET}", flush=True)

    except Exception as e:
        try:
            conn.sendall(f"ERROR {e}\n".encode())
        except Exception:
            pass
        print(f"  Error: {e}", flush=True)
    finally:
        conn.close()


def run_server(vad: SileroVAD):
    if os.path.exists(SOCKET_PATH):
        os.unlink(SOCKET_PATH)

    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(SOCKET_PATH)
    server.listen(1)

    token_status = "ON" if os.environ.get("VOICE_SESSION_TOKEN") else "OFF (dev mode)"

    print(f"\n{C_BOLD}{'=' * 50}")
    print(f"  Voice Recorder Daemon")
    print(f"{'=' * 50}{C_RESET}")
    print(f"{C_DIM}  Socket: {SOCKET_PATH}")
    print(f"  VAD: Silero ONNX")
    print(f"  Sample rate: {SAMPLE_RATE} Hz")
    print(f"  Auth: {token_status}{C_RESET}")
    print(f"\n{C_GREEN}{C_BOLD}  Ready. Waiting for MCP requests...{C_RESET}")
    print(f"{C_DIM}  (Keep this running while using voice in Claude Code){C_RESET}\n")

    try:
        while True:
            conn, _ = server.accept()
            handle_client(conn, vad)
    except KeyboardInterrupt:
        print(f"\n{C_BOLD}  Shutting down.{C_RESET}")
    finally:
        server.close()
        if os.path.exists(SOCKET_PATH):
            os.unlink(SOCKET_PATH)


# ---------------------------------------------------------------------------
# Test mode
# ---------------------------------------------------------------------------

def test_mic(vad: SileroVAD):
    print("Recording 5s — speak now!", flush=True)
    audio = record_with_vad(vad, max_duration=5.0)
    if audio is None:
        print("No speech detected")
    else:
        print(f"Recorded {len(audio)/SAMPLE_RATE:.1f}s, max amplitude: {np.max(np.abs(audio)):.4f}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    vad_path = ensure_vad_model()
    vad = SileroVAD(str(vad_path))

    if "--test" in sys.argv:
        test_mic(vad)
    else:
        run_server(vad)

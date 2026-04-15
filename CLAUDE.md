# Claude Voice MCP Repo Notes

This repository contains a macOS-focused voice layer for Claude Code.
The main entrypoint is `voice`, which starts:

1. `scripts/voice-recorder.py` as a background microphone daemon in Terminal.app
2. `scripts/voice-mcp.py` as the MCP server used by Claude Code
3. an interactive Claude Code session with an appended system prompt from `config/voice-system-prompt.txt`

## What To Read First

When helping with this repo, read these files first:

1. `README.md` for the current architecture and usage
2. `QUICKSTART.md` for setup and daily workflow
3. `config/voice-system-prompt.txt` for the intended voice interaction style
4. `docs/continuous-mode-design.md` for the design direction and non-goals

## Important Constraints

- This project is intended for macOS, especially Apple Silicon.
- Microphone access is expected to work from Terminal.app, not from arbitrary subprocess contexts.
- The current supported path is the MCP-based flow (`voice` + `voice-mcp.py` + `voice-recorder.py`).
- `scripts/voice-loop.py` is a legacy/fallback path, not the primary architecture.
- Keep Polish as the default language unless there is a clear reason to generalize.

## Safe Publishing / Privacy

- Do not commit real credentials, OAuth client secrets, API keys, session exports, or private notes.
- Treat `sessions/` and local work journals as private by default.
- Keep examples sanitized and portable.

## Onboarding Goal

If a user clones this repo and asks how to configure it, prefer this path:

1. install Python dependencies from `requirements.txt`
2. register the MCP server with:
   `claude mcp add --scope user voice-mcp -- python3 /ABSOLUTE/PATH/TO/scripts/voice-mcp.py`
3. ensure Terminal.app has microphone permission on macOS
4. run `voice`

## Preferred Changes

- Favor small, practical improvements to setup, docs, and reliability.
- Avoid introducing cloud-only dependencies unless clearly marked optional.
- Preserve the project's local-first privacy model where possible.

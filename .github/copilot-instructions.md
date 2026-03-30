# GitHub Copilot Instructions - Reachy Mini Conversation App

## Overview

Conversational robot app for Reachy Mini combining OpenAI's Realtime API, vision processing, and choreographed motion libraries. Real-time audio conversation with async tool-calling for robot control, running on Raspberry Pi (aarch64).

## Build, Test, and Lint Commands

```bash
# Setup (uv recommended)
uv venv --python python3.12 .venv && source .venv/bin/activate && uv sync

# Run app
reachy-mini-conversation-app                          # console mode
reachy-mini-conversation-app --gradio                 # web UI at :7860
reachy-mini-conversation-app --no-camera --gradio     # simulation mode
reachy-mini-conversation-app --head-tracker mediapipe  # with head tracking
reachy-mini-conversation-app --debug                  # verbose logging

# Quality checks
uv run ruff check . --fix          # lint + auto-fix
uv run ruff format .               # format
uv run mypy --pretty --show-error-codes .  # type check (strict mode)
uv run pytest tests/ -v            # all tests
uv run pytest tests/test_moves.py -v                  # single file
uv run pytest tests/test_moves.py::test_dance_queue -v # single test

# All checks at once
uv run mypy --pretty --show-error-codes . && uv run ruff check . --fix && uv run pytest tests/ -v
```

## Architecture

```
User (audio) → fastrtc → OpenAI Realtime API (WebSocket) → Tool Dispatcher → Robot Hardware
                                    ↓                              ↓
                              Vision Pipeline                Motion Manager
                              (camera tool)               (dance/emotion/head)
```

### Core Components

**`openai_realtime.py`** — `OpenaiRealtimeHandler(AsyncStreamHandler)`: manages the WebSocket connection to OpenAI's realtime endpoint. Handles 24kHz audio streaming (in/out), dispatches tool calls to the robot, and tracks per-session cost.

**`tools/core_tools.py`** — Tool system foundation:
- `Tool` (ABC): base class all tools inherit from. Defines `name`, `description`, `parameters_schema`, and `async __call__(deps, **kwargs) -> Dict[str, Any]`.
- `ToolDependencies`: dataclass injected into every tool call, providing `reachy_mini`, `movement_manager`, `camera_worker`, `vision_manager`, `head_wobbler`.
- `dispatch_tool_call()`: JSON args → tool execution with error handling.
- Tools are loaded dynamically from profile's `tools.txt` at startup via `_load_profile_tools()`.

**`moves.py`** — Layered motion system:
- Primary moves (dances, emotions, goto poses, breathing) are mutually exclusive and run sequentially via a queue.
- Secondary moves (speech wobble, face tracking) are additive offsets blended on top.
- Single control point: `ReachyMini.set_target` at ~100 Hz from a dedicated worker thread.
- Other threads communicate via a command queue; secondary offsets use lock-guarded pending values.
- Units: metres for x/y/z, radians for roll/pitch/yaw (world frame). Head pose composed with `compose_world_offset()`.

**`prompts.py`** — Prompt loading with template expansion:
- Loads `instructions.txt` from the active profile directory.
- Supports `[template_name]` placeholders that expand to files from `prompts/<template_name>.txt` (nested paths like `[identities/witty_identity]` supported).
- Also resolves `voice.txt` from the profile for voice selection (default: "cedar").

**`config.py`** — Centralized configuration via `.env` + environment variables. Key vars:
- `OPENAI_API_KEY` (required), `MODEL_NAME` (default: "gpt-realtime")
- `REACHY_MINI_CUSTOM_PROFILE` — select active profile
- `REACHY_MINI_EXTERNAL_PROFILES_DIRECTORY` / `REACHY_MINI_EXTERNAL_TOOLS_DIRECTORY` — load profiles/tools from outside `src/`
- `AUTOLOAD_EXTERNAL_TOOLS` — auto-discover all `*.py` tools in external tools directory
- `LOCKED_PROFILE` constant in `config.py` — hardcode a profile, disabling all switching

## Key Conventions

### Creating a New Tool

1. Create `src/reachy_mini_conversation_app/tools/my_tool.py`
2. Subclass `Tool` with `name`, `description`, `parameters_schema`, and `async __call__`
3. Add the tool name to `profiles/<profile>/tools.txt`
4. Restart app to load

```python
from reachy_mini_conversation_app.tools.core_tools import Tool, ToolDependencies

class MyTool(Tool):
    name = "my_tool"
    description = "What this tool does"
    parameters_schema = {
        "type": "object",
        "properties": {
            "param": {"type": "string", "description": "Parameter description"}
        },
        "required": ["param"],
    }

    async def __call__(self, deps: ToolDependencies, **kwargs: Any) -> Dict[str, Any]:
        # deps.reachy_mini — robot hardware
        # deps.movement_manager — motion queue
        # deps.camera_worker — camera frames
        return {"result": "success"}  # or {"error": "message"}
```

**Tool resolution order**: profile directory → `tools/` core library → external tools directory.

**For tools using external APIs**: lazy-load the client class to avoid startup import errors (see `tools/weather.py` pattern with `_load_client()` classmethod). Store API keys in `.env`.

### Profile System

Each profile lives in `src/reachy_mini_conversation_app/profiles/<name>/`:
```
profiles/my_profile/
├── instructions.txt    # AI personality prompt (required)
├── tools.txt           # Enabled tools, one per line (recommended)
├── voice.txt           # OpenAI voice name (optional, default: "cedar")
└── custom_tool.py      # Profile-specific tool implementations (optional)
```

**Prompt template expansion**: `instructions.txt` can include `[template_name]` on its own line to pull content from `src/reachy_mini_conversation_app/prompts/<template_name>.txt`. Nested paths work: `[identities/witty_identity]`.

**Switching profiles**: set `REACHY_MINI_CUSTOM_PROFILE` in `.env`, or use the Gradio UI "Personality" accordion at runtime (instructions only; tools require restart).

### Motion System Layers

1. **Primary moves** — dances, emotions, goto poses, breathing (queued, non-blocking, mutually exclusive)
2. **Speech wobble** — reactive head movement during AI speech output
3. **Head tracking** — follows detected faces (yolo or mediapipe backend)

Key APIs on `movement_manager`:
- `queue_move(move)` — add a `Move` to the sequential queue
- `clear_move_queue()` — clear all queued moves
- `set_moving_state(duration)` — mark robot as moving for N seconds

### Code Style (enforced by ruff + mypy)

- Line length: 119 chars
- Double quotes, space indentation
- Strict mypy with type hints required
- Docstrings required for public classes/methods (pydocstyle D101-D107)
- isort: `known-first-party` = `reachy_mini`, `reachy_mini_dances_library`, `reachy_mini_toolbox`; `known-local-folder` = `reachy_mini_conversation_app`

### Testing

- Tests in `tests/` with pytest + pytest-asyncio
- Mock robot hardware via `unittest.mock.Mock()` for `ToolDependencies`
- Bug fixes should include a regression test; new features need at least one happy-path test

### Hardware Prerequisites

- Reachy Mini daemon must be running before app start (`TimeoutError` = daemon not started)
- Connects via gRPC (`reachy-mini` package)
- Use `--no-camera` for headless/simulation testing

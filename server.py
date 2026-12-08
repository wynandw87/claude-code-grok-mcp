#!/usr/bin/env python3
"""
Claude Code + Grok MCP Server
Enables Claude Code to collaborate with xAI's Grok AI

Usage:
  As MCP server (default):  python server.py
  Configure model:          python server.py config --model grok-4.7
  Configure voice:          python server.py config --voice eve
  Show current config:      python server.py config --show
  List available models:    python server.py config --list-models
  List available voices:    python server.py config --list-voices
"""

import argparse
import base64
import json
import sys
import os
import signal
import logging
import time
import uuid
import requests
import select
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional

# Server version
__version__ = "4.0.2"

# xAI API endpoints
XAI_API_BASE = "https://api.x.ai/v1"
XAI_RESPONSES_API_URL = f"{XAI_API_BASE}/responses"
XAI_LANGUAGE_MODELS_URL = f"{XAI_API_BASE}/language-models"
XAI_IMAGE_API_URL = f"{XAI_API_BASE}/images/generations"
XAI_IMAGE_EDIT_API_URL = f"{XAI_API_BASE}/images/edits"
XAI_VIDEO_API_URL = f"{XAI_API_BASE}/videos/generations"
XAI_VIDEO_EDIT_API_URL = f"{XAI_API_BASE}/videos/edits"
XAI_VIDEO_EXTEND_API_URL = f"{XAI_API_BASE}/videos/extensions"
XAI_VIDEO_STATUS_URL = f"{XAI_API_BASE}/videos/{{request_id}}"
XAI_FILES_API_URL = f"{XAI_API_BASE}/files"
XAI_TTS_API_URL = f"{XAI_API_BASE}/tts"
XAI_TTS_VOICES_URL = f"{XAI_API_BASE}/tts/voices"
XAI_STT_API_URL = f"{XAI_API_BASE}/stt"
XAI_CUSTOM_VOICES_URL = f"{XAI_API_BASE}/custom-voices"

# Timeouts (seconds)
TIMEOUT_DEFAULT = int(os.environ.get("GROK_TIMEOUT", "180"))
TIMEOUT_TOOLS = 300   # web_search, x_search, code execution, remote MCP
TIMEOUT_UPLOAD = 120
TIMEOUT_IMAGE = 180
TIMEOUT_VIDEO = 300       # video generation submission
TIMEOUT_AUDIO = 300       # TTS (up to 60k chars) / STT
VIDEO_POLL_INTERVAL = 5   # seconds between status checks
VIDEO_POLL_TIMEOUT = 900  # max 15 minutes waiting for video

# Default output directories for generated media
OUTPUT_DIR = os.environ.get("GROK_OUTPUT_DIR", "./generated-images")
VIDEO_OUTPUT_DIR = os.environ.get("GROK_VIDEO_OUTPUT_DIR", "./generated-videos")
AUDIO_OUTPUT_DIR = os.environ.get("GROK_AUDIO_OUTPUT_DIR", "./generated-audio")

# 1 USD = 10,000,000,000 "ticks" in xAI usage objects (1 cent = 100M ticks).
USD_TICKS = 10_000_000_000

# ---------------------------------------------------------------------------
# Audio
# ---------------------------------------------------------------------------

# Speech-to-text input (/v1/stt). Container formats are auto-detected; raw
# formats need audio_format + sample_rate.
MAX_AUDIO_SIZE_MB = 500
SUPPORTED_AUDIO_EXTENSIONS = {
    ".mp3", ".mpga", ".mpeg", ".wav", ".flac", ".m4a", ".ogg", ".opus",
    ".aac", ".webm", ".mp4", ".mkv", ".avi", ".mov",
    ".pcm", ".ulaw", ".mulaw", ".alaw",
}
RAW_AUDIO_EXTENSIONS = {".pcm": "pcm", ".ulaw": "mulaw", ".mulaw": "mulaw", ".alaw": "alaw"}
STT_AUDIO_FORMATS = [
    "pcm", "mulaw", "alaw", "wav", "mp3", "ogg", "opus", "flac", "aac",
    "mp4", "m4a", "mkv", "webm", "avi", "mov",
]
STT_REDACT_TYPES = "pii, pci, phi, or a single type such as ssn"

# Built-in TTS voices. The live roster comes from GET /v1/tts/voices (see
# get_builtin_voices); this copy (2026-12-08) is the offline fallback.
# Every built-in voice is multilingual.
BUILTIN_VOICES_FALLBACK = {
    "altair": "male", "ara": "female", "atlas": "male", "aurora": "female",
    "carina": "female", "castor": "male", "celeste": "female", "cosmo": "male",
    "eve": "female", "helios": "male", "helix": "male", "iris": "female",
    "kepler": "male", "leo": "male", "liora": "female", "lumen": "male",
    "luna": "female", "lux": "male", "naksh": "male", "orion": "male",
    "perseus": "male", "rex": "male", "rigel": "male", "sal": "male",
    "sirius": "male", "ursa": "female", "zagan": "male", "zenith": "male",
}
DEFAULT_VOICE_FALLBACK = "eve"

# Custom voice IDs (voice cloning, /v1/custom-voices) are 8-char lowercase alphanumeric.
import re as _re
_CUSTOM_VOICE_ID_RE = _re.compile(r"^[a-z0-9]{8}$")

_VOICE_ID_RE = _re.compile(r"^[a-z][a-z0-9_-]{1,31}$")

def is_custom_voice_id(voice: str) -> bool:
    return bool(voice) and bool(_CUSTOM_VOICE_ID_RE.match(voice))

# Text-to-speech (/v1/tts)
TTS_AUDIO_FORMATS = ["mp3", "wav", "pcm", "mulaw", "alaw"]
TTS_SAMPLE_RATES = [8000, 16000, 22050, 24000, 44100, 48000]
TTS_MP3_BITRATES = [32, 64, 96, 128, 192]
TTS_FORMAT_EXTENSIONS = {
    "mp3": "mp3", "wav": "wav", "pcm": "pcm", "mulaw": "ulaw", "alaw": "alaw",
}
TTS_LANGUAGES = [
    "auto", "en", "ar-EG", "ar-SA", "ar-AE", "bn", "zh", "fr", "de", "hi", "id",
    "it", "ja", "ko", "pt-BR", "pt-PT", "ru", "es-MX", "es-ES", "tr", "vi",
]
TTS_SPEED_MIN, TTS_SPEED_MAX = 0.7, 1.5
TTS_MAX_REPLACEMENTS = 200
MAX_TTS_TEXT_LENGTH = 60000   # API maximum (billed at $15 / 1M characters)

# Custom voice labels (POST /v1/custom-voices)
CUSTOM_VOICE_GENDERS = ["male", "female", "neutral"]
CUSTOM_VOICE_AGES = ["young", "middle-aged", "old"]
CUSTOM_VOICE_USE_CASES = [
    "conversational", "narration", "characters", "educational",
    "advertisement", "social_media", "entertainment",
]
CUSTOM_VOICE_TONES = [
    "warm", "casual", "professional", "friendly", "authoritative", "expressive", "calm",
]

# ---------------------------------------------------------------------------
# Files / images / video inputs
# ---------------------------------------------------------------------------

MAX_FILE_SIZE_MB = 48
SUPPORTED_FILE_EXTENSIONS = {
    ".txt", ".md", ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".c", ".cpp",
    ".h", ".go", ".rs", ".rb", ".php", ".css", ".html", ".xml", ".yaml", ".yml",
    ".toml", ".ini", ".cfg", ".sh", ".bat", ".ps1", ".csv", ".json", ".jsonl",
    ".pdf", ".log", ".sql", ".r", ".swift", ".kt", ".scala", ".lua",
}

# Image inputs (vision, image editing, video frames/references). The Imagine
# endpoints accept JPEG, PNG and WebP only; 25 MiB per image.
MAX_IMAGE_SIZE_MB = 25
SUPPORTED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

# Video inputs (editing / extension): MP4 only.
MAX_VIDEO_SIZE_MB = 100
SUPPORTED_VIDEO_EXTENSIONS = {".mp4"}

# Session limits
MAX_SESSIONS = 50            # LRU-evict beyond this many live sessions
MAX_SESSION_TURNS = 20       # sliding window of turns sent per request

# ---------------------------------------------------------------------------
# Models (verified against GET /v1/models on 2026-12-08)
# ---------------------------------------------------------------------------

# Text models. Prices are per 1M tokens (input / output) below 200k prompt
# tokens; at 200k+ the whole request is billed at 2x.
TEXT_MODEL_INFO = {
    "grok-4.7": "Grok 4.7 flagship - xAI's recommended default (500k context, $2/$6) - Default",
    "grok-4.6": "Grok 4.6 (500k context, $2/$6)",
    "grok-4.5": "Grok 4.5 (500k context, $2/$6)",
    "grok-4.3": "Grok 4.3 - cheaper, reasoning can be turned off (1M context, $1.25/$2.50)",
    "grok-4.20-0309-reasoning": "Grok 4.20 with reasoning (1M context, $1.25/$2.50)",
    "grok-4.20-0309-non-reasoning": "Grok 4.20 without reasoning (1M context, $1.25/$2.50)",
    "grok-4.20-multi-agent-0309": "Grok 4.20 multi-agent research; reasoning_effort sets 4 (low/medium) or 16 (high/xhigh) agents (1M context, $1.25/$2.50)",
}
TEXT_MODELS = list(TEXT_MODEL_INFO)
DEFAULT_MODEL_FALLBACK = "grok-4.7"

# Slugs xAI has retired; a config file still naming one falls back to the default.
RETIRED_MODELS = {
    "grok-build-0.1": "retired - its alias grok-build-latest now points to grok-4.5",
    "grok-imagine-image-quality": "retired 2026-11-02 - replaced by grok-imagine-image-2.0",
    "grok-imagine-image-pro": "retired - replaced by grok-imagine-image-2.0",
}

# reasoning_effort values each model accepts. An empty list means the model
# rejects the parameter. Models not listed here (e.g. newer releases) get the
# value passed through and the API decides.
REASONING_EFFORTS_BY_MODEL = {
    "grok-4.7": ["low", "medium", "high", "xhigh"],
    "grok-4.6": ["low", "medium", "high", "xhigh"],
    "grok-4.5": ["low", "medium", "high", "xhigh"],   # xhigh is served as high
    "grok-4.3": ["none", "low", "medium"],
    "grok-4.20-multi-agent-0309": ["low", "medium", "high", "xhigh"],
    "grok-4.20-0309-reasoning": [],
    "grok-4.20-0309-non-reasoning": [],
}
REASONING_EFFORTS = ["none", "low", "medium", "high", "xhigh"]

# Image models
IMAGE_MODEL_INFO = {
    "grok-imagine-image": "Imagine image gen + editing ($0.02/img) - Default",
    "grok-imagine-image-2.0": "Imagine Image 2.0 - higher quality, `quality` control, multi-image editing (from $0.04/img at low quality)",
}
IMAGE_MODELS = list(IMAGE_MODEL_INFO)
DEFAULT_IMAGE_MODEL = "grok-imagine-image"
IMAGE_QUALITY_MODELS = {"grok-imagine-image-2.0"}       # accept `quality`
MULTI_IMAGE_EDIT_MODELS = {"grok-imagine-image-2.0"}    # accept up to 5 sources
IMAGE_QUALITIES = ["low", "medium", "auto"]
IMAGE_RESOLUTIONS = ["1k", "1.5k", "2k"]
IMAGE_ASPECT_RATIOS = [
    "1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3", "2:1", "1:2",
    "19.5:9", "9:19.5", "20:9", "9:20", "21:9", "5:2", "auto",
]
MAX_EDIT_SOURCE_IMAGES = 5

# Video models
VIDEO_MODEL_INFO = {
    "grok-imagine-video-1.5-lite": "Imagine Video 1.5 Lite - text/image-to-video, lip-synced audio, 1080p (upscaled from 720p), $0.02/sec - Default",
    "grok-imagine-video-1.5": "Imagine Video 1.5 - native 1080p, up to 14 reference images, 3 preset voices, first/last/key frames, $0.08/sec",
    "grok-imagine-video": "Imagine Video 1.0 - up to 720p, up to 7 reference images; the only model for video editing and extension, $0.05/sec",
}
VIDEO_MODELS = list(VIDEO_MODEL_INFO)
DEFAULT_VIDEO_MODEL = "grok-imagine-video-1.5-lite"
# /v1/videos/edits and /v1/videos/extensions accept only this model.
VIDEO_EDIT_MODEL = "grok-imagine-video"
VIDEO_EDIT_MODELS = [VIDEO_EDIT_MODEL]
VIDEO_ASPECT_RATIOS = ["1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3", "21:9", "5:2"]
VIDEO_RESOLUTIONS = ["480p", "720p", "1080p"]
VIDEO_MAX_1080P_EXCLUDED = {"grok-imagine-video"}          # tops out at 720p
VIDEO_REFERENCE_IMAGE_LIMITS = {"grok-imagine-video-1.5": 14, "grok-imagine-video": 7}
VIDEO_REFERENCE_MAX_DURATION = {"grok-imagine-video-1.5": 15, "grok-imagine-video": 10}
VIDEO_PINNED_FRAME_MODELS = {"grok-imagine-video-1.5"}     # last_frame, keyframes, voices
MAX_VIDEO_KEYFRAMES = 4
MAX_VIDEO_REFERENCE_VOICES = 3
VIDEO_EXTEND_MIN, VIDEO_EXTEND_MAX = 2, 10

# Everything `config --list-models` shows.
AVAILABLE_MODELS = {**TEXT_MODEL_INFO, **IMAGE_MODEL_INFO, **VIDEO_MODEL_INFO}

# Config file location
def get_config_path() -> Path:
    """Get the config file path (cross-platform)"""
    if sys.platform == "win32":
        base = Path(os.environ.get("USERPROFILE", "~"))
    else:
        base = Path(os.environ.get("HOME", "~"))
    return base.expanduser() / ".claude-mcp-servers" / "grok" / "config.json"

def load_config() -> Dict[str, Any]:
    """Load configuration from file"""
    config_path = get_config_path()
    if config_path.exists():
        try:
            with open(config_path, "r") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return {}

def save_config(config: Dict[str, Any]) -> bool:
    """Save configuration to file"""
    config_path = get_config_path()
    try:
        config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(config_path, "w") as f:
            json.dump(config, f, indent=2)
        return True
    except IOError as e:
        print(f"Error saving config: {e}", file=sys.stderr)
        return False

def get_default_model() -> str:
    """Get the default model from config file or use fallback.

    A config file holding a retired or non-text model would otherwise poison
    every text call with an opaque API error, so validate it here. Unknown ids
    are trusted (they may be newer than this file): `config --model` checks
    them against the live model list before saving.
    """
    config = load_config()
    configured = config.get("model")
    if configured is None or configured in TEXT_MODELS:
        return configured or DEFAULT_MODEL_FALLBACK
    if configured in RETIRED_MODELS or configured in IMAGE_MODEL_INFO or configured in VIDEO_MODEL_INFO:
        reason = RETIRED_MODELS.get(configured, "not a text model")
        # Runs at import time, before the logger global exists - stderr is the
        # only safe channel here (stdout carries JSON-RPC).
        print(
            f"Warning: configured model '{configured}' is {reason}; "
            f"falling back to {DEFAULT_MODEL_FALLBACK}. "
            f"Run 'python server.py config --model <model>' to update it.",
            file=sys.stderr,
        )
        return DEFAULT_MODEL_FALLBACK
    return configured

def get_default_voice() -> str:
    """Get the default TTS voice from config file or use fallback.

    Runs at import time, so it checks the offline voice list (no network).
    """
    config = load_config()
    voice = str(config.get("voice") or "").strip().lower()
    # `config --voice` already checked it against the live roster, so trust
    # any well-formed id - it may be a voice newer than the bundled list.
    if voice in BUILTIN_VOICES_FALLBACK or is_custom_voice_id(voice) or _VOICE_ID_RE.match(voice):
        return voice
    return DEFAULT_VOICE_FALLBACK

def handle_config_command(args) -> int:
    """Handle the config subcommand"""
    if args.list_models:
        current = get_default_model()
        sections = [
            ("Text models (chat, ask, search, vision...)", TEXT_MODEL_INFO),
            ("Image models (generate_image / edit_image 'model')", IMAGE_MODEL_INFO),
            ("Video models (generate_video 'model')", VIDEO_MODEL_INFO),
        ]
        for title, models in sections:
            print(f"{title}:")
            print("-" * 60)
            for model, description in models.items():
                marker = " *" if model == current else ""
                print(f"  {model}{marker}")
                print(f"    {description}")
            print()
        live = fetch_language_models()
        if live:
            extra = sorted(m for m in live if m not in TEXT_MODELS)
            if extra:
                print("Also available on your xAI account (newer than this server's list):")
                print("  " + ", ".join(extra))
                print()
        print("* = currently selected default text model")
        return 0

    if args.list_voices:
        current = get_default_voice()
        voices = get_builtin_voices()
        print(f"Built-in TTS voices ({len(voices)}, all multilingual):")
        print("-" * 50)
        for voice, gender in voices.items():
            marker = " *" if voice == current else ""
            print(f"  {voice}{marker}  ({gender})")
        print()
        print("Custom cloned voices (8-character IDs) are also accepted; list yours with")
        print("the 'list_voices' tool or create one with 'create_voice'.")
        print("* = currently selected")
        return 0

    if args.show:
        config = load_config()
        print(f"Current model: {get_default_model()}")
        print(f"Current voice: {get_default_voice()}")
        print(f"Config file: {get_config_path()}")
        if config:
            print(f"Config contents: {json.dumps(config, indent=2)}")
        return 0

    if args.model:
        model = args.model.strip()
        if model in IMAGE_MODEL_INFO or model in VIDEO_MODEL_INFO:
            print(
                f"Error: '{model}' is an image/video model and cannot be the "
                f"default chat model. Choose one of: {', '.join(TEXT_MODELS)}",
                file=sys.stderr,
            )
            return 1
        if model in RETIRED_MODELS:
            print(f"Error: '{model}' is {RETIRED_MODELS[model]}.", file=sys.stderr)
            return 1
        if model not in TEXT_MODELS:
            live = fetch_language_model_ids()
            if live is None:
                print(f"Error: Unknown model '{model}'", file=sys.stderr)
                print("Set XAI_API_KEY to check it against your account's live model list, or", file=sys.stderr)
                print("run 'python server.py config --list-models' to see known models.", file=sys.stderr)
                return 1
            if model not in live:
                print(f"Error: '{model}' is not a text model on your xAI account", file=sys.stderr)
                print("Run 'python server.py config --list-models' to see available models", file=sys.stderr)
                return 1

        config = load_config()
        config["model"] = model
        if save_config(config):
            print(f"Default model set to: {model}")
            print("Restart Claude Code for changes to take effect.")
            return 0
        return 1

    if args.voice:
        voice = args.voice.strip().lower()
        if voice not in get_builtin_voices() and not is_custom_voice_id(voice):
            print(f"Error: Unknown voice '{args.voice}'", file=sys.stderr)
            print("Run 'python server.py config --list-voices' to see available voices", file=sys.stderr)
            return 1

        config = load_config()
        config["voice"] = voice
        if save_config(config):
            print(f"Default voice set to: {voice}")
            print("Restart Claude Code for changes to take effect.")
            return 0
        return 1

    # No args - show help
    print("Usage:")
    print("  python server.py config --model <model>  Set default text model")
    print("  python server.py config --voice <voice>  Set default TTS voice")
    print("  python server.py config --show           Show current config")
    print("  python server.py config --list-models    List available models")
    print("  python server.py config --list-voices    List available TTS voices")
    return 0

# Only configure logging when running as MCP server (not CLI)
def setup_logging():
    """Configure logging to stderr (stdout is for JSON-RPC)"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        stream=sys.stderr
    )
    return logging.getLogger(__name__)

# Input limits for security
MAX_PROMPT_LENGTH = 100000  # 100K characters
MAX_CODE_LENGTH = 500000    # 500K characters for code review

# Default model - loaded from config
DEFAULT_MODEL = get_default_model()

# Default TTS voice - loaded from config
DEFAULT_VOICE = get_default_voice()

# Session management
SESSION_EXPIRY_SECONDS = 30 * 60  # 30 minutes
sessions: Dict[str, Dict[str, Any]] = {}

def generate_session_id() -> str:
    return uuid.uuid4().hex[:8]

def prune_expired_sessions():
    now = time.time()
    expired = [
        sid for sid, s in sessions.items()
        if now - s["last_active"] > SESSION_EXPIRY_SECONDS
    ]
    for sid in expired:
        if logger:
            logger.info(f"Session {sid} expired (model={sessions[sid]['model']})")
        del sessions[sid]

def evict_sessions_over_limit():
    """Drop least-recently-active sessions once MAX_SESSIONS is exceeded."""
    while len(sessions) > MAX_SESSIONS:
        oldest = min(sessions, key=lambda sid: sessions[sid]["last_active"])
        if logger:
            logger.info(f"Session {oldest} evicted (session limit {MAX_SESSIONS} reached)")
        del sessions[oldest]

def build_session_input(session: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Responses API `input` for a session: system prompt plus the recent turns.

    History is windowed by whole turns (user message + every output item the
    model returned, including encrypted reasoning) so a reasoning item is never
    separated from its answer. Without a window, cost grows quadratically and a
    long session eventually exceeds the context window.
    """
    items: List[Dict[str, Any]] = []
    if session.get("system_prompt"):
        items.append({"role": "system", "content": session["system_prompt"]})
    for turn in session["turns"][-MAX_SESSION_TURNS:]:
        items.append(turn["input"])
        items.extend(turn["output"])
    return items

# Graceful shutdown flag
shutdown_requested = False
logger = None

# API key storage
API_KEY = None

class ShutdownRequested(Exception):
    """Raised from the signal handler to interrupt a blocked stdin read."""

class RequestCancelled(Exception):
    """Raised when the client cancels a long-running request mid-flight."""

class StdinReader:
    """Line reader over the raw stdin file descriptor.

    sys.stdin's TextIOWrapper reads ahead: once it has pulled several
    messages into its buffer, select() on the fd reports nothing pending, so
    a cancel notification sitting in that buffer would go unseen. Reading the
    fd directly keeps one buffer we control. Input is decoded as UTF-8 on
    every platform (Windows would otherwise use the ANSI code page).
    """

    def __init__(self, fd: Optional[int] = None):
        self.fd = sys.stdin.fileno() if fd is None else fd
        self.buffer = b""
        self.eof = False
        self.can_poll = os.name == "posix"

    def _split_line(self) -> Optional[str]:
        if b"\n" not in self.buffer:
            return None
        raw, self.buffer = self.buffer.split(b"\n", 1)
        return raw.decode("utf-8", errors="replace")

    def readline(self) -> Optional[str]:
        """Block for the next line; None at EOF."""
        while True:
            line = self._split_line()
            if line is not None:
                return line
            if self.eof:
                if self.buffer:
                    rest, self.buffer = self.buffer, b""
                    return rest.decode("utf-8", errors="replace")
                return None
            chunk = os.read(self.fd, 65536)
            if not chunk:
                self.eof = True
            self.buffer += chunk

    def poll_lines(self) -> List[str]:
        """Complete lines available right now, without blocking (POSIX only)."""
        if self.can_poll and not self.eof:
            try:
                while select.select([self.fd], [], [], 0)[0]:
                    chunk = os.read(self.fd, 65536)
                    if not chunk:
                        self.eof = True
                        break
                    self.buffer += chunk
            except (OSError, ValueError):
                pass
        lines = []
        while True:
            line = self._split_line()
            if line is None:
                return lines
            lines.append(line)

stdin_reader: Optional[StdinReader] = None

# Messages read off stdin while waiting on a long job, replayed by the main loop.
pending_stdin_lines: List[str] = []
# Requests the client cancelled before the main loop got to them.
cancelled_request_ids: set = set()

def _cancel_target(line: str) -> Any:
    """requestId if line is a notifications/cancelled message, else None."""
    try:
        message = json.loads(line)
    except json.JSONDecodeError:
        return None
    if isinstance(message, dict) and message.get("method") == "notifications/cancelled":
        return (message.get("params") or {}).get("requestId")
    return None

def check_for_cancellation(target_request_id: Any) -> bool:
    """Drain stdin without blocking, looking for a cancel of target_request_id.

    Unrelated messages are buffered for the main loop rather than dropped.
    Cancels for other requests are remembered so a request still queued
    behind this one is skipped instead of run (and billed) later. On Windows
    select() can't watch a pipe, so only already-buffered lines are seen.
    """
    reader = stdin_reader
    new_lines = reader.poll_lines() if reader is not None else []
    cancelled = False
    for raw in new_lines:
        line = raw.strip()
        if not line:
            continue
        target = _cancel_target(line)
        if target is None:
            pending_stdin_lines.append(line)
        elif target == target_request_id:
            cancelled = True
        else:
            cancelled_request_ids.add(target)
    return cancelled

def handle_shutdown(signum, frame):
    """Handle shutdown signals gracefully.

    Raises rather than only setting a flag: per PEP 475 a blocking
    sys.stdin.readline() is transparently retried after a signal, so a flag
    alone would leave the process stuck until EOF.
    """
    global shutdown_requested
    if logger:
        logger.info(f"Received signal {signum}, shutting down gracefully...")
    shutdown_requested = True
    raise ShutdownRequested()

# Initialize Grok
GROK_AVAILABLE = False
GROK_ERROR = ""

def init_grok() -> bool:
    """Initialize Grok API with proper error handling"""
    global GROK_AVAILABLE, GROK_ERROR, API_KEY

    # Get API key from environment
    API_KEY = os.environ.get("XAI_API_KEY")
    if not API_KEY:
        GROK_ERROR = "XAI_API_KEY environment variable is not set"
        if logger:
            logger.error(GROK_ERROR)
        return False

    GROK_AVAILABLE = True
    if logger:
        logger.info(f"Grok API initialized successfully with model: {DEFAULT_MODEL}")
    return True

def send_response(response: Dict[str, Any]):
    """Send a JSON-RPC response"""
    try:
        print(json.dumps(response), flush=True)
    except Exception as e:
        logger.error(f"Failed to send response: {e}")

def truncate_input(text: str, max_length: int, field_name: str) -> str:
    """Truncate input and log warning if needed"""
    if len(text) > max_length:
        logger.warning(f"{field_name} truncated from {len(text)} to {max_length} characters")
        return text[:max_length]
    return text

# ---------------------------------------------------------------------------
# Responses API helpers
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# HTTP with retry
# ---------------------------------------------------------------------------

# 429 and 503 mean the request was NOT processed, so retrying is safe and
# cannot double-charge. Ambiguous 5xx responses are only retried on read-only
# GETs, where a duplicate request has no billing side effect.
RETRY_STATUSES_WRITE = {429, 503}
RETRY_STATUSES_READ = {429, 500, 502, 503, 504}
MAX_API_RETRIES = 3
RETRY_BASE_DELAY = 2  # seconds; doubled per attempt

def _retry_delay(response: Optional[Any], attempt: int) -> float:
    """Honour Retry-After when present, else exponential backoff."""
    if response is not None:
        retry_after = response.headers.get("Retry-After")
        if retry_after:
            try:
                return min(float(retry_after), 60.0)
            except ValueError:
                pass
    return RETRY_BASE_DELAY * (2 ** attempt)

def request_with_retry(
    method: str,
    url: str,
    *,
    retry_statuses: Optional[set] = None,
    max_retries: int = MAX_API_RETRIES,
    rewind: Optional[Any] = None,
    **kwargs,
) -> Any:
    """requests.request with bounded retry on transient failures.

    `rewind` is called before each retry so multipart uploads can seek their
    file handles back to the start (a consumed handle would otherwise resend
    an empty body).
    """
    if retry_statuses is None:
        retry_statuses = RETRY_STATUSES_READ if method.upper() == "GET" else RETRY_STATUSES_WRITE

    last_error = ""
    for attempt in range(max_retries + 1):
        if attempt > 0 and rewind is not None:
            rewind()
        try:
            response = requests.request(method, url, **kwargs)
        except requests.RequestException as e:
            last_error = f"{type(e).__name__}: {e}"
            # A write that failed after its body went out (read timeout,
            # dropped connection) may already be running and billed on xAI's
            # side; re-sending it would bill again. Only ConnectTimeout is
            # known to fail before any bytes were sent.
            if method.upper() != "GET" and not isinstance(e, requests.exceptions.ConnectTimeout):
                raise RuntimeError(
                    f"Request to {url} failed ({last_error}). It was not retried because "
                    f"xAI may already have processed (and billed) it; check before re-running."
                )
            if attempt >= max_retries:
                raise RuntimeError(
                    f"Request to {url} failed after {attempt + 1} attempts - {last_error}"
                )
            delay = _retry_delay(None, attempt)
        else:
            if response.status_code not in retry_statuses or attempt >= max_retries:
                return response
            last_error = f"HTTP {response.status_code}"
            delay = _retry_delay(response, attempt)

        if logger:
            logger.warning(
                f"{last_error} from {url}, retrying in {delay:.0f}s "
                f"(attempt {attempt + 2}/{max_retries + 1})"
            )
        time.sleep(delay)

    # Unreachable: the loop either returns or raises.
    raise RuntimeError(f"Request to {url} failed - {last_error}")

# ---------------------------------------------------------------------------
# Model / voice catalog helpers
# ---------------------------------------------------------------------------

_live_cache: Dict[str, Any] = {}

def _api_key() -> Optional[str]:
    return API_KEY or os.environ.get("XAI_API_KEY")

def _get_json(url: str, timeout: int = 15) -> Optional[Any]:
    """GET a JSON endpoint; None on any failure (callers fall back offline)."""
    key = _api_key()
    if not key:
        return None
    try:
        response = request_with_retry(
            "GET", url, headers={"Authorization": f"Bearer {key}"},
            timeout=timeout, max_retries=1,
        )
        if response.status_code != 200:
            return None
        return response.json()
    except Exception:
        return None

def fetch_language_models() -> Optional[Dict[str, List[str]]]:
    """Live text models on this account: {id: [aliases]}. Cached; None if offline."""
    if "language_models" not in _live_cache:
        data = _get_json(XAI_LANGUAGE_MODELS_URL)
        models = None
        if isinstance(data, dict):
            entries = data.get("models") or data.get("data") or []
            models = {e["id"]: list(e.get("aliases") or []) for e in entries if e.get("id")}
        if models is None:
            return None  # don't cache failures
        _live_cache["language_models"] = models
    return _live_cache["language_models"]

def fetch_language_model_ids() -> Optional[set]:
    """Every live text model id and alias, or None if the list can't be fetched."""
    models = fetch_language_models()
    if models is None:
        return None
    ids = set(models)
    for aliases in models.values():
        ids.update(aliases)
    return ids

def get_builtin_voices() -> Dict[str, str]:
    """Built-in TTS voices {voice_id: gender}, live from GET /v1/tts/voices.

    Cached for the life of the process; falls back to the bundled list.
    """
    if "voices" not in _live_cache:
        data = _get_json(XAI_TTS_VOICES_URL)
        voices = None
        if isinstance(data, dict) and isinstance(data.get("voices"), list):
            voices = {
                str(v["voice_id"]).lower(): v.get("gender") or "unknown"
                for v in data["voices"] if v.get("voice_id")
            }
        if not voices:
            return dict(BUILTIN_VOICES_FALLBACK)
        _live_cache["voices"] = voices
    return _live_cache["voices"]

def normalize_voice(voice: Optional[str]) -> str:
    """Validate a built-in or custom voice id; returns it lowercased."""
    v = str(voice or "").strip().lower()
    if not v:
        raise ValueError("voice cannot be empty")
    if v in get_builtin_voices() or v in BUILTIN_VOICES_FALLBACK or is_custom_voice_id(v):
        return v
    raise ValueError(
        f"Unknown voice '{voice}'. Use a built-in voice "
        f"({', '.join(sorted(get_builtin_voices()))}) or a custom voice ID "
        f"(8 lowercase letters/digits, see the list_voices tool)."
    )

def resolve_text_model(model: Optional[str]) -> str:
    """Pick the text model for a call: explicit, else the configured default.

    Unknown ids are passed through so models newer than this file still work;
    the API rejects ids that don't exist.
    """
    m = str(model or "").strip()
    if not m:
        return DEFAULT_MODEL
    if m in IMAGE_MODEL_INFO or m in VIDEO_MODEL_INFO:
        raise ValueError(f"'{m}' is an image/video model; choose a text model: {', '.join(TEXT_MODELS)}")
    if m in RETIRED_MODELS:
        raise ValueError(f"'{m}' is {RETIRED_MODELS[m]}. Choose one of: {', '.join(TEXT_MODELS)}")
    return m

def validate_reasoning_effort(model: str, effort: Optional[str]) -> Optional[str]:
    """Check reasoning_effort against what the model accepts (the API 400s otherwise)."""
    if effort is None or effort == "":
        return None
    e = str(effort).strip().lower()
    if e not in REASONING_EFFORTS:
        raise ValueError(f"reasoning_effort must be one of: {', '.join(REASONING_EFFORTS)}")
    allowed = REASONING_EFFORTS_BY_MODEL.get(model)
    if allowed is None:
        return e  # unknown/newer model: let the API decide
    if not allowed:
        raise ValueError(f"{model} does not support reasoning_effort; omit it or use another model.")
    if e not in allowed:
        raise ValueError(f"{model} accepts reasoning_effort: {', '.join(allowed)} (got '{e}').")
    return e

def format_cost(usage: Optional[Dict[str, Any]]) -> str:
    """'$0.0400' from a usage object's cost_in_usd_ticks; '' when absent."""
    if not isinstance(usage, dict):
        return ""
    ticks = usage.get("cost_in_usd_ticks")
    if not isinstance(ticks, (int, float)):
        return ""
    return f"${ticks / USD_TICKS:.4f}"

def is_url(value: str) -> bool:
    return str(value).startswith(("https://", "http://"))

def _json_headers() -> Dict[str, str]:
    return {"Content-Type": "application/json", "Authorization": f"Bearer {API_KEY}"}

def _api_error(label: str, response: Any) -> RuntimeError:
    return RuntimeError(f"{label} failed (HTTP {response.status_code}): {response.text}")

def build_tool_spec(tool_type: str, **kwargs) -> Dict[str, Any]:
    """Build a server-side tool specification for the Responses API."""
    spec: Dict[str, Any] = {"type": tool_type}
    for key, value in kwargs.items():
        if value is not None:
            spec[key] = value
    return spec

def parse_responses_output(response_json: Dict[str, Any]) -> Dict[str, Any]:
    """Parse a Responses API result into text, citations, usage and raw output."""
    text_parts: List[str] = []
    citations: List[Dict[str, str]] = []

    for item in response_json.get("output", []):
        if item.get("type") != "message":
            continue
        for block in item.get("content", []):
            if block.get("type") != "output_text":
                continue
            text_parts.append(block.get("text", ""))
            # Inline citations are on by default for search tools.
            for ann in block.get("annotations", []) or []:
                if ann.get("type") == "url_citation" and ann.get("url"):
                    citations.append({"url": ann["url"], "title": ann.get("title", "")})

    # The response-level list holds every source the agent looked at.
    for url in response_json.get("citations", []) or []:
        if isinstance(url, str):
            citations.append({"url": url, "title": ""})

    result = {
        "text": "\n".join(text_parts),
        "citations": citations,
        "usage": response_json.get("usage", {}),
        "output": response_json.get("output", []),
        "model": response_json.get("model"),
        "status": response_json.get("status"),
    }
    if response_json.get("status") == "incomplete":
        details = response_json.get("incomplete_details") or {}
        result["text"] += f"\n\n[Response incomplete: {details.get('reason', 'unknown reason')}]"
    return result

def format_citations(citations: List[Dict[str, str]], limit: int = 25) -> str:
    """Format citation objects into a markdown Sources section."""
    if not citations:
        return ""
    seen = set()
    lines = ["", "**Sources:**"]
    for c in citations:
        url = c.get("url", "")
        if not url or url in seen:
            continue
        seen.add(url)
        title = c.get("title") or ""
        # Inline citation titles are just the footnote number ("1", "2"...).
        label = url if (not title or title.isdigit()) else title
        lines.append(f"- [{label}]({url})")
        if len(seen) >= limit:
            break
    return "\n".join(lines) if len(lines) > 2 else ""

def build_user_content(
    prompt: str,
    file_ids: Optional[List[str]] = None,
    image_urls: Optional[List[str]] = None,
) -> Any:
    """User message content: plain text, or parts when files/images are attached."""
    if not file_ids and not image_urls:
        return prompt
    parts: List[Dict[str, Any]] = []
    for url in image_urls or []:
        parts.append({"type": "input_image", "image_url": url})
    parts.append({"type": "input_text", "text": prompt})
    for fid in file_ids or []:
        parts.append({"type": "input_file", "file_id": fid})
    return parts

def call_responses(
    input_items: List[Dict[str, Any]],
    model: Optional[str] = None,
    tools: Optional[List[Dict[str, Any]]] = None,
    reasoning_effort: Optional[str] = None,
    timeout: int = TIMEOUT_DEFAULT,
    prompt_cache_key: Optional[str] = None,
    max_turns: Optional[int] = None,
) -> Dict[str, Any]:
    """POST /v1/responses with a full input array. Returns parse_responses_output()."""
    model = resolve_text_model(model)
    effort = validate_reasoning_effort(model, reasoning_effort)
    payload: Dict[str, Any] = {
        "model": model,
        "input": input_items,
        "store": False,
    }
    if effort:
        payload["reasoning"] = {"effort": effort}
    if model in REASONING_EFFORTS_BY_MODEL and REASONING_EFFORTS_BY_MODEL[model]:
        # Reasoning models return this by default; asking explicitly is
        # recommended so multi-turn callers can pass it back.
        payload["include"] = ["reasoning.encrypted_content"]
    if tools:
        payload["tools"] = tools
    if max_turns:
        payload["max_turns"] = int(max_turns)
    if prompt_cache_key:
        payload["prompt_cache_key"] = prompt_cache_key

    response = request_with_retry(
        "POST", XAI_RESPONSES_API_URL, json=payload, headers=_json_headers(), timeout=timeout,
    )
    if response.status_code != 200:
        raise RuntimeError(f"Grok API error (HTTP {response.status_code}): {response.text}")
    return parse_responses_output(response.json())

def call_grok_responses(
    prompt: str,
    system_prompt: Optional[str] = None,
    tools: Optional[List[Dict[str, Any]]] = None,
    file_ids: Optional[List[str]] = None,
    timeout: int = TIMEOUT_DEFAULT,
    model: Optional[str] = None,
    reasoning_effort: Optional[str] = None,
    image_urls: Optional[List[str]] = None,
    max_turns: Optional[int] = None,
) -> Dict[str, Any]:
    """Single-turn Responses API call: optional system prompt + one user message."""
    input_items: List[Dict[str, Any]] = []
    if system_prompt:
        input_items.append({"role": "system", "content": system_prompt})
    input_items.append({"role": "user", "content": build_user_content(prompt, file_ids, image_urls)})
    return call_responses(
        input_items, model=model, tools=tools, reasoning_effort=reasoning_effort,
        timeout=timeout, max_turns=max_turns,
    )

# ---------------------------------------------------------------------------
# File upload helpers
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Credential-file blocklist
# ---------------------------------------------------------------------------
# Tools that read a local file send its contents to xAI. If Claude is ever
# steered by hostile content (a web page, a file in a cloned repo), it could be
# told to "upload ~/.claude.json". These files are refused whatever the path,
# extension or symlink used to reach them.

SENSITIVE_HOME_DIRS = [
    ".ssh", ".aws", ".gnupg", ".azure", ".kube", ".docker", ".password-store",
    os.path.join(".config", "gh"), os.path.join(".config", "gcloud"),
]
SENSITIVE_FILE_NAMES = {
    ".claude.json", ".netrc", ".npmrc", ".pypirc", ".git-credentials", ".htpasswd",
    "credentials", "credentials.json", "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519",
}
SENSITIVE_EXTENSIONS = {".pem", ".key", ".p12", ".pfx", ".keystore", ".jks"}
# Secret-sounding names; whole words so e.g. "tokenizer.py" is still allowed.
_SENSITIVE_NAME_RE = _re.compile(
    r"(^|[^a-z])(secrets?|credentials?|tokens?|private[_-]?keys?|api[_-]?keys?|passwords?|passwd)([^a-z]|$)"
)

def reject_sensitive_path(real_path: str, check_name_words: bool = False) -> None:
    """Raise if real_path (already symlink-resolved) looks like a credentials file."""
    name = os.path.basename(real_path).lower()
    home = os.path.realpath(os.path.expanduser("~"))
    blocked = (
        name in SENSITIVE_FILE_NAMES
        or name == ".env" or name.startswith(".env.")
        or Path(name).suffix in SENSITIVE_EXTENSIONS
        or any(
            real_path == os.path.join(home, d) or real_path.startswith(os.path.join(home, d) + os.sep)
            for d in SENSITIVE_HOME_DIRS
        )
        or (check_name_words and _SENSITIVE_NAME_RE.search(name))
    )
    if blocked:
        raise ValueError(
            f"Refusing to send {real_path} to xAI: it looks like a credentials/secrets file. "
            f"If it really is safe to share, copy it to a file with a neutral name first."
        )

def validate_file_path(file_path: str, max_size_mb: int = MAX_FILE_SIZE_MB) -> str:
    """Validate file exists, size, extension. Returns the resolved absolute path.

    Symlinks are resolved first so the checks apply to the real file.
    """
    abs_path = os.path.realpath(file_path)
    if not os.path.isfile(abs_path):
        raise ValueError(f"File not found: {abs_path}")
    reject_sensitive_path(abs_path, check_name_words=True)
    size_mb = os.path.getsize(abs_path) / (1024 * 1024)
    if size_mb > max_size_mb:
        raise ValueError(f"File too large: {size_mb:.1f}MB (max {max_size_mb}MB)")
    ext = Path(abs_path).suffix.lower()
    if ext not in SUPPORTED_FILE_EXTENSIONS:
        raise ValueError(f"Unsupported file type: {ext}. Supported: {', '.join(sorted(SUPPORTED_FILE_EXTENSIONS))}")
    return abs_path

def upload_file_to_xai(file_path: str) -> Dict[str, Any]:
    """Upload a file to xAI Files API. Returns {file_id, filename}."""
    abs_path = validate_file_path(file_path)
    filename = os.path.basename(abs_path)

    with open(abs_path, "rb") as f:
        response = request_with_retry(
            "POST",
            XAI_FILES_API_URL,
            files={"file": (filename, f)},
            data={"purpose": "assistants"},
            headers={"Authorization": f"Bearer {API_KEY}"},
            timeout=TIMEOUT_UPLOAD,
            rewind=lambda: f.seek(0),
        )

    if response.status_code != 200:
        raise RuntimeError(f"File upload failed (HTTP {response.status_code}): {response.text}")

    result = response.json()
    return {
        "file_id": result.get("id", ""),
        "filename": result.get("filename", filename),
    }

# ---------------------------------------------------------------------------
# Image and vision helpers (unchanged endpoints)
# ---------------------------------------------------------------------------

IMAGE_MIME_TYPES = {
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".png": "image/png", ".webp": "image/webp",
}
MIME_EXTENSIONS = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}

def get_mime_type(file_path: str) -> str:
    """Detect MIME type from file extension.

    Raises on unknown extensions rather than mislabelling arbitrary bytes as
    image/jpeg, which would let any local file be uploaded as an "image".
    """
    ext = Path(file_path).suffix.lower()
    if ext not in IMAGE_MIME_TYPES:
        raise ValueError(
            f"Unsupported image type: {ext or '(no extension)'}. "
            f"Supported: {', '.join(sorted(SUPPORTED_IMAGE_EXTENSIONS))}"
        )
    return IMAGE_MIME_TYPES[ext]

def _validate_input_path(
    file_path: str, extensions: set, max_size_mb: int, kind: str
) -> str:
    """Shared validation for local files read and sent to xAI (symlinks resolved)."""
    abs_path = os.path.realpath(file_path)
    if not os.path.isfile(abs_path):
        raise ValueError(f"File not found: {abs_path}")
    reject_sensitive_path(abs_path)
    ext = Path(abs_path).suffix.lower()
    if ext not in extensions:
        raise ValueError(
            f"Unsupported {kind} type: {ext or '(no extension)'}. "
            f"Supported: {', '.join(sorted(extensions))}"
        )
    size_mb = os.path.getsize(abs_path) / (1024 * 1024)
    if size_mb > max_size_mb:
        raise ValueError(f"{kind.capitalize()} file too large: {size_mb:.1f}MB (max {max_size_mb}MB)")
    return abs_path

def validate_image_path(file_path: str) -> str:
    """Validate an image that will be read and sent to xAI. Returns absolute path."""
    return _validate_input_path(file_path, SUPPORTED_IMAGE_EXTENSIONS, MAX_IMAGE_SIZE_MB, "image")

def validate_video_path(file_path: str) -> str:
    """Validate a video that will be read and sent to xAI. Returns absolute path."""
    return _validate_input_path(file_path, SUPPORTED_VIDEO_EXTENSIONS, MAX_VIDEO_SIZE_MB, "video")

def resolve_save_path(save_path: str, overwrite: bool = False) -> str:
    """Resolve an output path, refusing to clobber an existing file by default."""
    abs_path = os.path.abspath(save_path)
    if os.path.isdir(abs_path):
        raise ValueError(f"save_path is a directory, not a file: {abs_path}")
    if os.path.exists(abs_path):
        if not overwrite:
            raise ValueError(
                f"Refusing to overwrite existing file: {abs_path}. "
                f"Pass overwrite=true to replace it, or choose a different save_path."
            )
        if not os.access(abs_path, os.W_OK):
            raise ValueError(f"Cannot write to {abs_path} (permission denied)")
    # Checked up front so a paid result is never generated only to fail on
    # save: the nearest existing ancestor must be a writable directory.
    parent = os.path.dirname(abs_path)
    while parent and not os.path.exists(parent):
        parent = os.path.dirname(parent)
    if parent and (not os.path.isdir(parent) or not os.access(parent, os.W_OK | os.X_OK)):
        raise ValueError(f"Cannot save to {abs_path}: {parent} is not a writable directory")
    return abs_path

def write_file_atomic(abs_path: str, data: bytes) -> str:
    """Write bytes via a temp file + rename so a failure never leaves a partial file."""
    parent = os.path.dirname(abs_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp_path = f"{abs_path}.{os.getpid()}.partial"
    try:
        with open(tmp_path, "wb") as f:
            f.write(data)
        os.replace(tmp_path, abs_path)
    except Exception:
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        raise
    return abs_path

def unique_output_path(directory: str, stem: str, extension: str) -> str:
    """directory/stem.ext, adding -2, -3... if taken.

    Auto-save names are timestamped to the second; without this, two results
    in the same second would collide and the no-overwrite guard would fail
    *after* the (already billed) generation.
    """
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, f"{stem}.{extension}")
    n = 2
    while os.path.exists(path):
        path = os.path.join(directory, f"{stem}-{n}.{extension}")
        n += 1
    return path

def get_auto_save_path(index: int = 0, extension: str = "jpg") -> str:
    """Generate an auto-save path with timestamp"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    suffix = f"_{index}" if index > 0 else ""
    return unique_output_path(OUTPUT_DIR, f"grok_{timestamp}{suffix}", extension)

def save_image(b64_data: str, save_path: str, overwrite: bool = False) -> str:
    """Decode base64 image data and save to disk. Returns the absolute path."""
    abs_path = resolve_save_path(save_path, overwrite)
    return write_file_atomic(abs_path, base64.b64decode(b64_data))

def planned_image_paths(save_path: Optional[str], n: int, overwrite: bool) -> List[Optional[str]]:
    """Explicit save paths for n images (base_0.ext, base_1.ext... when n > 1).

    Checked up front so a doomed save fails before any billable call. Returns
    None entries when auto-saving.
    """
    if not save_path:
        return [None] * n
    if n == 1:
        paths = [save_path]
    else:
        base, ext = os.path.splitext(save_path)
        paths = [f"{base}_{i}{ext}" for i in range(n)]
    for p in paths:
        resolve_save_path(p, overwrite)
    return paths

def save_generated_images(
    images: List[Dict[str, Any]], paths: List[Optional[str]], overwrite: bool
) -> List[str]:
    """Save each image to its planned path, or auto-save with the right extension."""
    saved = []
    for i, img in enumerate(images):
        path = paths[i] if i < len(paths) else None
        if not path:
            ext = MIME_EXTENSIONS.get(img.get("mime_type") or "", "jpg")
            path = get_auto_save_path(i, ext)
        saved.append(save_image(img["b64_json"], path, overwrite))
    return saved

def image_ref(value: str) -> Dict[str, str]:
    """{"url": ...} for an image given as a local path (sent as a data URI) or an http(s) URL."""
    value = str(value or "").strip()
    if not value:
        raise ValueError("image path/URL cannot be empty")
    if is_url(value):
        return {"url": value}
    abs_path = validate_image_path(value)
    mime = get_mime_type(abs_path)
    with open(abs_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("utf-8")
    return {"url": f"data:{mime};base64,{b64}"}

def _validate_image_options(
    model: str, quality: Optional[str], resolution: Optional[str], aspect_ratio: Optional[str]
):
    if quality:
        if quality not in IMAGE_QUALITIES:
            raise ValueError(f"quality must be one of: {', '.join(IMAGE_QUALITIES)}")
        if model in IMAGE_MODEL_INFO and model not in IMAGE_QUALITY_MODELS:
            raise ValueError(f"quality is only supported by {', '.join(sorted(IMAGE_QUALITY_MODELS))}")
    if resolution and resolution not in IMAGE_RESOLUTIONS:
        raise ValueError(f"resolution must be one of: {', '.join(IMAGE_RESOLUTIONS)}")
    if aspect_ratio and aspect_ratio not in IMAGE_ASPECT_RATIOS:
        raise ValueError(f"aspect_ratio must be one of: {', '.join(IMAGE_ASPECT_RATIOS)}")
    if model in RETIRED_MODELS:
        raise ValueError(f"'{model}' is {RETIRED_MODELS[model]}.")

def _parse_image_response(result: Dict[str, Any], prompt: str, label: str) -> Dict[str, Any]:
    images = []
    withheld = 0
    for item in result.get("data", []) or []:
        b64 = item.get("b64_json", "")
        if not b64:
            # Usually moderation. Keep the rest of a paid batch.
            withheld += 1
            continue
        images.append({
            "b64_json": b64,
            "revised_prompt": item.get("revised_prompt") or prompt,
            "mime_type": item.get("mime_type"),
        })
    if not images:
        reason = " (empty image data - likely blocked by moderation)" if withheld else ""
        raise RuntimeError(f"{label} returned no images{reason}.")
    return {"images": images, "withheld": withheld, "cost": format_cost(result.get("usage"))}

def call_grok_image_gen(
    prompt: str,
    n: int = 1,
    aspect_ratio: Optional[str] = None,
    model: str = DEFAULT_IMAGE_MODEL,
    resolution: Optional[str] = None,
    quality: Optional[str] = None,
) -> Dict[str, Any]:
    """Call xAI image generation. Returns {images: [{b64_json, revised_prompt, mime_type}], cost}."""
    _validate_image_options(model, quality, resolution, aspect_ratio)
    payload: Dict[str, Any] = {
        "model": model,
        "prompt": prompt,
        "n": n,
        "response_format": "b64_json",
    }
    if aspect_ratio:
        payload["aspect_ratio"] = aspect_ratio
    if resolution:
        payload["resolution"] = resolution
    if quality:
        payload["quality"] = quality

    response = request_with_retry(
        "POST", XAI_IMAGE_API_URL, json=payload, headers=_json_headers(), timeout=TIMEOUT_IMAGE,
    )
    if response.status_code != 200:
        raise _api_error("Image generation", response)
    return _parse_image_response(response.json(), prompt, "Image generation")

def call_grok_image_edit(
    prompt: str,
    sources: List[str],
    model: str = DEFAULT_IMAGE_MODEL,
    n: int = 1,
    aspect_ratio: Optional[str] = None,
    resolution: Optional[str] = None,
    quality: Optional[str] = None,
) -> Dict[str, Any]:
    """Call xAI image edit with 1-5 source images (local paths and/or URLs).

    Returns {images: [...], cost}.
    """
    if not sources:
        raise ValueError("Provide at least one source image")
    if len(sources) > MAX_EDIT_SOURCE_IMAGES:
        raise ValueError(f"At most {MAX_EDIT_SOURCE_IMAGES} source images per edit")
    if len(sources) > 1 and model in IMAGE_MODEL_INFO and model not in MULTI_IMAGE_EDIT_MODELS:
        raise ValueError(
            f"Multi-image editing needs {', '.join(sorted(MULTI_IMAGE_EDIT_MODELS))} "
            f"({model} accepts one source image)."
        )
    _validate_image_options(model, quality, resolution, aspect_ratio)

    refs = [image_ref(s) for s in sources]
    payload: Dict[str, Any] = {
        "model": model,
        "prompt": prompt,
        "n": n,
        "response_format": "b64_json",
    }
    if len(refs) == 1:
        payload["image"] = refs[0]
    else:
        payload["images"] = refs
    if aspect_ratio:
        payload["aspect_ratio"] = aspect_ratio
    if resolution:
        payload["resolution"] = resolution
    if quality:
        payload["quality"] = quality

    response = request_with_retry(
        "POST", XAI_IMAGE_EDIT_API_URL, json=payload, headers=_json_headers(), timeout=TIMEOUT_IMAGE,
    )
    if response.status_code != 200:
        raise _api_error("Image edit", response)
    return _parse_image_response(response.json(), prompt, "Image edit")

def call_grok_vision(
    images: List[str],
    prompt: str,
    model: Optional[str] = None,
    reasoning_effort: Optional[str] = None,
) -> str:
    """Analyze one or more images (local paths or URLs) via the Responses API."""
    urls = [image_ref(i)["url"] for i in images]
    resp = call_grok_responses(
        prompt, image_urls=urls, model=model, reasoning_effort=reasoning_effort,
    )
    return resp["text"]

# ---------------------------------------------------------------------------
# Video generation helpers
# ---------------------------------------------------------------------------

def get_video_save_path() -> str:
    """Generate an auto-save path for video with timestamp."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return unique_output_path(VIDEO_OUTPUT_DIR, f"grok_{timestamp}", "mp4")

def _submit_video_job(url: str, payload: Dict[str, Any], label: str) -> str:
    response = request_with_retry(
        "POST", url, json=payload, headers=_json_headers(), timeout=TIMEOUT_VIDEO,
    )
    if response.status_code != 200:
        raise _api_error(label, response)
    result = response.json()
    request_id = result.get("request_id")
    if not request_id:
        raise RuntimeError(f"{label} returned no request_id: {result}")
    return request_id

def video_generation_mode(
    image_path: Optional[str] = None,
    reference_images: Optional[List[str]] = None,
    reference_voices: Optional[List[str]] = None,
    last_frame: Optional[str] = None,
    keyframes: Optional[List[Dict[str, Any]]] = None,
) -> str:
    if reference_images or reference_voices or last_frame or keyframes:
        return "reference-to-video"
    return "image-to-video" if image_path else "text-to-video"

def call_grok_video_gen(
    prompt: Optional[str],
    duration: Optional[int] = None,
    aspect_ratio: Optional[str] = None,
    resolution: Optional[str] = None,
    image_path: Optional[str] = None,
    model: str = DEFAULT_VIDEO_MODEL,
    reference_images: Optional[List[str]] = None,
    reference_voices: Optional[List[str]] = None,
    last_frame: Optional[str] = None,
    keyframes: Optional[List[Dict[str, Any]]] = None,
    generate_audio: Optional[bool] = None,
) -> str:
    """Submit a video generation request to /v1/videos/generations.

    Modes: text-to-video, image-to-video (image_path = first frame), and
    reference-to-video (reference images, preset voices, last frame and/or
    keyframes). Images may be local paths or http(s) URLs. Returns request_id.

    The API silently ignores fields a model doesn't support, so the capability
    rules are enforced here rather than paying for a video that ignored them.
    """
    model = str(model or DEFAULT_VIDEO_MODEL).strip()
    if model in RETIRED_MODELS or model in TEXT_MODEL_INFO or model in IMAGE_MODEL_INFO:
        raise ValueError(f"'{model}' is not a video model. Choose one of: {', '.join(VIDEO_MODELS)}")
    known = model in VIDEO_MODEL_INFO
    reference_images = list(reference_images or [])
    reference_voices = list(reference_voices or [])
    keyframes = list(keyframes or [])
    mode = video_generation_mode(image_path, reference_images, reference_voices, last_frame, keyframes)
    effective_duration = duration if duration is not None else 8

    if duration is not None and not 1 <= int(duration) <= 15:
        raise ValueError("duration must be between 1 and 15 seconds")
    if aspect_ratio and aspect_ratio not in VIDEO_ASPECT_RATIOS:
        raise ValueError(f"aspect_ratio must be one of: {', '.join(VIDEO_ASPECT_RATIOS)}")
    if resolution and resolution not in VIDEO_RESOLUTIONS:
        raise ValueError(f"resolution must be one of: {', '.join(VIDEO_RESOLUTIONS)}")
    if not (prompt or "").strip():
        if mode == "text-to-video":
            raise ValueError("prompt is required for text-to-video")
        if reference_images or reference_voices:
            raise ValueError("prompt is required with reference images/voices (refer to them as <IMAGE_n> / <AUDIO_n>)")

    if known:
        if resolution == "1080p" and model in VIDEO_MAX_1080P_EXCLUDED:
            raise ValueError(f"{model} supports up to 720p; use grok-imagine-video-1.5 or -1.5-lite for 1080p.")
        if reference_images:
            limit = VIDEO_REFERENCE_IMAGE_LIMITS.get(model)
            if not limit:
                raise ValueError(f"{model} does not support reference images; use grok-imagine-video-1.5 (up to 14) or grok-imagine-video (up to 7).")
            if len(reference_images) > limit:
                raise ValueError(f"{model} accepts at most {limit} reference images.")
        pinned = {
            "reference_voices": reference_voices, "last_frame": last_frame, "keyframes": keyframes,
            # A first-frame pin alongside references is also 1.5-only.
            "image_path with reference images": image_path if reference_images else None,
        }
        used = [k for k, v in pinned.items() if v]
        if used and model not in VIDEO_PINNED_FRAME_MODELS:
            raise ValueError(f"{', '.join(used)} need grok-imagine-video-1.5 ({model} doesn't support them).")
        if mode == "reference-to-video":
            if resolution == "1080p":
                raise ValueError("Reference-to-video renders up to 720p; use resolution 480p or 720p.")
            max_d = VIDEO_REFERENCE_MAX_DURATION.get(model)
            if max_d and effective_duration > max_d:
                raise ValueError(f"Reference-to-video on {model} is limited to {max_d} seconds.")
    if len(reference_voices) > MAX_VIDEO_REFERENCE_VOICES:
        raise ValueError(f"At most {MAX_VIDEO_REFERENCE_VOICES} reference voices.")
    if len(keyframes) > MAX_VIDEO_KEYFRAMES:
        raise ValueError(f"At most {MAX_VIDEO_KEYFRAMES} keyframes.")

    payload: Dict[str, Any] = {"model": model}
    if (prompt or "").strip():
        payload["prompt"] = prompt
    if duration is not None:
        payload["duration"] = int(duration)
    if aspect_ratio:
        payload["aspect_ratio"] = aspect_ratio
    if resolution:
        payload["resolution"] = resolution
    if generate_audio is not None:
        payload["generate_audio"] = bool(generate_audio)
    if image_path:
        payload["image"] = image_ref(image_path)
    if last_frame:
        payload["last_frame"] = image_ref(last_frame)
    if reference_images:
        payload["reference_images"] = [image_ref(r) for r in reference_images]
    if reference_voices:
        payload["reference_audios"] = [{"voice_id": normalize_voice(v)} for v in reference_voices]
    if keyframes:
        frames = []
        slots = set()
        for kf in keyframes:
            if not isinstance(kf, dict) or not kf.get("image") or kf.get("timestamp_s") is None:
                raise ValueError("Each keyframe needs 'image' (path or URL) and 'timestamp_s'.")
            t = float(kf["timestamp_s"])
            if not 0 < t < effective_duration:
                raise ValueError(f"keyframe timestamp_s {t} must be strictly between 0 and the duration ({effective_duration}s).")
            slot = round(t * 3)  # anchors snap to a 1/3-second grid
            if slot in slots:
                raise ValueError("Keyframes must be at least 1/3 second apart.")
            slots.add(slot)
            frames.append({"image": image_ref(kf["image"]), "timestamp_s": t})
        payload["keyframes"] = sorted(frames, key=lambda f: f["timestamp_s"])

    return _submit_video_job(XAI_VIDEO_API_URL, payload, "Video generation")

def video_source_ref(
    video_url: Optional[str] = None,
    video_path: Optional[str] = None,
    file_id: Optional[str] = None,
) -> Dict[str, str]:
    """Video input object from exactly one of a local MP4, a URL, or a file_id."""
    sources = sum(1 for v in (video_url, video_path, file_id) if v)
    if sources != 1:
        raise ValueError("Provide exactly one of: video_path, video_url, file_id")
    if video_path:
        abs_video = validate_video_path(video_path)
        with open(abs_video, "rb") as f:
            vid_b64 = base64.b64encode(f.read()).decode("utf-8")
        return {"url": f"data:video/mp4;base64,{vid_b64}"}
    if video_url:
        return {"url": video_url}
    return {"file_id": file_id}  # type: ignore[dict-item]

def _require_edit_model(model: str, action: str) -> str:
    model = str(model or VIDEO_EDIT_MODEL).strip()
    if model in VIDEO_MODEL_INFO and model not in VIDEO_EDIT_MODELS:
        raise ValueError(
            f"{model} cannot {action} video; only {VIDEO_EDIT_MODEL} supports video {action}ing."
        )
    return model

def call_grok_video_edit(
    prompt: str,
    video_url: Optional[str] = None,
    video_path: Optional[str] = None,
    file_id: Optional[str] = None,
    model: str = VIDEO_EDIT_MODEL,
) -> str:
    """Submit a video edit to /v1/videos/edits (source MP4 up to 8.7 s, output <= 720p)."""
    model = _require_edit_model(model, "edit")
    payload = {"model": model, "prompt": prompt, "video": video_source_ref(video_url, video_path, file_id)}
    return _submit_video_job(XAI_VIDEO_EDIT_API_URL, payload, "Video edit")

def call_grok_video_extend(
    prompt: str,
    video_url: Optional[str] = None,
    video_path: Optional[str] = None,
    file_id: Optional[str] = None,
    duration: Optional[int] = None,
    model: str = VIDEO_EDIT_MODEL,
) -> str:
    """Submit a video extension to /v1/videos/extensions.

    `duration` is the length of the new segment only (2-10 s, default 6); the
    result is the source plus the extension. Source clips must be 2-15 s.
    """
    model = _require_edit_model(model, "extend")
    if duration is not None and not VIDEO_EXTEND_MIN <= int(duration) <= VIDEO_EXTEND_MAX:
        raise ValueError(f"duration must be between {VIDEO_EXTEND_MIN} and {VIDEO_EXTEND_MAX} seconds")
    payload: Dict[str, Any] = {
        "model": model, "prompt": prompt, "video": video_source_ref(video_url, video_path, file_id),
    }
    if duration is not None:
        payload["duration"] = int(duration)
    return _submit_video_job(XAI_VIDEO_EXTEND_API_URL, payload, "Video extension")

def poll_video_status(request_id: str, cancel_check: Optional[Any] = None) -> Dict[str, Any]:
    """Poll for video completion. Returns video result when done.

    The job is already running (and already billed) on xAI's side, so transient
    poll failures retry instead of abandoning it. Every error carries the
    request_id so an abandoned job can still be retrieved manually.
    """
    poll_url = XAI_VIDEO_STATUS_URL.format(request_id=request_id)
    start = time.time()
    consecutive_errors = 0
    max_consecutive_errors = 5

    def _sleep(seconds: float):
        """Sleep in slices so a cancellation is noticed promptly."""
        deadline = time.time() + seconds
        while time.time() < deadline:
            if cancel_check is not None and cancel_check():
                raise RequestCancelled(
                    f"Video job cancelled by client (request_id: {request_id})"
                )
            time.sleep(min(1.0, max(0.0, deadline - time.time())))

    while time.time() - start < VIDEO_POLL_TIMEOUT:
        if cancel_check is not None and cancel_check():
            raise RequestCancelled(
                f"Video job cancelled by client (request_id: {request_id})"
            )
        try:
            response = requests.get(
                poll_url,
                headers={"Authorization": f"Bearer {API_KEY}"},
                timeout=60,
            )
        except requests.RequestException as e:
            consecutive_errors += 1
            if consecutive_errors >= max_consecutive_errors:
                raise RuntimeError(
                    f"Video poll failed {consecutive_errors}x in a row ({e}). "
                    f"The job may still complete - request_id: {request_id}"
                )
            _sleep(VIDEO_POLL_INTERVAL * consecutive_errors)
            continue

        # Rate limits and server-side blips are transient: back off and retry
        # rather than abandoning a job the user has already paid for.
        if response.status_code == 429 or response.status_code >= 500:
            consecutive_errors += 1
            if consecutive_errors >= max_consecutive_errors:
                raise RuntimeError(
                    f"Video poll failed {consecutive_errors}x in a row "
                    f"(HTTP {response.status_code}). The job may still complete - "
                    f"request_id: {request_id}"
                )
            retry_after = response.headers.get("Retry-After")
            try:
                delay = int(retry_after) if retry_after else VIDEO_POLL_INTERVAL * consecutive_errors
            except ValueError:
                delay = VIDEO_POLL_INTERVAL * consecutive_errors
            if logger:
                logger.warning(
                    f"Video poll got HTTP {response.status_code}, retrying in {delay}s "
                    f"(request_id: {request_id})"
                )
            _sleep(delay)
            continue

        # The xAI API returns HTTP 202 (with {"status":"pending"}) while the job
        # is in flight, and HTTP 200 once it's done. Treat both as pollable.
        if response.status_code not in (200, 202):
            raise RuntimeError(
                f"Video poll failed (HTTP {response.status_code}): {response.text} "
                f"(request_id: {request_id})"
            )

        consecutive_errors = 0
        result = response.json()
        status = result.get("status", "")

        if status == "done":
            video = result.get("video") or {}
            if video.get("respect_moderation") is False or not video.get("url"):
                raise RuntimeError(
                    f"Video was generated but withheld by moderation (no download URL). "
                    f"Try rephrasing the prompt. request_id: {request_id}"
                )
            return result
        elif status in ("expired", "failed"):
            err = result.get("error") or {}
            detail = (
                f"{err.get('code', 'error')}: {err.get('message', '')}"
                if isinstance(err, dict) and err else str(result)
            )
            raise RuntimeError(f"Video job {status} - {detail} (request_id: {request_id})")
        elif status == "pending":
            if logger:
                elapsed = int(time.time() - start)
                progress = result.get("progress")
                progress_str = f", progress={progress}%" if progress is not None else ""
                logger.info(f"Video generation pending... ({elapsed}s elapsed{progress_str})")
            _sleep(VIDEO_POLL_INTERVAL)
        else:
            raise RuntimeError(
                f"Unexpected video status: {status} (request_id: {request_id})"
            )

    raise RuntimeError(
        f"Video generation timed out after {VIDEO_POLL_TIMEOUT}s. "
        f"The job may still complete - request_id: {request_id}"
    )

def download_video(url: str, save_path: str, overwrite: bool = False) -> str:
    """Download a video from a temporary URL and save to disk. Returns absolute path."""
    abs_path = resolve_save_path(save_path, overwrite)

    response = request_with_retry("GET", url, timeout=120)
    if response.status_code != 200:
        raise RuntimeError(f"Video download failed (HTTP {response.status_code})")

    return write_file_atomic(abs_path, response.content)

# ---------------------------------------------------------------------------
# Audio (TTS / STT) helpers
# ---------------------------------------------------------------------------

def get_audio_save_path(extension: str = "mp3") -> str:
    """Generate an auto-save path for audio with timestamp."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return unique_output_path(AUDIO_OUTPUT_DIR, f"grok_{timestamp}", extension)

def validate_audio_path(file_path: str) -> str:
    """Validate audio file exists, size, and extension. Returns resolved absolute path."""
    abs_path = os.path.realpath(file_path)
    if not os.path.isfile(abs_path):
        raise ValueError(f"File not found: {abs_path}")
    reject_sensitive_path(abs_path)
    size_mb = os.path.getsize(abs_path) / (1024 * 1024)
    if size_mb > MAX_AUDIO_SIZE_MB:
        raise ValueError(f"Audio file too large: {size_mb:.1f}MB (max {MAX_AUDIO_SIZE_MB}MB)")
    ext = Path(abs_path).suffix.lower()
    if ext not in SUPPORTED_AUDIO_EXTENSIONS:
        raise ValueError(
            f"Unsupported audio type: {ext}. Supported: {', '.join(sorted(SUPPORTED_AUDIO_EXTENSIONS))}"
        )
    return abs_path

def call_grok_tts(
    text: str,
    voice_id: str,
    language: str = "en",
    audio_format: Optional[str] = None,
    sample_rate: Optional[int] = None,
    bitrate: Optional[int] = None,
    speed: Optional[float] = None,
    text_normalization: Optional[bool] = None,
    replace: Optional[Dict[str, str]] = None,
    with_timestamps: bool = False,
) -> Dict[str, Any]:
    """Call xAI text-to-speech. Returns {audio: bytes, timestamps, duration}.

    audio_format / sample_rate / bitrate map into the API's nested
    output_format object; bitrate is given in kbps and converted to bps. The
    API returns raw audio, or a JSON envelope (base64 audio + per-character
    timings) when with_timestamps is set.
    """
    if audio_format and audio_format not in TTS_AUDIO_FORMATS:
        raise ValueError(f"audio_format must be one of: {', '.join(TTS_AUDIO_FORMATS)}")
    if sample_rate and int(sample_rate) not in TTS_SAMPLE_RATES:
        raise ValueError(f"sample_rate must be one of: {', '.join(map(str, TTS_SAMPLE_RATES))}")
    if bitrate:
        if int(bitrate) not in TTS_MP3_BITRATES:
            raise ValueError(f"bitrate must be one of: {', '.join(map(str, TTS_MP3_BITRATES))} (kbps)")
        if audio_format and audio_format != "mp3":
            raise ValueError("bitrate applies to mp3 only")
    if speed is not None and not TTS_SPEED_MIN <= float(speed) <= TTS_SPEED_MAX:
        raise ValueError(f"speed must be between {TTS_SPEED_MIN} and {TTS_SPEED_MAX}")
    if replace is not None:
        if not isinstance(replace, dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in replace.items()
        ):
            raise ValueError("replace must be an object mapping phrases to spoken substitutions")
        if len(replace) > TTS_MAX_REPLACEMENTS:
            raise ValueError(f"replace accepts at most {TTS_MAX_REPLACEMENTS} entries")

    payload: Dict[str, Any] = {
        "text": text,
        "voice_id": voice_id,
        "language": language or "en",
    }
    output_format: Dict[str, Any] = {}
    if audio_format:
        output_format["codec"] = audio_format
    if sample_rate:
        output_format["sample_rate"] = int(sample_rate)
    if bitrate:
        output_format["bit_rate"] = int(bitrate) * 1000  # kbps -> bps
    if output_format:
        output_format.setdefault("codec", "mp3")
        payload["output_format"] = output_format
    if speed is not None:
        payload["speed"] = float(speed)
    if text_normalization is not None:
        payload["text_normalization"] = bool(text_normalization)
    if replace:
        payload["replace"] = replace
    if with_timestamps:
        payload["with_timestamps"] = True

    response = request_with_retry(
        "POST", XAI_TTS_API_URL, json=payload, headers=_json_headers(), timeout=TIMEOUT_AUDIO,
    )
    if response.status_code != 200:
        raise _api_error("TTS request", response)

    content_type = (response.headers.get("Content-Type") or "").lower()
    if "application/json" in content_type:
        data = response.json()
        return {
            "audio": base64.b64decode(data.get("audio", "")),
            "timestamps": data.get("audio_timestamps"),
            "duration": data.get("duration"),
        }
    return {"audio": response.content, "timestamps": None, "duration": None}

def call_grok_stt(
    audio_path: Optional[str] = None,
    audio_url: Optional[str] = None,
    language: Optional[str] = None,
    format: Optional[bool] = None,
    diarize: Optional[bool] = None,
    multichannel: Optional[bool] = None,
    channels: Optional[int] = None,
    keyterm: Optional[List[str]] = None,
    filler_words: Optional[bool] = None,
    vad_threshold: Optional[float] = None,
    redact: Optional[List[str]] = None,
    show_redacted_text: Optional[bool] = None,
    audio_format: Optional[str] = None,
    sample_rate: Optional[int] = None,
) -> Dict[str, Any]:
    """Call xAI speech-to-text API (/v1/stt). Returns parsed JSON response.

    Provide exactly one of audio_path (local file, uploaded multipart) or
    audio_url (remote URL passed via the `url` form field). Raw audio
    (.pcm/.ulaw/.alaw) needs sample_rate; its audio_format is inferred.
    """
    if bool(audio_path) == bool(audio_url):
        raise ValueError("Provide exactly one of audio_path or audio_url")
    if format and not language:
        raise ValueError("format=true requires language to be set")
    if vad_threshold is not None and not 0.0 <= float(vad_threshold) <= 1.0:
        raise ValueError("vad_threshold must be between 0.0 and 1.0")
    if keyterm and len(keyterm) > 100:
        raise ValueError("At most 100 keyterms")
    if audio_path and not audio_format:
        audio_format = RAW_AUDIO_EXTENSIONS.get(Path(audio_path).suffix.lower())
    if audio_format and audio_format not in STT_AUDIO_FORMATS:
        raise ValueError(f"audio_format must be one of: {', '.join(STT_AUDIO_FORMATS)}")
    if audio_format in ("pcm", "mulaw", "alaw") and not sample_rate:
        raise ValueError(f"Raw {audio_format} audio needs sample_rate (e.g. 16000)")

    def flag(v: bool) -> str:
        return "true" if v else "false"

    data: Dict[str, Any] = {}
    if audio_url:
        data["url"] = audio_url
    if language:
        data["language"] = language
    if format is not None:
        data["format"] = flag(format)
    if diarize is not None:
        data["diarize"] = flag(diarize)
    if multichannel is not None:
        data["multichannel"] = flag(multichannel)
    if channels is not None:
        data["channels"] = str(channels)
    if filler_words is not None:
        data["filler_words"] = flag(filler_words)
    if vad_threshold is not None:
        data["vad_threshold"] = str(float(vad_threshold))
    if show_redacted_text is not None:
        data["show_redacted_text"] = flag(show_redacted_text)
    if audio_format:
        data["audio_format"] = audio_format
    if sample_rate:
        data["sample_rate"] = str(int(sample_rate))
    # multipart form: repeat the field for arrays
    files_list: List[Any] = []
    for term in keyterm or []:
        files_list.append(("keyterm", (None, term)))
    for kind in redact or []:
        files_list.append(("redact", (None, kind)))

    headers = {"Authorization": f"Bearer {API_KEY}"}

    if audio_path:
        abs_path = validate_audio_path(audio_path)
        filename = os.path.basename(abs_path)
        with open(abs_path, "rb") as f:
            # `file` must be the last multipart field.
            files_list.append(("file", (filename, f)))
            response = request_with_retry(
                "POST", XAI_STT_API_URL, files=files_list, data=data or None,
                headers=headers, timeout=TIMEOUT_AUDIO, rewind=lambda: f.seek(0),
            )
    else:
        # /v1/stt is multipart/form-data. Without a file part, requests would
        # send a urlencoded body, so pass every field as a multipart part.
        form = [(k, (None, v)) for k, v in data.items()] + files_list
        response = request_with_retry(
            "POST", XAI_STT_API_URL, files=form,
            headers=headers, timeout=TIMEOUT_AUDIO,
        )

    if response.status_code != 200:
        raise _api_error("STT request", response)
    return response.json()

def list_custom_voices() -> List[Dict[str, Any]]:
    """Custom (cloned) voices owned by this team."""
    voices: List[Dict[str, Any]] = []
    token = None
    for _ in range(10):  # 1000 voices per page; 10 pages is plenty
        params: Dict[str, Any] = {"limit": 1000}
        if token:
            params["pagination_token"] = token
        response = request_with_retry(
            "GET", XAI_CUSTOM_VOICES_URL, params=params,
            headers={"Authorization": f"Bearer {API_KEY}"}, timeout=30,
        )
        if response.status_code != 200:
            raise _api_error("Listing custom voices", response)
        data = response.json()
        voices.extend(data.get("voices", []))
        token = data.get("pagination_token")
        if not token:
            break
    return voices

def create_custom_voice(audio_path: str, fields: Dict[str, Any]) -> Dict[str, Any]:
    """Clone a voice from a reference clip (max 120 s). Returns the voice object."""
    abs_path = validate_audio_path(audio_path)
    checks = {
        "gender": CUSTOM_VOICE_GENDERS, "age": CUSTOM_VOICE_AGES,
        "use_case": CUSTOM_VOICE_USE_CASES, "tone": CUSTOM_VOICE_TONES,
    }
    for key, allowed in checks.items():
        if fields.get(key) and fields[key] not in allowed:
            raise ValueError(f"{key} must be one of: {', '.join(allowed)}")
    data = {k: str(v) for k, v in fields.items() if v not in (None, "")}
    with open(abs_path, "rb") as f:
        response = request_with_retry(
            "POST", XAI_CUSTOM_VOICES_URL,
            files=[("file", (os.path.basename(abs_path), f))], data=data or None,
            headers={"Authorization": f"Bearer {API_KEY}"},
            timeout=TIMEOUT_UPLOAD, rewind=lambda: f.seek(0),
        )
    if response.status_code not in (200, 201):
        raise _api_error("Creating custom voice", response)
    return response.json()

def delete_custom_voice(voice_id: str) -> None:
    voice_id = str(voice_id or "").strip().lower()
    if not is_custom_voice_id(voice_id):
        raise ValueError("voice_id must be a custom voice ID (8 lowercase letters/digits); built-in voices can't be deleted")
    response = request_with_retry(
        "DELETE", f"{XAI_CUSTOM_VOICES_URL}/{voice_id}",
        headers={"Authorization": f"Bearer {API_KEY}"}, timeout=30,
    )
    if response.status_code not in (200, 202, 204):
        raise _api_error("Deleting custom voice", response)

# ---------------------------------------------------------------------------
# Session tool handlers
# ---------------------------------------------------------------------------

def handle_chat(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """Handle multi-turn chat with session management (Responses API).

    History is kept locally (store=false) and re-sent each turn, including the
    model's encrypted reasoning so it keeps its train of thought. The session
    id doubles as prompt_cache_key so turns hit the same cache.
    """
    prune_expired_sessions()

    message = (arguments.get("message") or "").strip()
    if not message:
        return {"error": "message is required"}
    message = truncate_input(message, MAX_PROMPT_LENGTH, "message")

    session_id = arguments.get("session_id")
    new_session = False

    ignored_overrides = []
    if session_id:
        if session_id not in sessions:
            return {
                "error": f"Session '{session_id}' not found or expired. Start a new session by omitting session_id."
            }
        session = sessions[session_id]
        # These only apply when the session is created; say so rather than
        # silently dropping them.
        for key in ("model", "system_prompt"):
            if arguments.get(key):
                ignored_overrides.append(key)
    else:
        model = resolve_text_model(arguments.get("model"))
        # Validate before creating the session so a bad value leaves nothing behind.
        validate_reasoning_effort(model, arguments.get("reasoning_effort"))
        session_id = generate_session_id()
        session = {
            "model": model,
            "system_prompt": arguments.get("system_prompt") or None,
            "turns": [],
            "cache_key": f"grok-mcp-{uuid.uuid4().hex}",
            "created_at": time.time(),
            "last_active": time.time(),
        }
        sessions[session_id] = session
        new_session = True

    session["last_active"] = time.time()
    user_item = {"role": "user", "content": message}

    try:
        resp = call_responses(
            build_session_input(session) + [user_item],
            model=session["model"],
            reasoning_effort=arguments.get("reasoning_effort"),
            prompt_cache_key=session["cache_key"],
        )
    except Exception:
        # A brand-new session whose first turn failed is useless - drop it.
        if new_session:
            sessions.pop(session_id, None)
        raise

    session["turns"].append({"input": user_item, "output": resp["output"]})
    if new_session:
        # Only once the first turn succeeded, so a failed start can't evict
        # a live session.
        evict_sessions_over_limit()
    turns = len(session["turns"])

    result: Dict[str, Any] = {
        "response": resp["text"],
        "session_id": session_id,
        "model": resp.get("model") or session["model"],
        "turn": turns,
    }
    if ignored_overrides:
        result["warning"] = (
            f"Ignored {', '.join(ignored_overrides)}: these apply only when a session "
            f"is created. Omit session_id to start a new session with them."
        )
    if turns > MAX_SESSION_TURNS:
        result["context_window"] = f"Sending only the most recent {MAX_SESSION_TURNS} turns"
    return result

def handle_list_sessions() -> Dict[str, Any]:
    prune_expired_sessions()
    result = []
    for sid, s in sessions.items():
        result.append({
            "session_id": sid,
            "model": s["model"],
            "turns": len(s["turns"]),
            "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(s["created_at"])),
            "last_active": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(s["last_active"])),
        })
    return {"sessions": result}

def handle_end_session(arguments: Dict[str, Any]) -> Dict[str, Any]:
    session_id = arguments.get("session_id", "").strip()
    if not session_id:
        return {"error": "session_id is required"}
    if session_id not in sessions:
        return {"error": f"Session '{session_id}' not found"}
    del sessions[session_id]
    return {"ended": True, "session_id": session_id}

# ---------------------------------------------------------------------------
# MCP protocol handlers
# ---------------------------------------------------------------------------

def handle_initialize(request_id: Any) -> Dict[str, Any]:
    """Handle initialization"""
    logger.info("Handling initialize request")
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "result": {
            "protocolVersion": "2024-11-05",
            "capabilities": {
                "tools": {},
                "resources": {},
                "prompts": {}
            },
            "serverInfo": {
                "name": "grok-mcp",
                "version": __version__
            }
        }
    }

def _text_model_prop() -> Dict[str, Any]:
    return {
        "type": "string",
        "description": (
            f"Text model (default: the configured default, currently '{DEFAULT_MODEL}'). "
            f"Known: {', '.join(TEXT_MODELS)}. Newer model ids from xAI also work."
        ),
    }

REASONING_EFFORT_PROP = {
    "type": "string",
    "enum": REASONING_EFFORTS,
    "description": (
        "How hard the model thinks before answering; lower is faster and cheaper. "
        "grok-4.7/4.6: low|medium|high (default)|xhigh. grok-4.5: low|medium|high (default; xhigh is served as high). "
        "grok-4.3: none|low (default)|medium. grok-4.20-multi-agent: low/medium = 4 agents, "
        "high/xhigh = 16. Not supported by grok-4.20-0309-* models."
    ),
}

MAX_TURNS_PROP = {
    "type": "integer",
    "minimum": 1,
    "maximum": 20,
    "description": "Cap on agentic tool-calling rounds (limits search cost). Default: model decides.",
}

def _save_props(kind: str) -> Dict[str, Any]:
    return {
        "save_path": {
            "type": "string",
            "description": f"File path to save the {kind}. If not provided, auto-saves to the output directory with a timestamp.",
        },
        "overwrite": {
            "type": "boolean",
            "description": "Allow replacing an existing file at save_path (default: false - existing files are never overwritten).",
            "default": False,
        },
    }

def _video_source_props(verb: str) -> Dict[str, Any]:
    return {
        "video_path": {"type": "string", "description": f"Absolute path to a local source MP4 to {verb}. Sent inline as base64."},
        "video_url": {"type": "string", "description": "Public URL of a source MP4 (alternative to video_path)."},
        "file_id": {"type": "string", "description": "xAI file_id of an uploaded video (alternative to video_path / video_url)."},
    }

def build_tools() -> List[Dict[str, Any]]:
    """MCP tool definitions."""
    model_prop = _text_model_prop()
    return [
        {
            "name": "ask",
            "description": (
                "Ask Grok a question and get the response directly in Claude's context. Can optionally "
                "search the web and X, read uploaded files, query xAI Collections (RAG), or call remote MCP "
                "servers. Trigger: 'use grok', 'ask grok', or 'grok:' followed by a question."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "prompt": {"type": "string", "description": "The question or prompt for Grok", "maxLength": MAX_PROMPT_LENGTH},
                    "model": model_prop,
                    "reasoning_effort": REASONING_EFFORT_PROP,
                    "search": {"type": "boolean", "description": "Let Grok search the web (default: false)", "default": False},
                    "search_x": {"type": "boolean", "description": "Let Grok search X posts (default: false)", "default": False},
                    "file_ids": {
                        "type": "array", "items": {"type": "string"},
                        "description": "File IDs from previous upload_file calls to include as context",
                    },
                    "collection_ids": {
                        "type": "array", "items": {"type": "string"},
                        "description": "xAI Collection IDs to search (file_search / RAG over documents you've indexed in the xAI console).",
                    },
                    "mcp_servers": {
                        "type": "array",
                        "description": "Remote MCP servers Grok may call (Streamable HTTP or SSE).",
                        "items": {
                            "type": "object",
                            "properties": {
                                "server_url": {"type": "string", "description": "MCP server URL"},
                                "server_label": {"type": "string", "description": "Short label, used to prefix its tool names"},
                                "server_description": {"type": "string"},
                                "allowed_tools": {"type": "array", "items": {"type": "string"}, "description": "Only these tool names (default: all)"},
                                "authorization": {"type": "string", "description": "Token sent as the Authorization header"},
                                "headers": {"type": "object", "additionalProperties": {"type": "string"}},
                            },
                            "required": ["server_url", "server_label"],
                        },
                    },
                    "max_turns": MAX_TURNS_PROP,
                },
                "required": ["prompt"],
            },
        },
        {
            "name": "code_review",
            "description": "Have Grok review code and return feedback directly to Claude. Trigger: 'grok review', 'grok code review', or 'have grok review'.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "code": {"type": "string", "description": "The code to review", "maxLength": MAX_CODE_LENGTH},
                    "focus": {"type": "string", "description": "Specific focus area (security, performance, etc.)", "default": "general"},
                    "model": model_prop,
                    "reasoning_effort": REASONING_EFFORT_PROP,
                },
                "required": ["code"],
            },
        },
        {
            "name": "brainstorm",
            "description": "Brainstorm solutions with Grok, response visible to Claude. Trigger: 'grok brainstorm', 'brainstorm with grok', or 'grok ideas'.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "topic": {"type": "string", "description": "The topic to brainstorm about", "maxLength": MAX_PROMPT_LENGTH},
                    "context": {"type": "string", "description": "Additional context", "default": "", "maxLength": MAX_PROMPT_LENGTH},
                    "model": model_prop,
                    "reasoning_effort": REASONING_EFFORT_PROP,
                },
                "required": ["topic"],
            },
        },
        {
            "name": "search_web",
            "description": "Search the web using Grok with real-time results and citations. Grok autonomously searches, browses pages, and synthesizes answers. Trigger: 'grok search', 'grok web search', or 'search with grok'.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "The search query or question to research on the web", "maxLength": MAX_PROMPT_LENGTH},
                    "allowed_domains": {
                        "type": "array", "items": {"type": "string"}, "maxItems": 5,
                        "description": "Only search within these domains (max 5). Cannot be combined with excluded_domains.",
                    },
                    "excluded_domains": {
                        "type": "array", "items": {"type": "string"}, "maxItems": 5,
                        "description": "Exclude these domains from search (max 5). Cannot be combined with allowed_domains.",
                    },
                    "enable_image_understanding": {"type": "boolean", "description": "Let Grok look at images on the pages it visits (billed as image tokens)."},
                    "enable_image_search": {"type": "boolean", "description": "Include image search results that can be embedded in the answer."},
                    "model": model_prop,
                    "reasoning_effort": REASONING_EFFORT_PROP,
                    "max_turns": MAX_TURNS_PROP,
                },
                "required": ["query"],
            },
        },
        {
            "name": "search_x",
            "description": "Search X (Twitter) posts using Grok. Find posts, threads, and discussions from specific users or timeframes. Billed per post/profile fetched. Trigger: 'grok search x', 'grok twitter search', or 'search x with grok'.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "The search query or question about X/Twitter content", "maxLength": MAX_PROMPT_LENGTH},
                    "allowed_x_handles": {
                        "type": "array", "items": {"type": "string"}, "maxItems": 20,
                        "description": "Only search posts from these X handles (max 20, without @). Cannot be combined with excluded_x_handles.",
                    },
                    "excluded_x_handles": {
                        "type": "array", "items": {"type": "string"}, "maxItems": 20,
                        "description": "Exclude posts from these X handles (max 20).",
                    },
                    "from_date": {"type": "string", "description": "Start of the date range, inclusive (YYYY-MM-DD)"},
                    "to_date": {"type": "string", "description": "End of the date range, exclusive (YYYY-MM-DD). For one day, use the next day."},
                    "enable_image_understanding": {"type": "boolean", "description": "Let Grok look at images in posts."},
                    "enable_video_understanding": {"type": "boolean", "description": "Let Grok watch videos in posts."},
                    "model": model_prop,
                    "reasoning_effort": REASONING_EFFORT_PROP,
                    "max_turns": MAX_TURNS_PROP,
                },
                "required": ["query"],
            },
        },
        {
            "name": "run_code",
            "description": "Execute Python code in Grok's sandboxed environment with NumPy, Pandas, Matplotlib, SciPy. Useful for calculations, data analysis, and generating visualizations. Trigger: 'grok run code', 'grok execute', or 'grok calculate'.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "prompt": {"type": "string", "description": "Description of what to compute or analyze. Grok will write and execute Python code automatically.", "maxLength": MAX_PROMPT_LENGTH},
                    "model": model_prop,
                    "reasoning_effort": REASONING_EFFORT_PROP,
                },
                "required": ["prompt"],
            },
        },
        {
            "name": "upload_file",
            "description": "Upload a document for Grok to analyze. Supports: txt, md, py, js, csv, json, pdf, and more (max 48MB). Optionally ask a question about it immediately. Trigger: 'grok upload file', 'upload to grok'.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "file_path": {"type": "string", "description": "Absolute path to the file to upload"},
                    "query": {"type": "string", "description": "Optional question to ask about the file immediately after upload", "maxLength": MAX_PROMPT_LENGTH},
                    "model": model_prop,
                    "reasoning_effort": REASONING_EFFORT_PROP,
                },
                "required": ["file_path"],
            },
        },
        {
            "name": "generate_image",
            "description": "Generate images using Grok Imagine. Saves to disk and returns the paths. Trigger: 'grok generate image', 'grok image', or 'grok create image'.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "prompt": {"type": "string", "description": "Image generation prompt describing what to create", "maxLength": MAX_PROMPT_LENGTH},
                    "model": {
                        "type": "string", "enum": IMAGE_MODELS, "default": DEFAULT_IMAGE_MODEL,
                        "description": "grok-imagine-image ($0.02/img, default) or grok-imagine-image-2.0 (higher quality, supports `quality`; from $0.04/img).",
                    },
                    "n": {"type": "integer", "description": "Number of images to generate (1-10)", "default": 1, "minimum": 1, "maximum": 10},
                    "aspect_ratio": {"type": "string", "enum": IMAGE_ASPECT_RATIOS, "description": "Aspect ratio for the generated image"},
                    "resolution": {"type": "string", "enum": IMAGE_RESOLUTIONS, "description": "Image resolution: 1k (~1024px, default), 1.5k, or 2k (~2048px)"},
                    "quality": {
                        "type": "string", "enum": IMAGE_QUALITIES,
                        "description": "grok-imagine-image-2.0 only. low (cheapest), medium (finer detail, costs more), auto (default: low for generation). Billed at the quality served.",
                    },
                    **_save_props("image"),
                },
                "required": ["prompt"],
            },
        },
        {
            "name": "edit_image",
            "description": "Edit images with Grok Imagine: style transfer, natural-language edits, or combining up to 5 source images (multi-image editing needs grok-imagine-image-2.0). Trigger: 'grok edit image', 'grok modify image', or 'grok image edit'.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "prompt": {
                        "type": "string", "maxLength": MAX_PROMPT_LENGTH,
                        "description": "Natural language description of the desired edit (e.g. 'make it look like an oil painting', 'put the jacket from the second image on the person in the first').",
                    },
                    "image_path": {"type": "string", "description": "Source image: absolute path (JPEG/PNG/WebP) or https URL"},
                    "image_paths": {
                        "type": "array", "items": {"type": "string"}, "maxItems": MAX_EDIT_SOURCE_IMAGES,
                        "description": "Several source images (paths or URLs), in order; up to 5 in total with image_path. Output aspect ratio follows the first unless aspect_ratio is set.",
                    },
                    "model": {
                        "type": "string", "enum": IMAGE_MODELS, "default": DEFAULT_IMAGE_MODEL,
                        "description": "grok-imagine-image ($0.02/img, one source image) or grok-imagine-image-2.0 (multi-image, `quality`).",
                    },
                    "n": {"type": "integer", "description": "Number of variations (1-10)", "default": 1, "minimum": 1, "maximum": 10},
                    "aspect_ratio": {"type": "string", "enum": IMAGE_ASPECT_RATIOS, "description": "Override the output aspect ratio"},
                    "resolution": {"type": "string", "enum": IMAGE_RESOLUTIONS, "description": "Output resolution"},
                    "quality": {"type": "string", "enum": IMAGE_QUALITIES, "description": "grok-imagine-image-2.0 only (auto = medium for edits)."},
                    **_save_props("edited image"),
                },
                "required": ["prompt"],
            },
        },
        {
            "name": "generate_video",
            "description": (
                "Generate a video (with audio) using Grok Imagine. Modes: text-to-video; image-to-video "
                "(image_path is the first frame); reference-to-video (reference images for characters/"
                "products/places, preset voices for lip-synced speech, a pinned last frame, and mid-video "
                "keyframes - voices/last frame/keyframes need grok-imagine-video-1.5). Async: takes 1-5 "
                "minutes. To edit or extend an existing clip use edit_video / extend_video. "
                "Trigger: 'grok generate video', 'grok video', or 'grok create video'."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "prompt": {
                        "type": "string", "maxLength": MAX_PROMPT_LENGTH,
                        "description": "What happens in the video, incl. camera, lighting and sound. Required for text-to-video. Refer to reference images as <IMAGE_0>, <IMAGE_1>... (image_path, if given, is <IMAGE_0>) and to voices as <AUDIO_0>...",
                    },
                    "model": {
                        "type": "string", "enum": VIDEO_MODELS, "default": DEFAULT_VIDEO_MODEL,
                        "description": "grok-imagine-video-1.5-lite ($0.02/s, default, simple videos, 1080p upscaled); grok-imagine-video-1.5 ($0.08/s, native 1080p, references/voices/pinned frames); grok-imagine-video ($0.05/s, max 720p).",
                    },
                    "duration": {"type": "integer", "description": "Seconds (1-15, default 8). Reference-to-video on grok-imagine-video: max 10.", "minimum": 1, "maximum": 15},
                    "aspect_ratio": {"type": "string", "enum": VIDEO_ASPECT_RATIOS, "description": "Aspect ratio (default 16:9). Ignored for image-to-video, which matches the image."},
                    "resolution": {"type": "string", "enum": VIDEO_RESOLUTIONS, "description": "480p (default), 720p or 1080p (not on grok-imagine-video; reference-to-video max 720p)."},
                    "image_path": {"type": "string", "description": "First frame: local image path or https URL (image-to-video)."},
                    "last_frame_path": {"type": "string", "description": "grok-imagine-video-1.5: pin the last frame (path or URL). Same image as image_path makes a loop."},
                    "keyframes": {
                        "type": "array", "maxItems": MAX_VIDEO_KEYFRAMES,
                        "description": "grok-imagine-video-1.5: up to 4 mid-video frames, each {image, timestamp_s} with 0 < timestamp_s < duration, at least 1/3 s apart.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "image": {"type": "string", "description": "Image path or URL"},
                                "timestamp_s": {"type": "number", "description": "When the frame appears, in seconds"},
                            },
                            "required": ["image", "timestamp_s"],
                        },
                    },
                    "reference_image_paths": {
                        "type": "array", "items": {"type": "string"}, "maxItems": 14,
                        "description": "Reference images (paths or URLs) for people/objects/places without fixing the first frame: up to 14 on grok-imagine-video-1.5, 7 on grok-imagine-video; not on -lite.",
                    },
                    "reference_voices": {
                        "type": "array", "items": {"type": "string"}, "maxItems": MAX_VIDEO_REFERENCE_VOICES,
                        "description": "grok-imagine-video-1.5: up to 3 preset TTS voice ids (e.g. 'eve', 'leo') for lip-synced speakers; tag them in the prompt as <AUDIO_0>...",
                    },
                    "generate_audio": {"type": "boolean", "description": "Set false for a silent video (default: audio on)."},
                    **_save_props("video"),
                },
            },
        },
        {
            "name": "edit_video",
            "description": "Edit an existing video with a natural-language instruction (grok-imagine-video, $0.05/s). Source: MP4 (H.264/H.265/AV1) up to 8.7 s; output keeps its duration, max 720p. Provide exactly one of video_path, video_url, or file_id. Trigger: 'grok edit video' or 'grok modify video'.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "prompt": {
                        "type": "string", "maxLength": MAX_PROMPT_LENGTH,
                        "description": "Edit instructions; say what must stay the same (e.g. 'give the woman a silver necklace, keep everything else unchanged').",
                    },
                    **_video_source_props("edit"),
                    "model": {"type": "string", "enum": VIDEO_EDIT_MODELS, "default": VIDEO_EDIT_MODEL, "description": "Only grok-imagine-video supports editing."},
                    **_save_props("edited video"),
                },
                "required": ["prompt"],
            },
        },
        {
            "name": "extend_video",
            "description": "Continue an existing video: Grok generates what happens next and returns the original plus the new segment (grok-imagine-video, $0.05/s, max 720p). Source MP4 must be 2-15 s. Provide exactly one of video_path, video_url, or file_id. Trigger: 'grok extend video' or 'grok continue video'.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "prompt": {"type": "string", "maxLength": MAX_PROMPT_LENGTH, "description": "What should happen next (e.g. 'the camera slowly zooms out to reveal the city skyline')."},
                    **_video_source_props("extend"),
                    "duration": {"type": "integer", "minimum": VIDEO_EXTEND_MIN, "maximum": VIDEO_EXTEND_MAX, "description": "Length of the NEW segment only, 2-10 s (default 6)."},
                    **_save_props("extended video"),
                },
                "required": ["prompt"],
            },
        },
        {
            "name": "analyze_image",
            "description": "Analyze one or more images with Grok vision (any Grok 4.x text model). Trigger: 'grok analyze image', 'grok describe image', or 'grok vision'.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "image_path": {"type": "string", "description": "Image to analyze: absolute path (JPEG/PNG/WebP) or https URL"},
                    "image_paths": {"type": "array", "items": {"type": "string"}, "maxItems": 10, "description": "Several images (paths or URLs) to analyze or compare together"},
                    "prompt": {"type": "string", "description": "Question or instruction about the image(s)", "default": "Describe this image in detail", "maxLength": MAX_PROMPT_LENGTH},
                    "model": model_prop,
                    "reasoning_effort": REASONING_EFFORT_PROP,
                },
            },
        },
        {
            "name": "text_to_speech",
            "description": (
                "Convert text to natural-sounding speech with Grok TTS (28 built-in multilingual voices or your "
                "cloned voices). Supports expressive tags inline: [pause] [long-pause] [laugh] [chuckle] [giggle] "
                "[sigh] [breath] [cry] [hum-tune] ..., and wrapping tags <whisper>...</whisper>, <soft>, <loud>, "
                "<slow>, <fast>, <higher-pitch>, <lower-pitch>, <emphasis>, <singing>, <sing-song>, "
                "<build-intensity>, <decrease-intensity>. Saves audio to disk. $15 per 1M characters. "
                "Trigger: 'grok speak', 'grok text to speech', 'grok tts', or 'grok say'."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "The text to speak (up to 60,000 characters), optionally with speech tags.", "maxLength": MAX_TTS_TEXT_LENGTH},
                    "voice": {
                        "type": "string",
                        "description": f"Voice id (default: '{DEFAULT_VOICE}'). Built-in: {', '.join(sorted(BUILTIN_VOICES_FALLBACK))}; or a custom voice ID from list_voices.",
                    },
                    "language": {"type": "string", "default": "en", "description": f"BCP-47 code or 'auto' (default 'en'). Supported: {', '.join(TTS_LANGUAGES)}."},
                    "speed": {"type": "number", "minimum": TTS_SPEED_MIN, "maximum": TTS_SPEED_MAX, "description": "Speech speed multiplier, 0.7-1.5 (default 1.0)."},
                    "text_normalization": {"type": "boolean", "description": "Normalize numbers, abbreviations and symbols into spoken form before synthesis."},
                    "replace": {
                        "type": "object", "additionalProperties": {"type": "string"},
                        "description": "Pronunciation fixes: phrase -> respelling or IPA between slashes, e.g. {\"nginx\": \"/ˈɛndʒɪn ˈɛks/\"}. Up to 200 entries; not billed.",
                    },
                    "with_timestamps": {"type": "boolean", "description": "Also save per-character timings to <audio file>.timestamps.json (for captions/lip-sync)."},
                    "audio_format": {"type": "string", "enum": TTS_AUDIO_FORMATS, "description": "Output codec (default: mp3)."},
                    "sample_rate": {"type": "integer", "enum": TTS_SAMPLE_RATES, "description": "Sample rate in Hz (default: 24000)."},
                    "bitrate": {"type": "integer", "enum": TTS_MP3_BITRATES, "description": "MP3 bitrate in kbps (default: 128). MP3 only."},
                    **_save_props("audio"),
                },
                "required": ["text"],
            },
        },
        {
            "name": "speech_to_text",
            "description": (
                "Transcribe audio with Grok STT (/v1/stt, grok-voice-transcribe-2.0, 38+ languages). Supports "
                "MP3, WAV, FLAC, M4A, OGG, Opus, AAC, WebM, MP4, MKV, AVI, MOV and raw PCM/mu-law/A-law (max 500MB), "
                "with speaker diarization, multichannel, keyterm boosting, and PII/PCI/PHI redaction. "
                "Provide exactly one of audio_path or audio_url. "
                "Trigger: 'grok transcribe', 'grok speech to text', 'grok stt', or 'grok listen'."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "audio_path": {"type": "string", "description": "Absolute path to a local audio/video file to transcribe."},
                    "audio_url": {"type": "string", "description": "Public URL of the audio to transcribe (alternative to audio_path)."},
                    "language": {"type": "string", "description": "Language code (e.g. 'en', 'es'). Biases recognition; auto-detected if omitted. Required for format."},
                    "format": {"type": "boolean", "description": "Write numbers, currencies and units in written form (needs language). Default: false."},
                    "diarize": {"type": "boolean", "description": "Label each word with a speaker index. Default: false."},
                    "multichannel": {"type": "boolean", "description": "Transcribe each audio channel separately. Default: false."},
                    "channels": {"type": "integer", "minimum": 2, "maximum": 8, "description": "Channel count, only needed for multichannel raw audio."},
                    "keyterm": {"type": "array", "items": {"type": "string"}, "maxItems": 100, "description": "Up to 100 terms (max 50 chars each) to boost: names, jargon, products."},
                    "filler_words": {"type": "boolean", "description": "Keep filler words ('um', 'uh'). Default: false."},
                    "vad_threshold": {"type": "number", "minimum": 0, "maximum": 1, "description": "Voice-activity gate 0.0-1.0 (default 0.5). Lower catches quiet/noisy speech; 0 disables."},
                    "redact": {"type": "array", "items": {"type": "string"}, "description": f"Sensitive data to replace with tags like [NAME_1]: {STT_REDACT_TYPES}."},
                    "show_redacted_text": {"type": "boolean", "description": "With redact: include the original words on each redacted word."},
                    "audio_format": {"type": "string", "enum": STT_AUDIO_FORMATS, "description": "Only for raw/headerless audio (pcm, mulaw, alaw); inferred from .pcm/.ulaw/.alaw."},
                    "sample_rate": {"type": "integer", "enum": TTS_SAMPLE_RATES, "description": "Required for raw audio."},
                },
            },
        },
        {
            "name": "list_voices",
            "description": "List Grok TTS voices: the built-in roster plus custom voices cloned on this xAI account. Trigger: 'grok voices', 'list grok voices'.",
            "inputSchema": {"type": "object", "properties": {}},
        },
        {
            "name": "create_voice",
            "description": (
                "Clone a custom TTS voice from a reference recording (max 120 s; WAV, MP3, FLAC, OGG, Opus, M4A, "
                "AAC, MKV, MP4). Returns an 8-character voice ID usable with text_to_speech. Only clone voices you "
                "have the speaker's permission to use. API cloning requires an xAI Enterprise plan (otherwise use the "
                "xAI console, up to 30 voices free); US only, excluding Illinois. Trigger: 'grok clone voice', 'grok create voice'."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "audio_path": {"type": "string", "description": "Absolute path to the reference recording."},
                    "name": {"type": "string", "description": "Display name"},
                    "description": {"type": "string", "description": "Free-text description"},
                    "gender": {"type": "string", "enum": CUSTOM_VOICE_GENDERS},
                    "accent": {"type": "string", "description": "e.g. British, American"},
                    "age": {"type": "string", "enum": CUSTOM_VOICE_AGES},
                    "language": {"type": "string", "description": "e.g. en, en-US, zh-CN"},
                    "use_case": {"type": "string", "enum": CUSTOM_VOICE_USE_CASES},
                    "tone": {"type": "string", "enum": CUSTOM_VOICE_TONES},
                },
                "required": ["audio_path"],
            },
        },
        {
            "name": "delete_voice",
            "description": "Permanently delete a custom (cloned) voice from this xAI account. Built-in voices can't be deleted. Trigger: 'grok delete voice'.",
            "inputSchema": {
                "type": "object",
                "properties": {"voice_id": {"type": "string", "description": "8-character custom voice ID (see list_voices)"}},
                "required": ["voice_id"],
            },
        },
        {
            "name": "chat",
            "description": (
                "Multi-turn conversation with Grok. Omit session_id to start a new conversation; "
                "provide session_id to continue an existing one. Grok remembers the conversation "
                "(including its reasoning) within a session; sessions expire after 30 idle minutes. "
                "Trigger: 'grok chat', 'chat with grok', or 'start a conversation with grok'."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "message": {"type": "string", "description": "The message to send", "maxLength": MAX_PROMPT_LENGTH},
                    "session_id": {"type": "string", "description": "Session ID to continue (omit to start new session)"},
                    "model": {**model_prop, "description": model_prop["description"] + " First message only."},
                    "system_prompt": {"type": "string", "description": "System prompt (first message only)"},
                    "reasoning_effort": REASONING_EFFORT_PROP,
                },
                "required": ["message"],
            },
        },
        {
            "name": "list_sessions",
            "description": "List active Grok chat sessions. Trigger: 'grok sessions', 'list grok sessions'.",
            "inputSchema": {"type": "object", "properties": {}},
        },
        {
            "name": "end_session",
            "description": "End and clean up a Grok chat session. Trigger: 'end grok session', 'grok end session'.",
            "inputSchema": {
                "type": "object",
                "properties": {"session_id": {"type": "string", "description": "The session ID to end"}},
                "required": ["session_id"],
            },
        },
    ]

def handle_tools_list(request_id: Any) -> Dict[str, Any]:
    """List available tools"""
    if GROK_AVAILABLE:
        tools = build_tools()
    else:
        tools = [
            {
                "name": "server_info",
                "description": "Get server status and error information",
                "inputSchema": {"type": "object", "properties": {}},
            }
        ]
    return {"jsonrpc": "2.0", "id": request_id, "result": {"tools": tools}}

def _text_content(request_id: Any, text: str) -> Dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": {"content": [{"type": "text", "text": text}]}}

def _required_str(arguments: Dict[str, Any], key: str, max_length: int = MAX_PROMPT_LENGTH) -> str:
    value = truncate_input(str(arguments.get(key) or ""), max_length, key)
    if not value.strip():
        raise ValueError(f"{key} cannot be empty")
    return value

def _collect(arguments: Dict[str, Any], single: str, plural: str) -> List[str]:
    """Merge a single-value arg and a list arg into one list of non-empty strings."""
    values: List[str] = []
    if arguments.get(single):
        values.append(str(arguments[single]).strip())
    for v in arguments.get(plural) or []:
        if str(v).strip():
            values.append(str(v).strip())
    return values

def _with_citations(resp: Dict[str, Any]) -> str:
    return resp["text"] + format_citations(resp.get("citations", []))

def _mcp_tool_specs(servers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    specs = []
    allowed_keys = ("server_url", "server_label", "server_description", "allowed_tools", "authorization", "headers")
    for s in servers or []:
        if not isinstance(s, dict) or not s.get("server_url") or not s.get("server_label"):
            raise ValueError("Each mcp_servers entry needs server_url and server_label")
        if not is_url(s["server_url"]):
            raise ValueError(f"mcp server_url must be an http(s) URL: {s['server_url']}")
        specs.append(build_tool_spec("mcp", **{k: s.get(k) for k in allowed_keys if s.get(k)}))
    return specs

def _finish_video_job(
    request_id: Any, vid_request_id: str, save_path: Optional[str], overwrite: bool, lines: List[str]
) -> Dict[str, Any]:
    """Poll a submitted video job, download it, and build the tool result."""
    video_result = poll_video_status(
        vid_request_id, cancel_check=lambda: check_for_cancellation(request_id),
    )
    video_data = video_result.get("video", {}) or {}
    try:
        abs_path = download_video(video_data["url"], save_path or get_video_save_path(), overwrite)
    except Exception as e:
        # The job is done and paid for: keep everything needed to recover it.
        raise RuntimeError(
            f"Video is ready but could not be saved ({e}). Download it from {video_data['url']} "
            f"(temporary URL) or poll GET /v1/videos/{vid_request_id}. request_id: {vid_request_id}"
        )
    out = [f"Video saved to: {abs_path}"] + lines
    out.append(f"Duration: {video_data.get('duration', 'unknown')}s")
    if video_result.get("model"):
        out.append(f"Model: {video_result['model']}")
    cost = format_cost(video_result.get("usage"))
    if cost:
        out.append(f"Cost: {cost}")
    out.append(f"Request ID: {vid_request_id}")
    return _text_content(request_id, "\n".join(out))

def handle_tool_call(request_id: Any, params: Dict[str, Any]) -> Dict[str, Any]:
    """Handle tool execution"""
    tool_name = params.get("name")
    arguments = params.get("arguments", {}) or {}

    logger.info(f"Handling tool call: {tool_name}")

    try:
        if tool_name == "server_info":
            if GROK_AVAILABLE:
                return _text_content(request_id, f"Server v{__version__} - Grok connected and ready! Model: {DEFAULT_MODEL}")
            return _text_content(request_id, f"Server v{__version__} - Grok error: {GROK_ERROR}")

        session_tools = {"list_sessions", "end_session"}
        if not GROK_AVAILABLE and tool_name not in session_tools:
            return _text_content(request_id, f"GROK RESPONSE:\n\nGrok not available: {GROK_ERROR}")

        model = arguments.get("model")
        effort = arguments.get("reasoning_effort")
        result = ""

        if tool_name == "ask":
            prompt = _required_str(arguments, "prompt")
            tools = []
            if arguments.get("search"):
                tools.append(build_tool_spec("web_search"))
            if arguments.get("search_x"):
                tools.append(build_tool_spec("x_search"))
            if arguments.get("collection_ids"):
                tools.append(build_tool_spec("file_search", vector_store_ids=list(arguments["collection_ids"])))
            tools.extend(_mcp_tool_specs(arguments.get("mcp_servers") or []))
            resp = call_grok_responses(
                prompt,
                tools=tools or None,
                file_ids=arguments.get("file_ids"),
                timeout=TIMEOUT_TOOLS if tools else TIMEOUT_DEFAULT,
                model=model,
                reasoning_effort=effort,
                max_turns=arguments.get("max_turns"),
            )
            result = _with_citations(resp)

        elif tool_name == "code_review":
            code = _required_str(arguments, "code", MAX_CODE_LENGTH)
            focus = str(arguments.get("focus") or "general")
            # Sanitize focus to prevent prompt injection
            focus = focus[:50].replace("\n", " ").strip() or "general"
            prompt = f"""Please review this code with a focus on {focus}:

```
{code}
```

Provide specific, actionable feedback on:
1. Potential issues or bugs
2. Security concerns
3. Performance optimizations
4. Best practices
5. Code clarity and maintainability"""
            resp = call_grok_responses(
                prompt, system_prompt="You are an expert code reviewer.",
                model=model, reasoning_effort=effort,
            )
            result = resp["text"]

        elif tool_name == "brainstorm":
            topic = _required_str(arguments, "topic")
            context = truncate_input(str(arguments.get("context") or ""), MAX_PROMPT_LENGTH, "context")
            prompt = f"Let's brainstorm about: {topic}"
            if context:
                prompt += f"\n\nContext: {context}"
            prompt += "\n\nProvide creative ideas, alternatives, and considerations."
            resp = call_grok_responses(
                prompt, system_prompt="You are a creative problem solver and brainstorming partner.",
                model=model, reasoning_effort=effort,
            )
            result = resp["text"]

        elif tool_name == "search_web":
            query = _required_str(arguments, "query")
            allowed = arguments.get("allowed_domains")
            excluded = arguments.get("excluded_domains")
            if allowed and excluded:
                raise ValueError("Cannot use both allowed_domains and excluded_domains")
            # web_search takes domain filters nested under `filters`
            # (unlike x_search, whose handle/date fields are top-level).
            filters = {}
            if allowed:
                filters["allowed_domains"] = allowed[:5]
            if excluded:
                filters["excluded_domains"] = excluded[:5]
            spec = build_tool_spec(
                "web_search",
                filters=filters or None,
                enable_image_understanding=arguments.get("enable_image_understanding") or None,
                enable_image_search=arguments.get("enable_image_search") or None,
            )
            resp = call_grok_responses(
                query, tools=[spec], timeout=TIMEOUT_TOOLS, model=model,
                reasoning_effort=effort, max_turns=arguments.get("max_turns"),
            )
            result = _with_citations(resp)

        elif tool_name == "search_x":
            query = _required_str(arguments, "query")
            allowed_handles = arguments.get("allowed_x_handles")
            excluded_handles = arguments.get("excluded_x_handles")
            if allowed_handles and excluded_handles:
                raise ValueError("Cannot use both allowed_x_handles and excluded_x_handles")
            tool_kwargs: Dict[str, Any] = {}
            if allowed_handles:
                tool_kwargs["allowed_x_handles"] = [h.lstrip("@") for h in allowed_handles[:20]]
            if excluded_handles:
                tool_kwargs["excluded_x_handles"] = [h.lstrip("@") for h in excluded_handles[:20]]
            for key in ("from_date", "to_date"):
                if arguments.get(key):
                    tool_kwargs[key] = arguments[key]
            for key in ("enable_image_understanding", "enable_video_understanding"):
                if arguments.get(key):
                    tool_kwargs[key] = True
            resp = call_grok_responses(
                query, tools=[build_tool_spec("x_search", **tool_kwargs)], timeout=TIMEOUT_TOOLS,
                model=model, reasoning_effort=effort, max_turns=arguments.get("max_turns"),
            )
            result = _with_citations(resp)

        elif tool_name == "run_code":
            prompt = _required_str(arguments, "prompt")
            resp = call_grok_responses(
                prompt, tools=[build_tool_spec("code_interpreter")], timeout=TIMEOUT_TOOLS,
                model=model, reasoning_effort=effort,
            )
            result = resp["text"]

        elif tool_name == "upload_file":
            file_path = _required_str(arguments, "file_path")
            upload_result = upload_file_to_xai(file_path)
            file_id = upload_result["file_id"]
            filename = upload_result["filename"]
            query = str(arguments.get("query") or "")
            if query.strip():
                query = truncate_input(query, MAX_PROMPT_LENGTH, "query")
                resp = call_grok_responses(query, file_ids=[file_id], model=model, reasoning_effort=effort)
                result = f"File '{filename}' uploaded (ID: {file_id}).\n\n{resp['text']}"
            else:
                result = (
                    f"File '{filename}' uploaded successfully.\nFile ID: {file_id}\n\n"
                    f"Use this file_id with the 'ask' tool's file_ids parameter to ask questions about it."
                )

        elif tool_name in ("generate_image", "edit_image"):
            prompt = _required_str(arguments, "prompt")
            n = min(max(int(arguments.get("n") or 1), 1), 10)
            image_model = arguments.get("model") or DEFAULT_IMAGE_MODEL
            overwrite = bool(arguments.get("overwrite", False))
            # Fail before spending on generation if a target exists.
            paths = planned_image_paths(arguments.get("save_path"), n, overwrite)
            options = dict(
                aspect_ratio=arguments.get("aspect_ratio"),
                resolution=arguments.get("resolution"),
                quality=arguments.get("quality"),
            )
            if tool_name == "generate_image":
                gen = call_grok_image_gen(prompt, n, model=image_model, **options)
                label = "Image"
            else:
                sources = _collect(arguments, "image_path", "image_paths")
                if not sources:
                    raise ValueError("Provide image_path or image_paths")
                gen = call_grok_image_edit(prompt, sources, model=image_model, n=n, **options)
                label = "Edited image"
            saved = save_generated_images(gen["images"], paths, overwrite)
            lines = []
            for i, (path, img) in enumerate(zip(saved, gen["images"])):
                prefix = f"{label} {i + 1}" if len(saved) > 1 else label
                lines.append(f"{prefix} saved to: {path}")
                if img.get("revised_prompt") and img["revised_prompt"] != prompt:
                    lines.append(f"Revised prompt: {img['revised_prompt']}")
            if gen.get("withheld"):
                lines.append(f"{gen['withheld']} image(s) came back empty (likely moderation) and were skipped.")
            lines.append(f"Model: {image_model}")
            if gen.get("cost"):
                lines.append(f"Cost: {gen['cost']}")
            return _text_content(request_id, "\n".join(lines))

        elif tool_name == "generate_video":
            prompt = truncate_input(str(arguments.get("prompt") or ""), MAX_PROMPT_LENGTH, "prompt")
            save_path = arguments.get("save_path")
            overwrite = bool(arguments.get("overwrite", False))
            if save_path:
                resolve_save_path(save_path, overwrite)
            video_args = dict(
                image_path=arguments.get("image_path"),
                reference_images=arguments.get("reference_image_paths"),
                reference_voices=arguments.get("reference_voices"),
                last_frame=arguments.get("last_frame_path"),
                keyframes=arguments.get("keyframes"),
            )
            duration = arguments.get("duration")
            vid_request_id = call_grok_video_gen(
                prompt,
                duration=int(duration) if duration is not None else None,
                aspect_ratio=arguments.get("aspect_ratio"),
                resolution=arguments.get("resolution"),
                model=arguments.get("model") or DEFAULT_VIDEO_MODEL,
                generate_audio=arguments.get("generate_audio"),
                **video_args,
            )
            logger.info(f"Video generation submitted: {vid_request_id}")
            return _finish_video_job(
                request_id, vid_request_id, save_path, overwrite,
                [f"Mode: {video_generation_mode(**video_args)}"],
            )

        elif tool_name in ("edit_video", "extend_video"):
            prompt = _required_str(arguments, "prompt")
            save_path = arguments.get("save_path")
            overwrite = bool(arguments.get("overwrite", False))
            if save_path:
                resolve_save_path(save_path, overwrite)
            source = dict(
                video_url=arguments.get("video_url"),
                video_path=arguments.get("video_path"),
                file_id=arguments.get("file_id"),
            )
            if tool_name == "edit_video":
                vid_request_id = call_grok_video_edit(
                    prompt, model=arguments.get("model") or VIDEO_EDIT_MODEL, **source
                )
                mode = "edit"
            else:
                duration = arguments.get("duration")
                vid_request_id = call_grok_video_extend(
                    prompt, duration=int(duration) if duration is not None else None, **source
                )
                mode = "extension"
            logger.info(f"Video {mode} submitted: {vid_request_id}")
            source_label = next(k for k, v in source.items() if v)
            return _finish_video_job(
                request_id, vid_request_id, save_path, overwrite,
                [f"Mode: {mode}", f"Source: {source_label}"],
            )

        elif tool_name == "analyze_image":
            images = _collect(arguments, "image_path", "image_paths")
            if not images:
                raise ValueError("Provide image_path or image_paths")
            prompt = truncate_input(
                str(arguments.get("prompt") or "Describe this image in detail"), MAX_PROMPT_LENGTH, "prompt"
            )
            result = call_grok_vision(images, prompt, model=model, reasoning_effort=effort)

        elif tool_name == "text_to_speech":
            text = _required_str(arguments, "text", MAX_TTS_TEXT_LENGTH)
            voice = normalize_voice(arguments.get("voice") or DEFAULT_VOICE)
            language = arguments.get("language") or "en"
            audio_format = arguments.get("audio_format")
            with_timestamps = bool(arguments.get("with_timestamps"))

            extension = TTS_FORMAT_EXTENSIONS.get(audio_format or "mp3", "mp3")
            save_path = arguments.get("save_path") or get_audio_save_path(extension)
            overwrite = bool(arguments.get("overwrite", False))
            abs_path = resolve_save_path(save_path, overwrite)
            ts_path = resolve_save_path(abs_path + ".timestamps.json", overwrite) if with_timestamps else None

            tts = call_grok_tts(
                text, voice, language,
                audio_format=audio_format,
                sample_rate=arguments.get("sample_rate"),
                bitrate=arguments.get("bitrate"),
                speed=arguments.get("speed"),
                text_normalization=arguments.get("text_normalization"),
                replace=arguments.get("replace"),
                with_timestamps=with_timestamps,
            )
            write_file_atomic(abs_path, tts["audio"])
            lines = [
                f"Audio saved to: {abs_path}",
                f"Voice: {voice} ({get_builtin_voices().get(voice, 'custom voice')})",
                f"Language: {language}",
                f"Size: {len(tts['audio']) / 1024:.1f} KB",
            ]
            if tts.get("duration"):
                lines.append(f"Duration: {tts['duration']:.2f}s")
            if ts_path and tts.get("timestamps") is not None:
                write_file_atomic(ts_path, json.dumps(tts["timestamps"]).encode("utf-8"))
                lines.append(f"Timestamps saved to: {ts_path}")
            lines.append(f"Cost: ~${len(text) * 15 / 1_000_000:.4f} ({len(text)} chars at $15/1M)")
            return _text_content(request_id, "\n".join(lines))

        elif tool_name == "speech_to_text":
            audio_path = (arguments.get("audio_path") or "").strip() or None
            audio_url = (arguments.get("audio_url") or "").strip() or None
            if not audio_path and not audio_url:
                raise ValueError("Provide audio_path or audio_url")
            stt_result = call_grok_stt(
                audio_path=audio_path,
                audio_url=audio_url,
                language=arguments.get("language"),
                format=arguments.get("format"),
                diarize=arguments.get("diarize"),
                multichannel=arguments.get("multichannel"),
                channels=arguments.get("channels"),
                keyterm=arguments.get("keyterm"),
                filler_words=arguments.get("filler_words"),
                vad_threshold=arguments.get("vad_threshold"),
                redact=arguments.get("redact"),
                show_redacted_text=arguments.get("show_redacted_text"),
                audio_format=arguments.get("audio_format"),
                sample_rate=arguments.get("sample_rate"),
            )
            # Surface a clean transcription up top, then the full payload
            transcript = stt_result.get("text", "") if isinstance(stt_result, dict) else ""
            payload_json = json.dumps(stt_result, indent=2)
            if transcript:
                text_out = f"Transcription:\n\n{transcript}\n\n---\nFull response:\n{payload_json}"
            else:
                text_out = f"STT response:\n{payload_json}"
            return _text_content(request_id, text_out)

        elif tool_name == "list_voices":
            builtin = get_builtin_voices()
            lines = [f"Built-in voices ({len(builtin)}, all multilingual; default: {DEFAULT_VOICE}):"]
            lines += [f"- {v} ({g})" for v, g in sorted(builtin.items())]
            try:
                custom = list_custom_voices()
                lines.append("")
                lines.append(f"Custom voices on this account ({len(custom)}):")
                for cv in custom:
                    labels = ", ".join(
                        str(cv[k]) for k in ("gender", "language", "tone", "use_case") if cv.get(k)
                    )
                    lines.append(f"- {cv.get('voice_id')}: {cv.get('name') or '(unnamed)'}" + (f" ({labels})" if labels else ""))
                if not custom:
                    lines.append("- none (create one with create_voice)")
            except Exception as e:
                lines.append(f"\nCould not list custom voices: {e}")
            return _text_content(request_id, "\n".join(lines))

        elif tool_name == "create_voice":
            audio_path = _required_str(arguments, "audio_path")
            fields = {k: arguments.get(k) for k in (
                "name", "description", "gender", "accent", "age", "language", "use_case", "tone",
            )}
            voice = create_custom_voice(audio_path, fields)
            vid = voice.get("voice_id")
            _live_cache.pop("voices", None)
            return _text_content(
                request_id,
                f"Custom voice created.\nVoice ID: {vid}\nName: {voice.get('name') or '(unnamed)'}\n\n"
                f"Use it with text_to_speech (voice='{vid}').",
            )

        elif tool_name == "delete_voice":
            voice_id = _required_str(arguments, "voice_id")
            delete_custom_voice(voice_id)
            return _text_content(request_id, f"Custom voice {voice_id.strip().lower()} deleted.")

        elif tool_name == "chat":
            chat_result = handle_chat(arguments)
            if "error" in chat_result:
                raise ValueError(chat_result["error"])
            return _text_content(request_id, f"GROK RESPONSE:\n\n{json.dumps(chat_result, indent=2)}")

        elif tool_name == "list_sessions":
            return _text_content(request_id, json.dumps(handle_list_sessions(), indent=2))

        elif tool_name == "end_session":
            end_result = handle_end_session(arguments)
            if "error" in end_result:
                raise ValueError(end_result["error"])
            return _text_content(request_id, json.dumps(end_result, indent=2))

        else:
            raise ValueError(f"Unknown tool: {tool_name}")

        return _text_content(request_id, f"GROK RESPONSE:\n\n{result}")
    except RequestCancelled as e:
        # Per MCP, a cancelled request gets no response at all.
        logger.info(f"Tool call cancelled for {tool_name}: {e}")
        return None
    except Exception as e:
        logger.error(f"Tool call error for {tool_name}: {e}")
        # MCP convention: tool *execution* failures are reported in-band with
        # isError so the model can see the message and adjust. Top-level
        # JSON-RPC errors are reserved for protocol-level problems.
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "content": [{"type": "text", "text": f"ERROR: {e}"}],
                "isError": True
            }
        }

# ---------------------------------------------------------------------------
# Main server loop
# ---------------------------------------------------------------------------

def main():
    """Main server loop"""
    global shutdown_requested

    logger.info(f"Starting Grok MCP server v{__version__}")
    logger.info(f"Using Responses API + direct HTTP (no SDK)")
    logger.info(f"Model: {DEFAULT_MODEL}")
    logger.info(f"Default TTS voice: {DEFAULT_VOICE}")
    logger.info(f"Grok available: {GROK_AVAILABLE}")
    if not GROK_AVAILABLE:
        logger.warning(f"Grok initialization failed: {GROK_ERROR}")

    while not shutdown_requested:
        request_id = None
        try:
            # Messages buffered while a long job was running come first.
            if pending_stdin_lines:
                line = pending_stdin_lines.pop(0)
            else:
                line = stdin_reader.readline()
                if line is None:
                    logger.info("EOF received, shutting down")
                    break

            line = line.strip()
            if not line:
                continue

            try:
                request = json.loads(line)
            except json.JSONDecodeError as e:
                logger.warning(f"Invalid JSON received: {e}")
                continue

            if not isinstance(request, dict):
                logger.warning("Received a non-object JSON-RPC message, ignoring")
                send_response({
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32600, "message": "Invalid Request: expected a JSON object"}
                })
                continue

            method = request.get("method")
            request_id = request.get("id")
            params = request.get("params") or {}

            # Notifications (no "id") never get a response, known or not.
            if "id" not in request:
                if method == "notifications/cancelled":
                    cancelled_request_ids.add(params.get("requestId"))
                    logger.info(f"Request cancelled: {params.get('requestId')}")
                elif method == "notifications/initialized":
                    logger.info("Client initialized notification received")
                else:
                    logger.info(f"Ignoring notification: {method}")
                continue

            # Cancelled while it was still queued behind a long job: skip it
            # rather than run (and bill) work nobody is waiting for.
            if request_id in cancelled_request_ids:
                cancelled_request_ids.discard(request_id)
                logger.info(f"Skipping request {request_id}: cancelled before it started")
                continue

            # Handle requests (response required)
            if method == "initialize":
                response = handle_initialize(request_id)
            elif method == "tools/list":
                response = handle_tools_list(request_id)
            elif method == "tools/call":
                response = handle_tool_call(request_id, params)
            elif method == "resources/list":
                response = {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {"resources": []}
                }
            elif method == "ping":
                # MCP base protocol: respond with an empty result object.
                response = {"jsonrpc": "2.0", "id": request_id, "result": {}}
            elif method == "prompts/list":
                response = {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {"prompts": []}
                }
            else:
                logger.warning(f"Unknown method: {method}")
                response = {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "error": {
                        "code": -32601,
                        "message": f"Method not found: {method}"
                    }
                }

            # handle_tool_call returns None for a cancelled request: no reply.
            if response is not None:
                send_response(response)

        except ShutdownRequested:
            logger.info("Shutdown signal received, stopping")
            break
        except EOFError:
            logger.info("EOF received, shutting down")
            break
        except Exception as e:
            logger.error(f"Unexpected error in main loop: {e}")
            if request_id is not None:
                send_response({
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "error": {
                        "code": -32603,
                        "message": f"Internal error: {str(e)}"
                    }
                })

    logger.info("Server shutdown complete")

def run_server():
    """Initialize and run the MCP server"""
    global logger

    # Setup logging for server mode
    logger = setup_logging()

    # Line-buffered UTF-8 output for MCP protocol (Windows defaults to the
    # ANSI code page otherwise).
    global stdin_reader
    sys.stdout = os.fdopen(sys.stdout.fileno(), 'w', 1, encoding="utf-8")
    sys.stderr = os.fdopen(sys.stderr.fileno(), 'w', 1, encoding="utf-8")
    stdin_reader = StdinReader()

    # Register signal handlers
    signal.signal(signal.SIGTERM, handle_shutdown)
    signal.signal(signal.SIGINT, handle_shutdown)

    # Initialize Grok API
    init_grok()

    # Run main loop
    main()

if __name__ == "__main__":
    # Parse command line arguments
    parser = argparse.ArgumentParser(
        description="Grok MCP Server for Claude Code",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python server.py                                       Run as MCP server
  python server.py config --model grok-4.7                 Set default model
  python server.py config --voice eve                    Set default TTS voice
  python server.py config --show                         Show current config
  python server.py config --list-models                  List available models
  python server.py config --list-voices                  List available TTS voices
        """
    )
    subparsers = parser.add_subparsers(dest="command")

    # Config subcommand
    config_parser = subparsers.add_parser("config", help="Configure the Grok MCP server")
    config_parser.add_argument("--model", "-m", help="Set the default Grok model")
    config_parser.add_argument("--voice", "-v", help="Set the default TTS voice (e.g. eve, ara, celeste; see --list-voices)")
    config_parser.add_argument("--show", "-s", action="store_true", help="Show current configuration")
    config_parser.add_argument("--list-models", "-l", action="store_true", help="List available models")
    config_parser.add_argument("--list-voices", action="store_true", help="List available TTS voices")

    args = parser.parse_args()

    if args.command == "config":
        sys.exit(handle_config_command(args))
    else:
        # No subcommand = run as MCP server
        run_server()

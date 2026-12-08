# Claude Code + Grok MCP Server

MCP server that brings xAI's Grok to Claude Code — text generation, brainstorming, code review, web search, X/Twitter search, code execution, file analysis, xAI Collections (RAG), remote MCP tools, image generation, image editing, video generation, video editing, video extension, vision analysis, **text-to-speech**, **speech-to-text**, **voice cloning**, and **multi-turn conversations**. Supports Grok 4.7 (default), Grok 4.6, Grok 4.5, Grok 4.3, Grok 4.20, Imagine (image/video), and Voice models — 21 tools in total.

## Quick Start

### Step 1: Get Your API Key

1. Go to [console.x.ai](https://console.x.ai/)
2. Create an account or sign in
3. Generate an API key
4. Copy the key (you'll need it in Step 3)

### Step 2: Install Prerequisites

- **Python 3.10+** - [Download here](https://www.python.org/downloads/)
- **Claude Code CLI** - [Installation guide](https://docs.anthropic.com/claude-code)

### Step 3: Install the MCP Server

#### 3.1 Clone the repository

```text
git clone https://github.com/wynandw87/claude-code-grok-mcp.git
cd claude-code-grok-mcp
```

#### 3.2 Install dependencies

**macOS / Linux:**
```text
pip3 install -r requirements.txt
```

**Windows:**
```text
pip install -r requirements.txt
```

#### 3.3 Register with Claude Code

Choose your install scope:

| Scope | Flag | Who can use it |
|-------|------|----------------|
| **User** (recommended) | `-s user` | You, in any project |
| **Project** | `-s project` | Anyone who clones this repo |
| **Local** | `-s local` | Only in current directory |

Replace `YOUR_API_KEY` with your actual xAI API key, and use the full path to `server.py`.

> **Tip:** To get the full path, run this from the cloned directory:
> - macOS/Linux: `echo "$(pwd)/server.py"`
> - Windows: `echo %cd%\server.py`

**macOS / Linux:**
```text
claude mcp add -s user -t stdio Grok python3 /full/path/to/server.py -e XAI_API_KEY=YOUR_API_KEY
```

**Windows (CMD):**
```text
claude mcp add -s user -t stdio Grok python "C:\full\path\to\server.py" -e "XAI_API_KEY=YOUR_API_KEY"
```

**Windows (PowerShell):**
```text
claude mcp add -s user -t stdio Grok python "C:\full\path\to\server.py" -e "XAI_API_KEY=YOUR_API_KEY"
```

> **Note:** Windows uses `python` while macOS/Linux use `python3`. Use the full absolute path to where you cloned the repository.

#### Alternative: Use Setup Scripts

The setup scripts handle dependency installation and registration automatically.

**macOS / Linux:**
```text
chmod +x setup.sh
./setup.sh YOUR_API_KEY
```

**Windows (PowerShell):**
```text
.\setup.ps1 -ApiKey YOUR_API_KEY
```

### Step 4: Restart Claude Code

Close and reopen Claude Code for the changes to take effect.

### Step 5: Verify Installation

```text
claude mcp list
```

You should see `Grok` listed with a ✓ Connected status.

---

## Usage

Once installed, use trigger phrases to invoke Grok:

| Trigger | Tool | Example |
|---------|------|---------|
| `use grok`, `ask grok`, `grok:` | Ask | "use grok: what is quantum computing?" |
| `grok review`, `have grok review` | Code Review | "grok review this function for security" |
| `grok brainstorm`, `grok ideas` | Brainstorm | "grok brainstorm ideas for authentication" |
| `grok search`, `grok web search` | Web Search | "grok search for latest React 19 features" |
| `grok search x`, `grok twitter search` | X Search | "grok search x for posts about Claude Code" |
| `grok run code`, `grok calculate` | Run Code | "grok calculate the first 50 prime numbers" |
| `grok upload file` | Upload File | "grok upload file at ./report.pdf" |
| `grok generate image`, `grok image` | Generate Image | "grok generate image of a sunset over mountains" |
| `grok edit image`, `grok modify image` | Edit Image | "grok edit image at ./photo.jpg to look like an oil painting" |
| `grok generate video`, `grok video` | Generate Video | "grok generate an 8 second video of ocean waves" |
| `grok edit video`, `grok modify video` | Edit Video | "grok edit ./clip.mp4 to change the sky to sunset" |
| `grok extend video`, `grok continue video` | Extend Video | "grok extend ./clip.mp4: the camera pulls back to reveal the city" |
| `grok analyze image`, `grok describe image`, `grok vision` | Analyze Image | "grok analyze image at ./screenshot.png" |
| `grok speak`, `grok tts`, `grok say` | Text-to-Speech | "grok speak: welcome to the demo" |
| `grok transcribe`, `grok stt`, `grok listen` | Speech-to-Text | "grok transcribe ./meeting.mp3" |
| `grok voices`, `list grok voices` | List Voices | "list grok voices" |
| `grok clone voice`, `grok create voice` | Create Voice | "grok clone voice from ./my-voice.wav" |
| `grok delete voice` | Delete Voice | "grok delete voice nlbqfwie" |
| `grok chat`, `chat with grok` | Chat (multi-turn) | "grok chat: let's discuss our API design" |
| `grok sessions` | List Sessions | "grok sessions" |
| `end grok session` | End Session | "end grok session abc123" |

Or ask naturally:

- *"Ask Grok what it thinks about this approach"*
- *"Have Grok review this code for security issues"*
- *"Brainstorm with Grok about scaling strategies"*
- *"Grok search the web for the latest news on AI"*
- *"Grok search X for what people are saying about TypeScript 6"*
- *"Grok run code to calculate compound interest over 10 years"*
- *"Upload this CSV to Grok and ask it to summarize the data"*
- *"Grok generate an image of a futuristic city"*
- *"Grok edit this image to add a sunset background"*
- *"Grok generate a 10 second video of a drone flying over a forest"*
- *"Grok edit this video to swap the red car for a blue one"*
- *"Grok extend this clip by 6 seconds so the drone keeps climbing"*
- *"Grok describe what's in this screenshot"*
- *"Have Grok read this paragraph aloud and save it as an MP3"*
- *"Grok transcribe this meeting recording with speaker labels"*
- *"Start a conversation with Grok about database design"*

---

## Choosing a Model and Reasoning Effort

Every text tool (`ask`, `code_review`, `brainstorm`, `search_web`, `search_x`, `run_code`, `upload_file`, `analyze_image`, `chat`) accepts two optional parameters:

- `model` — override the default text model for this call (e.g. `"grok-4.3"`). Model ids newer than this server's list are passed through to xAI; retired ids and image/video models are rejected.
- `reasoning_effort` — how hard the model thinks before answering; lower is faster and cheaper. Allowed values depend on the model:

| Model | `reasoning_effort` values |
|-------|---------------------------|
| `grok-4.7`, `grok-4.6` | `low`, `medium`, `high` (default), `xhigh` |
| `grok-4.5` | `low`, `medium`, `high`, `xhigh` (served as `high`) |
| `grok-4.3` | `none`, `low` (default), `medium` |
| `grok-4.20-multi-agent-0309` | `low` / `medium` = 4 agents, `high` / `xhigh` = 16 agents |
| `grok-4.20-0309-reasoning`, `grok-4.20-0309-non-reasoning` | Not supported — omit it |

An unsupported value is rejected before the request is sent. For model ids not in this table, the value is passed through and the API decides.

## Ask

Ask Grok a question and get the answer directly in Claude's context. Grok can optionally use server-side tools while answering.

**Parameters:**
- `prompt` (required) — the question or prompt
- `model`, `reasoning_effort` (optional) — see [Choosing a Model and Reasoning Effort](#choosing-a-model-and-reasoning-effort)
- `search` (optional, bool) — let Grok search the web (default: `false`)
- `search_x` (optional, bool) — let Grok search X posts (default: `false`)
- `file_ids` (optional) — file IDs from previous `upload_file` calls to include as context
- `collection_ids` (optional) — xAI Collection IDs to search (file_search / RAG over documents you've indexed in the xAI console)
- `mcp_servers` (optional) — remote MCP servers Grok may call (Streamable HTTP or SSE). Each entry needs `server_url` and `server_label`; optional `server_description`, `allowed_tools`, `authorization` (sent as the Authorization header) and `headers`
- `max_turns` (optional, 1-20) — cap on agentic tool-calling rounds (limits search cost); default: the model decides

Answers that used search include a Sources list with the cited URLs.

---

## Multi-Turn Conversations

Have an ongoing conversation with Grok where it remembers the full context. Uses the xAI Responses API with server-side session management: each turn re-sends the conversation, including the model's encrypted reasoning so Grok keeps its train of thought, and every session gets its own prompt cache key so repeated context is served from cache.

**Starting a conversation:**
```
grok chat: let's discuss the pros and cons of microservices
```

Grok responds and returns a `session_id`. Use it to continue:

```
grok chat (session abc123): what about event-driven architectures?
```

**Parameters:**
- `message` (required) — the message to send
- `session_id` (optional) — omit to start a new session, provide to continue an existing one
- `model` (optional) — override model (first message only)
- `system_prompt` (optional) — set a system prompt (first message only)
- `reasoning_effort` (optional) — per-turn reasoning effort; see [Choosing a Model and Reasoning Effort](#choosing-a-model-and-reasoning-effort)

Passing `model` or `system_prompt` with an existing `session_id` has no effect; the response includes a warning saying so.

**Managing sessions:**
- Sessions expire automatically after 30 minutes of inactivity
- Only the most recent 20 turns are sent with each request, so long sessions don't grow without bound
- Up to 50 sessions are kept; beyond that the least recently active session is dropped
- Use `grok sessions` to list active sessions
- Use `end grok session <id>` to clean up a session

---

## Web Search

Search the web with real-time results and citations. Grok autonomously searches, browses pages, and synthesizes answers.

**Parameters:**
- `query` (required) — the search query or question
- `allowed_domains` (optional) — only search within these domains (max 5)
- `excluded_domains` (optional) — exclude these domains from search (max 5). Cannot be combined with `allowed_domains`.
- `enable_image_understanding` (optional, bool) — let Grok look at images on the pages it visits (billed as image tokens)
- `enable_image_search` (optional, bool) — include image search results that can be embedded in the answer
- `max_turns` (optional, 1-20) — cap on agentic search rounds (limits cost)
- `model`, `reasoning_effort` (optional) — see [Choosing a Model and Reasoning Effort](#choosing-a-model-and-reasoning-effort)

Results include inline citations with source URLs.

## X / Twitter Search

Search X (Twitter) posts. Find tweets, threads, and discussions from specific users or timeframes. Billed per post/profile fetched.

**Parameters:**
- `query` (required) — the search query
- `allowed_x_handles` (optional) — only search posts from these handles (max 20, without @ prefix)
- `excluded_x_handles` (optional) — exclude posts from these handles (max 20). Cannot be combined with `allowed_x_handles`.
- `from_date` (optional) — start of the date range, inclusive (YYYY-MM-DD)
- `to_date` (optional) — end of the date range, **exclusive** (YYYY-MM-DD). For a single day, use the next day.
- `enable_image_understanding` (optional, bool) — let Grok look at images in posts
- `enable_video_understanding` (optional, bool) — let Grok watch videos in posts
- `max_turns` (optional, 1-20) — cap on agentic search rounds (limits cost)
- `model`, `reasoning_effort` (optional) — see [Choosing a Model and Reasoning Effort](#choosing-a-model-and-reasoning-effort)

## Code Execution

Execute Python code in Grok's sandboxed environment. Pre-installed libraries include NumPy, Pandas, Matplotlib, and SciPy.

**Parameters:**
- `prompt` (required) — description of what to compute or analyze
- `model`, `reasoning_effort` (optional) — see [Choosing a Model and Reasoning Effort](#choosing-a-model-and-reasoning-effort)

Grok writes and executes Python code automatically. Useful for calculations, data analysis, and generating visualizations.

## File Upload & Analysis

Upload documents for Grok to analyze. Optionally ask a question about the file immediately.

**Parameters:**
- `file_path` (required) — absolute path to the file
- `query` (optional) — question to ask about the file after upload
- `model`, `reasoning_effort` (optional) — used for the `query`; see [Choosing a Model and Reasoning Effort](#choosing-a-model-and-reasoning-effort)

**Supported file types:** txt, md, py, js, ts, java, c, cpp, go, rs, rb, php, css, html, xml, yaml, json, csv, pdf, sql, and more. Max 48MB per file.

Returns a file ID that can be reused with the `ask` tool's `file_ids` parameter for follow-up questions.

## Image Generation

Generate images using Grok's Imagine image models.

**Parameters:**
- `prompt` (required) — description of the image to create
- `model` (optional) — `"grok-imagine-image"` (default, $0.02/img) or `"grok-imagine-image-2.0"` (higher quality, supports `quality`; from $0.04/img at low quality)
- `n` (optional, 1-10) — number of images to generate
- `aspect_ratio` (optional) — `"1:1"`, `"16:9"`, `"9:16"`, `"4:3"`, `"3:4"`, `"3:2"`, `"2:3"`, `"2:1"`, `"1:2"`, `"19.5:9"`, `"9:19.5"`, `"20:9"`, `"9:20"`, `"21:9"`, `"5:2"`, `"auto"`
- `resolution` (optional) — `"1k"` (~1024px, default), `"1.5k"`, or `"2k"` (~2048px)
- `quality` (optional, `grok-imagine-image-2.0` only) — `"low"` (cheapest), `"medium"` (finer detail, costs more), or `"auto"` (default: low for generation). Billed at the quality served.
- `save_path` (optional) — where to save the file; auto-saves with timestamp if omitted
- `overwrite` (optional) — set `true` to replace an existing file at `save_path` (default: `false`)

Images are saved to disk. The default save directory is `./generated-images/`, configurable via the `GROK_OUTPUT_DIR` environment variable. Auto-saved files get the extension of the format xAI actually returned (`.jpg`, `.png` or `.webp`). The result reports the cost when xAI returns it.

> `grok-imagine-image-quality` was retired by xAI on 2026-11-02 and is rejected; use `grok-imagine-image-2.0` instead.

## Image Editing

Edit existing images using natural language with Grok's Imagine models. Supports style transfer, iterative refinement, content modification, and combining several source images.

**Parameters** (provide `image_path`, `image_paths`, or both):
- `prompt` (required) — description of the desired edits (e.g., "make it look like an oil painting", "put the jacket from the second image on the person in the first")
- `image_path` — source image: absolute path (JPEG/PNG/WebP) or https URL
- `image_paths` — several source images (paths or URLs), in order; up to 5 in total together with `image_path`. Output aspect ratio follows the first image unless `aspect_ratio` is set. More than one source image requires `grok-imagine-image-2.0`.
- `model` (optional) — `"grok-imagine-image"` (default, $0.02/img, one source image) or `"grok-imagine-image-2.0"` (multi-image editing, `quality`)
- `n` (optional, 1-10) — number of variations
- `aspect_ratio` (optional) — override the output aspect ratio (same values as Image Generation)
- `resolution` (optional) — `"1k"`, `"1.5k"`, or `"2k"`
- `quality` (optional, `grok-imagine-image-2.0` only) — `"low"`, `"medium"`, or `"auto"` (medium for edits)
- `save_path` (optional) — where to save the edited image; auto-saves if omitted
- `overwrite` (optional) — set `true` to replace an existing file at `save_path` (default: `false`)

## Video Generation

Generate videos (with audio) using Grok's Imagine video models (`/v1/videos/generations`). Video generation is async and may take 1-5 minutes.

**Modes** (picked automatically from the parameters you pass):
- **Text-to-video** — `prompt` only
- **Image-to-video** — `image_path` is the first frame; the aspect ratio follows the image
- **Reference-to-video** — any of `reference_image_paths`, `reference_voices`, `last_frame_path`, or `keyframes`. Renders at up to 720p, and is limited to 15 s on `grok-imagine-video-1.5` and 10 s on `grok-imagine-video`.

**Parameters:**
- `prompt` — what happens in the video, incl. camera, lighting and sound. Required for text-to-video; optional otherwise. Refer to reference images as `<IMAGE_0>`, `<IMAGE_1>`... (`image_path`, if given, is `<IMAGE_0>`) and to voices as `<AUDIO_0>`...
- `model` (optional) — see the table below (default: `"grok-imagine-video-1.5-lite"`)
- `duration` (optional, 1-15) — video duration in seconds (default: 8)
- `aspect_ratio` (optional) — `"1:1"`, `"16:9"` (default), `"9:16"`, `"4:3"`, `"3:4"`, `"3:2"`, `"2:3"`, `"21:9"`, `"5:2"`. Ignored for image-to-video.
- `resolution` (optional) — `"480p"` (default), `"720p"`, or `"1080p"`
- `image_path` (optional) — first frame: local image path or https URL
- `last_frame_path` (optional, `grok-imagine-video-1.5`) — pin the last frame (path or URL). Using the same image as `image_path` makes a loop.
- `keyframes` (optional, `grok-imagine-video-1.5`) — up to 4 mid-video frames, each `{image, timestamp_s}` with `0 < timestamp_s < duration`, at least 1/3 s apart
- `reference_image_paths` (optional) — reference images (paths or URLs) for people, objects or places without fixing the first frame: up to 14 on `grok-imagine-video-1.5`, 7 on `grok-imagine-video`
- `reference_voices` (optional, `grok-imagine-video-1.5`) — up to 3 built-in TTS voice ids (e.g. `"eve"`, `"leo"`) for lip-synced speakers; tag them in the prompt as `<AUDIO_0>`...
- `generate_audio` (optional, bool) — set `false` for a silent video (default: audio on)
- `save_path` (optional) — where to save the video; auto-saves if omitted
- `overwrite` (optional) — set `true` to replace an existing file at `save_path` (default: `false`)

**Video models:**

| | `grok-imagine-video-1.5-lite` (default) | `grok-imagine-video-1.5` | `grok-imagine-video` |
|---|---|---|---|
| Price | $0.02/sec | $0.08/sec | $0.05/sec |
| Text-to-video / image-to-video | Yes | Yes | Yes |
| Max resolution | 1080p (upscaled from 720p) | 1080p (native) | 720p |
| Reference images | No | Up to 14 | Up to 7 |
| Last frame, keyframes, reference voices | No | Yes | No |
| Video editing / extension | No | No | Yes (`edit_video`, `extend_video`) |

Requests that use a feature the chosen model doesn't support are rejected before anything is billed (the API would otherwise silently ignore the field).

For changing or continuing an existing video, use the separate `edit_video` and `extend_video` tools.

Videos are saved to disk. The default save directory is `./generated-videos/`, configurable via the `GROK_VIDEO_OUTPUT_DIR` environment variable. The result reports the mode, duration, model, cost (when xAI returns it) and `request_id`. If a finished video is withheld by xAI's moderation, the tool returns a clear error suggesting you rephrase the prompt.

## Video Editing

Apply natural-language edits to an existing MP4 (H.264 / H.265 / AV1) using `/v1/videos/edits`. The source can be up to 8.7 s long; the output keeps its duration, at up to 720p.

**Parameters** (provide exactly one of `video_path`, `video_url`, or `file_id`):
- `prompt` (required) — natural-language edit instructions; say what must stay the same (e.g. *"give the woman a silver necklace, keep everything else unchanged"*, *"change the background to a snowy mountain"*)
- `video_path` — absolute path to a local MP4 (uploaded inline as base64)
- `video_url` — public URL of the source MP4
- `file_id` — xAI `file_id` of a previously uploaded video
- `model` (optional) — only `"grok-imagine-video"` supports editing ($0.05/sec); other video models are rejected here.
- `save_path` (optional) — where to save the edited video; auto-saves if omitted
- `overwrite` (optional) — set `true` to replace an existing file at `save_path` (default: `false`)

## Video Extension

Continue an existing video using `/v1/videos/extensions`: Grok generates what happens next and returns the original plus the new segment (`grok-imagine-video`, $0.05/sec, up to 720p). The source MP4 must be 2-15 s long.

**Parameters** (provide exactly one of `video_path`, `video_url`, or `file_id`):
- `prompt` (required) — what should happen next (e.g. *"the camera slowly zooms out to reveal the city skyline"*)
- `video_path` — absolute path to a local MP4 (uploaded inline as base64)
- `video_url` — public URL of the source MP4
- `file_id` — xAI `file_id` of a previously uploaded video
- `duration` (optional, 2-10) — length of the **new** segment only, in seconds (default: 6)
- `save_path` (optional) — where to save the extended video; auto-saves if omitted
- `overwrite` (optional) — set `true` to replace an existing file at `save_path` (default: `false`)

## Image Analysis (Vision)

Analyze one or more images using Grok's vision capabilities via the Responses API. Uses your configured default model; any Grok 4.x text model supports vision.

**Parameters** (provide `image_path`, `image_paths`, or both):
- `image_path` — image to analyze: absolute path (JPEG/PNG/WebP) or https URL
- `image_paths` — several images (paths or URLs, max 10) to analyze or compare together
- `prompt` (optional) — question about the image(s) (default: "Describe this image in detail")
- `model` (optional) — vision model override: `"grok-4.7"`, `"grok-4.3"`, `"grok-4.20-0309-reasoning"`, etc.
- `reasoning_effort` (optional) — see [Choosing a Model and Reasoning Effort](#choosing-a-model-and-reasoning-effort)

## Text-to-Speech

Convert text to natural-sounding speech using Grok's TTS API (`/v1/tts`) with 28 built-in multilingual voices or your own cloned voices. Pricing: $15.00 per 1M characters.

**Parameters:**
- `text` (required) — the text to synthesize, up to 60,000 characters, optionally with speech tags (see below)
- `voice` (optional) — built-in voice ID (default: `eve`; see list below, case-insensitive) or a custom cloned voice ID (8 lowercase alphanumeric chars)
- `language` (optional) — language code or `"auto"` (default: `"en"`). Supported: `auto`, `en`, `ar-EG`, `ar-SA`, `ar-AE`, `bn`, `zh`, `fr`, `de`, `hi`, `id`, `it`, `ja`, `ko`, `pt-BR`, `pt-PT`, `ru`, `es-MX`, `es-ES`, `tr`, `vi`
- `speed` (optional) — speech speed multiplier, 0.7-1.5 (default: 1.0)
- `text_normalization` (optional, bool) — normalize numbers, abbreviations and symbols into spoken form before synthesis
- `replace` (optional) — pronunciation fixes: a map of phrase → respelling, or IPA between slashes (e.g. `{"nginx": "/ˈɛndʒɪn ˈɛks/"}`). Up to 200 entries; not billed.
- `with_timestamps` (optional, bool) — also save per-character timings to `<audio file>.timestamps.json` (for captions / lip-sync)
- `audio_format` (optional) — `mp3` (default), `wav`, `pcm`, `mulaw`, `alaw`
- `sample_rate` (optional) — 8000, 16000, 22050, 24000 (default), 44100, or 48000 Hz
- `bitrate` (optional, MP3 only) — 32, 64, 96, 128 (default), or 192 kbps
- `save_path` (optional) — where to save the audio; auto-saves to `./generated-audio/` with a timestamp if omitted
- `overwrite` (optional) — set `true` to replace an existing file at `save_path` (default: `false`)

**Speech tags:** inline tags `[pause]`, `[long-pause]`, `[laugh]`, `[chuckle]`, `[giggle]`, `[sigh]`, `[breath]`, `[cry]`, `[hum-tune]`, and wrapping tags `<whisper>...</whisper>`, `<soft>`, `<loud>`, `<slow>`, `<fast>`, `<higher-pitch>`, `<lower-pitch>`, `<emphasis>`, `<singing>`, `<sing-song>`, `<build-intensity>`, `<decrease-intensity>`.

**Built-in voices** (all multilingual; the live roster is fetched from xAI's `/v1/tts/voices`, with this list as the offline fallback):

| Gender | Voices |
|--------|--------|
| Female | `ara`, `aurora`, `carina`, `celeste`, `eve` (default), `iris`, `liora`, `luna`, `ursa` |
| Male | `altair`, `atlas`, `castor`, `cosmo`, `helios`, `helix`, `kepler`, `leo`, `lumen`, `lux`, `naksh`, `orion`, `perseus`, `rex`, `rigel`, `sal`, `sirius`, `zagan`, `zenith` |

To switch the default voice permanently, see [Changing the Default Voice](#changing-the-default-voice). To override for a single call, pass `voice` (e.g. *"grok speak with voice rex: ..."*).

**Custom cloned voices:** xAI supports voice cloning from a short reference clip. Create one with the `create_voice` tool (see [Voice Management](#voice-management)), which calls the `POST /v1/custom-voices` API (Enterprise plan), or via the [xAI Console](https://console.x.ai/) (free tier: up to 30 voices). Custom voice IDs are 8-char lowercase alphanumeric (e.g. `nlbqfwie`) and can be passed to `text_to_speech` directly in place of a built-in voice. Currently US-only (excluding Illinois).

## Speech-to-Text

Transcribe audio files using Grok's STT API (`/v1/stt`, model `grok-voice-transcribe-2.0`). Supports 38+ languages, per-channel transcription, speaker diarization, keyterm boosting, and PII/PCI/PHI redaction. Pricing: $0.10/hr (REST), $0.20/hr (streaming).

**Parameters** (provide exactly one of `audio_path` or `audio_url`):
- `audio_path` — absolute path to a local audio/video file
- `audio_url` — public URL of the audio
- `language` (optional) — language code (e.g. `"en"`, `"es"`); biases recognition, auto-detected if omitted. Required for `format`.
- `format` (optional, bool) — write numbers, currencies and units in written form (needs `language`)
- `diarize` (optional, bool) — speaker diarization (per-speaker labels)
- `multichannel` (optional, bool) — per-channel transcription
- `channels` (optional, 2-8) — channel count, only needed for multichannel raw audio
- `keyterm` (optional, array of strings, max 100, max 50 chars each) — boost recognition for names, jargon and products
- `filler_words` (optional, bool) — include "um", "uh", etc. in the transcript
- `vad_threshold` (optional, 0.0-1.0) — voice-activity gate (default 0.5). Lower catches quiet/noisy speech; `0` disables it.
- `redact` (optional, array) — sensitive data to replace with tags like `[NAME_1]`: `pii`, `pci`, `phi`, or a single type such as `ssn`
- `show_redacted_text` (optional, bool) — with `redact`: include the original words on each redacted word
- `audio_format` (optional) — only for raw/headerless audio (`pcm`, `mulaw`, `alaw`); inferred from `.pcm`/`.ulaw`/`.alaw` file extensions
- `sample_rate` (optional) — required for raw audio (8000, 16000, 22050, 24000, 44100, or 48000 Hz)

**Supported audio formats:** mp3, mpga, mpeg, wav, flac, m4a, ogg, opus, aac, webm, mp4, mkv, avi, mov, and raw PCM / mu-law / A-law (`.pcm`, `.ulaw`, `.mulaw`, `.alaw`). Max 500MB per file.

## Voice Management

Manage the voices available to `text_to_speech`.

- **`list_voices`** — lists the built-in roster plus the custom voices cloned on your xAI account (ID, name and labels).
- **`create_voice`** — clones a custom voice from a reference recording (max 120 s; WAV, MP3, FLAC, OGG, Opus, M4A, AAC, MKV, MP4) and returns its 8-character voice ID. Optional labels: `name`, `description`, `gender` (`male`, `female`, `neutral`), `accent`, `age` (`young`, `middle-aged`, `old`), `language`, `use_case` (`conversational`, `narration`, `characters`, `educational`, `advertisement`, `social_media`, `entertainment`), and `tone` (`warm`, `casual`, `professional`, `friendly`, `authoritative`, `expressive`, `calm`).
- **`delete_voice`** — permanently deletes a custom voice by its `voice_id`. Built-in voices can't be deleted.

> **Only clone voices you have permission to use.** Get the speaker's consent before cloning their voice.

---

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `XAI_API_KEY` | Your xAI API key (required) | — |
| `GROK_OUTPUT_DIR` | Directory for auto-saved generated images | `./generated-images` |
| `GROK_VIDEO_OUTPUT_DIR` | Directory for auto-saved generated videos | `./generated-videos` |
| `GROK_AUDIO_OUTPUT_DIR` | Directory for auto-saved TTS audio output | `./generated-audio` |
| `GROK_TIMEOUT` | Default timeout in seconds for API calls | `180` |

---

## Reliability Behavior

**File safety.** Tools that write output (`generate_image`, `edit_image`, `generate_video`, `edit_video`, `extend_video`, `text_to_speech`, including its `.timestamps.json` file) never overwrite an existing file. Pass `overwrite: true` to replace one. Auto-saved files are named with a timestamp, and a `-2`, `-3`... suffix is added if that name is already taken. The target paths are checked (not already taken, and in a writable directory) before the billable request is sent, and writes are atomic — an interrupted write leaves the original file untouched rather than a truncated one.

**Input validation.** Files you pass in (`image_path`, `image_paths`, frame and reference images, `video_path`, `audio_path`, `file_path`) are checked for extension and size before being read and sent to xAI. Images are capped at 25MB (`.jpg/.jpeg/.png/.webp` only — GIF and BMP are not accepted), source videos at 100MB (`.mp4`), audio at 500MB, uploads at 48MB. Image inputs may also be https URLs, which are passed to xAI as-is. Symlinks are resolved first, so the checks apply to the real file.

**Credential-file blocklist.** Anything a tool reads locally is sent to xAI, so files that look like credentials are refused outright, whatever path, extension or symlink is used to reach them: `~/.claude.json`, `.env` / `.env.*`, `.netrc`, `.npmrc`, `.pypirc`, `.git-credentials`, `credentials`, SSH keys and `*.pem`/`*.key`, and anything under `~/.ssh`, `~/.aws`, `~/.gnupg`, `~/.azure`, `~/.kube`, `~/.docker`, `~/.config/gh` or `~/.config/gcloud`. For document uploads (`upload_file`), secret-sounding names such as `client_secret.json` or `api_keys.txt` are refused too. This protects you if Claude is ever steered by hostile content (a web page, a file in a cloned repo) into uploading your keys. If a blocked file really is safe to share, copy it to a neutral name first.

Model capability rules (reasoning effort per model, image `quality` and multi-image editing, video references, pinned frames and resolutions) are checked locally too, so an unsupported combination fails before you are billed.

**Retries.** HTTP 429 and 503 are retried up to 3 times with exponential backoff, honoring `Retry-After`. Ambiguous 5xx responses, read timeouts and dropped connections are retried only on read-only requests (status polls, downloads). A generation call that fails after it was sent is never re-sent — it may already be running and billed — and the error says so; only a connection that never got through is retried.

**Cancellation.** Video generation, editing and extension poll for up to 15 minutes. Cancelling the request in Claude Code stops the poll within about a second, and the server sends no response for a cancelled request. Requests you cancel while they are still queued behind a long job are skipped rather than run later. The job itself continues on xAI's side and is still billed — the `request_id` is logged to stderr so you can retrieve it. On Windows, cancellation is not detected mid-poll and the call runs to completion or timeout.

**Recoverability.** Every video error message includes the `request_id`, so a job that outlives the poll timeout can still be fetched manually from the xAI API. If a finished video can't be saved, the error also includes its temporary download URL. If some images in a batch come back empty (usually moderation), the rest are still saved. A video withheld by moderation returns a clear error rather than a missing download.

---

## Changing the Default Model

The default model is `grok-4.7` (xAI's recommended model, 500k context window). The model can also be overridden per call with the `model` parameter of any text tool.

| Model ID | Context | Price per 1M tokens (input / output) | Notes |
|----------|---------|--------------------------------------|-------|
| `grok-4.7` | 500k | $2 / $6 | Default, xAI's recommended model |
| `grok-4.6` | 500k | $2 / $6 | |
| `grok-4.5` | 500k | $2 / $6 | |
| `grok-4.3` | 1M | $1.25 / $2.50 | Cheaper; reasoning can be turned off (`reasoning_effort: none`) |
| `grok-4.20-0309-reasoning` | 1M | $1.25 / $2.50 | No `reasoning_effort` |
| `grok-4.20-0309-non-reasoning` | 1M | $1.25 / $2.50 | No `reasoning_effort` |
| `grok-4.20-multi-agent-0309` | 1M | $1.25 / $2.50 | Multi-agent research; `reasoning_effort` sets 4 or 16 agents |

Prices apply below 200k prompt tokens; at 200k+ the whole request is billed at 2x. `grok-build-0.1` has been retired by xAI and is no longer accepted. See xAI's [models page](https://docs.grok.com/developers/models) and [release notes](https://docs.grok.com/developers/release-notes) for the latest list.

### 1. See available models

Run from the `claude-code-grok-mcp` folder:

**macOS / Linux:**
```text
python3 server.py config --list-models
```

**Windows:**
```text
python server.py config --list-models
```

**Output:**
```
Text models (chat, ask, search, vision...):
------------------------------------------------------------
  grok-4.7 *
    Grok 4.7 flagship - xAI's recommended default (500k context, $2/$6) - Default
  grok-4.6
    Grok 4.6 (500k context, $2/$6)
  grok-4.5
    Grok 4.5 (500k context, $2/$6)
  grok-4.3
    Grok 4.3 - cheaper, reasoning can be turned off (1M context, $1.25/$2.50)
  grok-4.20-0309-reasoning
    Grok 4.20 with reasoning (1M context, $1.25/$2.50)
  grok-4.20-0309-non-reasoning
    Grok 4.20 without reasoning (1M context, $1.25/$2.50)
  grok-4.20-multi-agent-0309
    Grok 4.20 multi-agent research; reasoning_effort sets 4 (low/medium) or 16 (high/xhigh) agents (1M context, $1.25/$2.50)

Image models (generate_image / edit_image 'model'):
------------------------------------------------------------
  grok-imagine-image
    Imagine image gen + editing ($0.02/img) - Default
  grok-imagine-image-2.0
    Imagine Image 2.0 - higher quality, `quality` control, multi-image editing (from $0.04/img at low quality)

Video models (generate_video 'model'):
------------------------------------------------------------
  grok-imagine-video-1.5-lite
    Imagine Video 1.5 Lite - text/image-to-video, lip-synced audio, 1080p (upscaled from 720p), $0.02/sec - Default
  grok-imagine-video-1.5
    Imagine Video 1.5 - native 1080p, up to 14 reference images, 3 preset voices, first/last/key frames, $0.08/sec
  grok-imagine-video
    Imagine Video 1.0 - up to 720p, up to 7 reference images; the only model for video editing and extension, $0.05/sec

* = currently selected default text model
```

When `XAI_API_KEY` is set, the list also shows any newer text models available on your xAI account under *"Also available on your xAI account"*.

### 2. Set your preferred model

**macOS / Linux:**
```text
python3 server.py config --model grok-4.20-0309-reasoning
```

**Windows:**
```text
python server.py config --model grok-4.20-0309-reasoning
```

Only text models can be the default — image/video models and retired ids (such as `grok-build-0.1`) are rejected. A model id that isn't in the list above (for example a newer release or an alias) is checked against your account's live model list, so `XAI_API_KEY` must be set in your shell for it to be accepted. If your config file still names a retired model, the server falls back to `grok-4.7` and prints a warning.

### 3. Restart Claude Code

Close and reopen Claude Code for the change to take effect.

---

## Changing the Default Voice

The default text-to-speech voice is `eve`. You can switch it permanently with the same config CLI used for models; any built-in voice or a custom cloned voice ID is accepted (case-insensitive). You can also override the default per-call by passing `voice` to the `text_to_speech` tool — e.g. *"grok speak with voice rex: ..."*.

### 1. See available voices

Run from the `claude-code-grok-mcp` folder:

**macOS / Linux:**
```text
python3 server.py config --list-voices
```

**Windows:**
```text
python server.py config --list-voices
```

**Output** (abbreviated; with `XAI_API_KEY` set, the live roster is fetched from xAI):
```
Built-in TTS voices (28, all multilingual):
--------------------------------------------------
  altair  (male)
  ara  (female)
  atlas  (male)
  ...
  eve *  (female)
  ...
  zagan  (male)
  zenith  (male)

Custom cloned voices (8-character IDs) are also accepted; list yours with
the 'list_voices' tool or create one with 'create_voice'.
* = currently selected
```

### 2. Set your preferred voice

**macOS / Linux:**
```text
python3 server.py config --voice rex
```

**Windows:**
```text
python server.py config --voice rex
```

### 3. Restart Claude Code

Close and reopen Claude Code for the change to take effect.

---

## Troubleshooting

### Fix API Key

If you entered the wrong API key, remove and reinstall:

```text
claude mcp remove Grok
```

Then reinstall using the command from Step 3.3 above (use the same scope you originally installed with).

### MCP Server Not Showing Up

Check if the server is installed:

```text
claude mcp list
```

If not listed, follow Step 3 to install it.

### Connection Errors

1. **Verify your API key** is valid at [console.x.ai](https://console.x.ai/)

2. **Check Python version** (needs 3.10+):
   - macOS/Linux: `python3 --version`
   - Windows: `python --version`

3. **Ensure requests is installed**:
   - macOS/Linux: `pip3 install requests`
   - Windows: `pip install requests`

### View Current Configuration

Run from the `claude-code-grok-mcp` folder:

**macOS / Linux:**
```text
python3 server.py config --show
```

**Windows:**
```text
python server.py config --show
```

---

## How It Works

This MCP server uses the xAI REST API directly to communicate with Grok models. No SDK required — just the `requests` library for HTTP calls. Every text tool — including multi-turn `chat` and `analyze_image` — uses the Responses API (`/v1/responses`) with server-side tool support; chat sessions are kept by the server and re-sent each turn. Image, video and voice tools use their dedicated endpoints.

**Tools provided** (21):
| Tool | API | Model |
|------|-----|-------|
| `ask` | Responses (+ web_search, x_search, file_search, remote MCP) | Configurable (default: `grok-4.7`) |
| `code_review` | Responses | Configurable (default: `grok-4.7`) |
| `brainstorm` | Responses | Configurable (default: `grok-4.7`) |
| `search_web` | Responses + web_search | Configurable (default: `grok-4.7`) |
| `search_x` | Responses + x_search | Configurable (default: `grok-4.7`) |
| `run_code` | Responses + code_interpreter | Configurable (default: `grok-4.7`) |
| `upload_file` | Files + Responses | Configurable (default: `grok-4.7`) |
| `generate_image` | Image Generations | Configurable (default: `grok-imagine-image`) |
| `edit_image` | Image Edits | Configurable (default: `grok-imagine-image`) |
| `generate_video` | Video Generations (`/v1/videos/generations`) | Configurable (default: `grok-imagine-video-1.5-lite`) |
| `edit_video` | Video Edits (`/v1/videos/edits`) | `grok-imagine-video` |
| `extend_video` | Video Extensions (`/v1/videos/extensions`) | `grok-imagine-video` |
| `analyze_image` | Responses | Configurable (default: your configured model) |
| `text_to_speech` | TTS (`/v1/tts`) | Grok Voice (configurable voice, default: `eve`) |
| `speech_to_text` | STT (`/v1/stt`) | `grok-voice-transcribe-2.0` |
| `list_voices` | TTS Voices (`/v1/tts/voices`) + Custom Voices (`/v1/custom-voices`) | — |
| `create_voice` | Custom Voices (`/v1/custom-voices`) | — |
| `delete_voice` | Custom Voices (`/v1/custom-voices`) | — |
| `chat` | Responses | Configurable (default: `grok-4.7`) |
| `list_sessions` | — (local) | — |
| `end_session` | — (local) | — |

If `XAI_API_KEY` is missing, the server exposes a single `server_info` tool instead, which reports the error.

---

## Contributing

Pull requests welcome! Please keep it simple and beginner-friendly.

## Tests

```bash
python3 test_server.py
```

Covers input validation, the credential-file blocklist and symlink resolution, overwrite and writability checks, atomic writes, no re-sending of billable requests after timeouts, model-config validation and fallback, per-model `reasoning_effort` checks, web search filters and citations, session windowing, eviction and reasoning pass-back, video model capability guards and moderation errors, image options, TTS/STT payloads, voices, tool schemas, retry/backoff, and stdin handling and cancellation over real OS pipes. No network access or API key required — all HTTP is stubbed.

---

## License

MIT - Use freely!

---

Made for the Claude Code community

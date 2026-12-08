# Grok MCP Usage Examples

## Trigger Phrases

Use these phrases to invoke Grok:

| Trigger | Tool | Example |
|---------|------|---------|
| `use grok`, `ask grok`, `grok:` | Ask | "use grok: what is quantum computing?" |
| `grok review`, `have grok review` | Code Review | "grok review this function for security" |
| `grok brainstorm`, `grok ideas` | Brainstorm | "grok brainstorm ideas for authentication" |
| `grok search`, `grok web search` | Web Search | "grok search for latest React 19 features" |
| `grok search x`, `grok twitter search` | X Search | "grok search x for posts about Claude Code" |
| `grok run code`, `grok calculate` | Run Code | "grok calculate the first 50 prime numbers" |
| `grok upload file` | Upload File | "grok upload file at ./report.pdf" |
| `grok generate image`, `grok image` | Generate Image | "grok image of a cyberpunk cityscape" |
| `grok edit image`, `grok modify image` | Edit Image | "grok edit image at ./photo.jpg to look like an oil painting" |
| `grok generate video`, `grok video` | Generate Video | "grok generate an 8 second video of ocean waves" |
| `grok edit video`, `grok modify video` | Edit Video | "grok edit ./clip.mp4 to change the sky to sunset" |
| `grok extend video`, `grok continue video` | Extend Video | "grok extend ./clip.mp4 by 6 seconds" |
| `grok analyze image`, `grok describe image`, `grok vision` | Analyze Image | "grok analyze image at ./screenshot.png" |
| `grok speak`, `grok tts`, `grok say` | Text-to-Speech | "grok speak: welcome to the demo" |
| `grok transcribe`, `grok stt`, `grok listen` | Speech-to-Text | "grok transcribe ./meeting.mp3" |
| `grok voices`, `list grok voices` | List Voices | "list grok voices" |
| `grok clone voice`, `grok create voice` | Create Voice | "grok clone voice from ./my-voice.wav" |
| `grok delete voice` | Delete Voice | "grok delete voice nlbqfwie" |
| `grok chat`, `chat with grok` | Chat (multi-turn) | "grok chat: let's discuss our API design" |

## Basic Conversation

```
# Start Claude Code
claude

# Ask Grok a simple question using trigger phrases
> use grok: what is the capital of France?
> ask grok about quantum computing
> grok: explain machine learning

# Pick a model and how hard it thinks (any text tool)
> ask grok (model=grok-4.3, reasoning_effort=none): convert 72°F to Celsius
> ask grok (reasoning_effort=xhigh): prove there are infinitely many primes
```

## Ask with Tools

```
# Let Grok search the web and X while answering
> ask grok (search=true, search_x=true): what's the reaction to the latest Python release?

# Cap the number of tool-calling rounds to limit search cost
> ask grok (search=true, max_turns=3): who won yesterday's F1 race?

# Search your own documents indexed in an xAI Collection (RAG)
> ask grok (collection_ids=["collection_abc123"]): what does our refund policy say about digital goods?

# Let Grok call a remote MCP server
> ask grok (mcp_servers=[{"server_url": "https://mcp.example.com/mcp", "server_label": "docs"}]): look up the deploy steps

# Deep research with the multi-agent model (high/xhigh = 16 agents, low/medium = 4)
> ask grok (model=grok-4.20-multi-agent-0309, reasoning_effort=high, search=true): compare the top 3 vector databases
```

## Code Review Example

```
# Have Grok review your authentication code
> grok review this code for security:
def authenticate(username, password):
    if username == "admin" and password == "password123":
        return True
    return False

# Grok will point out security issues like:
# - Hardcoded credentials
# - Plain text password
# - No hashing
# - etc.
```

## Brainstorming Session

```
# Brainstorm startup ideas
> grok brainstorm AI-powered tools for developers
> grok ideas for B2B SaaS that solves developer pain points

# Grok provides creative suggestions
```

## Web Search

```
# Search for current information
> grok search for the latest developments in quantum computing

# Search within specific domains
> grok web search for Python 3.13 features on docs.python.org

# Research a topic with real-time data
> grok search what happened in tech news today

# Let Grok look at images on the pages it visits
> grok search for the new iPhone design (enable_image_understanding=true)

# Limit how many search rounds Grok runs
> grok search for current EUR/USD exchange rate (max_turns=2)

# Results include source citations with URLs
```

## X / Twitter Search

```
# Search for posts about a topic
> grok search x for discussions about Claude Code

# Search specific users' posts
> grok search x for posts from @elikitten about AI safety

# Search within a date range (to_date is exclusive: this covers all of January)
> grok search x for posts about GPT-5 from 2026-01-01 to 2026-02-01

# Combine filters (up to 20 handles)
> grok search x for AI announcements from @OpenAI and @AnthropicAI

# Let Grok look at images and watch videos in posts
> grok search x for demos of the new Imagine video model (enable_image_understanding=true, enable_video_understanding=true)
```

## Code Execution

```
# Run calculations
> grok calculate the standard deviation of [23, 45, 67, 89, 12, 34]

# Data analysis
> grok run code to analyze this CSV data and find trends

# Mathematical proofs
> grok execute: verify that the sum of first n odd numbers equals n²

# Generate visualizations
> grok run code to create a bar chart comparing Python vs JavaScript popularity
```

## File Upload & Analysis

```
# Upload and immediately ask about a file
> grok upload file at ./quarterly-report.pdf and summarize the key findings

# Upload a file for later questions
> grok upload file at ./codebase-architecture.md
# Returns a file ID, then use it:
> ask grok about the authentication flow (with the uploaded file)

# Analyze code files
> grok upload file at ./server.py and review it for security issues

# Process data files
> grok upload file at ./sales-data.csv and identify the top-performing regions
```

## Image Generation

```
# Generate a single image
> grok generate image of a sunset over the Swiss Alps

# Generate with specific aspect ratio
> grok image of a futuristic dashboard, 16:9 aspect ratio

# Generate multiple variations
> grok generate 4 images of a logo concept for a tech startup

# Higher quality with Imagine Image 2.0 (quality: low | medium | auto)
> grok generate image of a product shot of a ceramic mug (model=grok-imagine-image-2.0, quality=medium, resolution=1.5k)

# Ultra-wide banner
> grok image of a mountain panorama, 21:9 aspect ratio

# Images are saved automatically to ./generated-images/ (extension matches the returned format)
```

## Image Editing

```
# Edit a single image
> grok edit image at ./photo.jpg to look like an oil painting

# Combine several source images (up to 5; needs grok-imagine-image-2.0)
> grok edit images ./person.png and ./jacket.png: put the jacket from the second image on the person in the first (model=grok-imagine-image-2.0)

# Several variations in a new aspect ratio
> grok edit image at ./logo.png to make it neon, 3 variations, 16:9
```

Source images can be local JPEG/PNG/WebP files (max 25MB) or https URLs.

## Image Analysis (Vision)

```
# Analyze a screenshot
> grok analyze image at /path/to/screenshot.png

# Ask a specific question about an image
> grok vision: what UI issues do you see in ./mockup.png?

# Describe a generated image
> grok describe image at ./generated-images/grok_20260210_143022.jpg

# Compare several images (up to 10, paths or URLs)
> grok analyze images ./before.png and ./after.png: what changed between them?
```

## Video Generation

```
# Text-to-video (default model: grok-imagine-video-1.5-lite, $0.02/sec)
> grok generate an 8 second video of ocean waves at sunset

# Native 1080p with Imagine Video 1.5
> grok video of a drone flying over a forest (model=grok-imagine-video-1.5, resolution=1080p)

# Image-to-video: animate a still (the image becomes the first frame)
> grok generate video from ./portrait.png: the woman turns and smiles at the camera

# Seamless loop: same first and last frame (grok-imagine-video-1.5)
> grok generate video from ./scene.png with last_frame_path ./scene.png: clouds drift across the sky

# Reference images and lip-synced voices (grok-imagine-video-1.5)
> grok generate video with reference_image_paths ["./mascot.png"] and reference_voices ["eve"]: <IMAGE_0> waves and says "Welcome back!" in the voice <AUDIO_0>

# Silent video
> grok generate a 5 second video of falling snow (generate_audio=false)
```

Videos are saved to `./generated-videos/`. Last frame, keyframes and reference voices need `grok-imagine-video-1.5`; reference images work on `grok-imagine-video-1.5` (up to 14) and `grok-imagine-video` (up to 7).

## Video Editing & Extension

```
# Edit an existing clip (source up to 8.7 s)
> grok edit ./clip.mp4 to change the sky to sunset, keep everything else unchanged

# Continue a clip: the result is the original plus a new 2-10 s segment (source 2-15 s)
> grok extend ./clip.mp4 by 6 seconds: the camera slowly zooms out to reveal the city skyline
```

Both use `grok-imagine-video` ($0.05/sec, up to 720p).

## Advanced: Collaborative Problem Solving

```
# Claude writes code
> Write a Python function to calculate fibonacci numbers

# Claude creates the function...

# Then get Grok's optimization suggestions
> grok review that code for performance

# Claude can then incorporate Grok's feedback!
```

## Advanced: Research Workflow

```
# Step 1: Search the web for current information
> grok search for the latest best practices in microservices architecture 2026

# Step 2: Search X for community opinions
> grok search x for discussions about microservices vs monolith

# Step 3: Upload your existing architecture doc
> grok upload file at ./architecture.md and suggest improvements based on current best practices

# Step 4: Have Grok run calculations
> grok run code to estimate the cost savings of migrating to microservices
```

## Advanced: Image Workflow

```
# Generate an image with Grok
> grok generate image of a clean landing page hero section

# Then have Grok analyze it for feedback
> grok analyze image at ./generated-images/grok_20260210_143022.jpg
> What could be improved about this design?

# Iterate with a new prompt based on feedback
> grok generate image of a landing page hero with more contrast and bolder typography
```

## Real-World Workflow

1. **Claude writes initial code**
2. **Grok searches the web** for current best practices
3. **Grok reviews** the code for security/performance
4. **Claude implements improvements**
5. **Grok runs code** to verify calculations or benchmark
6. **Both AIs brainstorm edge cases**
7. **Grok searches X** for community feedback on the approach
8. **Grok generates visual assets** if needed
9. **Final optimized solution!**

This creates a powerful AI pair programming experience where both models complement each other's strengths.

## Why Grok?

Grok models offer massive context windows (1M tokens with `grok-4.3` and the `grok-4.20` models, 500k with `grok-4.7`, `grok-4.6` and `grok-4.5`), making them ideal for:

- Reviewing large codebases
- Understanding complex system architectures
- Processing extensive documentation
- Analyzing lengthy log files
- **Searching the web** for real-time information with citations
- **Searching X/Twitter** for community discussions and trends
- **Executing Python code** for calculations and data analysis
- **Analyzing uploaded files** (PDFs, code, CSVs, etc.)
- **Querying your own documents** via xAI Collections, and calling remote MCP servers
- Generating and editing images and videos with the Imagine models
- Analyzing images and screenshots with vision
- Speaking and transcribing audio with the Voice models

## Text-to-Speech

```
# Use the configured default voice (eve)
> grok speak: Welcome to the morning standup. Let's get started.

# Override the voice for a single call (28 built-in voices, case-insensitive)
> grok speak with voice rex: System nominal. All checks passed.

# Save to a specific path
> grok tts "this is a test" and save it to ./demo.mp3

# Expressive speech tags
> grok speak: [laugh] You actually did it! <whisper>Don't tell anyone.</whisper> [pause] Okay, back to work.

# Slower speech in another language
> grok speak in Spanish (language=es-ES, speed=0.85): Bienvenidos a la demostración.

# Fix pronunciations (respelling or IPA) and read numbers naturally
> grok speak (replace={"nginx": "/ˈɛndʒɪn ˈɛks/"}, text_normalization=true): nginx served 1,250 requests on 3/4/2026.

# Save per-character timings for captions (writes <file>.timestamps.json)
> grok tts "Hello and welcome" (with_timestamps=true)
```

The MP3 is saved to `./generated-audio/` by default (override with `GROK_AUDIO_OUTPUT_DIR`). Text can be up to 60,000 characters. To change the default voice permanently:

```bash
python server.py config --list-voices
python server.py config --voice rex
```

## Speech-to-Text

```
# Basic transcription
> grok transcribe ./meeting.mp3

# Force a language
> grok transcribe ./call.wav (language=es)

# Speaker diarization with formatting (format needs a language)
> grok stt ./interview.flac (diarize=true, format=true, language=en)

# Transcribe from a URL
> grok transcribe (audio_url="https://example.com/talk.mp3")

# Boost recognition of jargon / proper nouns
> grok transcribe ./call.wav (keyterm=["Anthropic","Claude","MCP"])

# Redact personal and payment data
> grok transcribe ./support-call.mp3 (redact=["pii","pci"])

# Pick up quiet speech in a noisy recording
> grok transcribe ./street-interview.m4a (vad_threshold=0.2)

# Raw telephony audio (format inferred from the extension; sample_rate required)
> grok transcribe ./call.ulaw (sample_rate=8000)

# Transcribe the audio track of a video
> grok transcribe ./webinar.mov
```

Supports mp3, mpga, mpeg, wav, flac, m4a, ogg, opus, aac, webm, mp4, mkv, avi, mov, and raw pcm / mu-law / A-law (max 500MB). Transcription uses `grok-voice-transcribe-2.0`.

## Voice Cloning

```
# List built-in voices and the custom voices on your account
> list grok voices

# Clone a voice from a reference recording (max 120 s)
> grok clone voice from ./my-voice.wav (name="Narrator", tone=calm, use_case=narration)

# Use the returned 8-character voice ID
> grok speak with voice nlbqfwie: This is my cloned voice.

# Delete a custom voice
> grok delete voice nlbqfwie
```

Only clone voices you have permission to use.

## Model Selection

List available models and change the default:

```bash
# See all available models
python server.py config --list-models

# Set your preferred model
python server.py config --model grok-4.20-0309-reasoning

# Check current configuration
python server.py config --show
```

Restart Claude Code after changing the model. With `XAI_API_KEY` set, `--model` also accepts newer model ids and aliases from your account's live model list; retired ids are rejected. You can also override the model for a single call with the `model` parameter of any text tool.

### Available Models

| Model ID | Context | Description |
|----------|---------|-------------|
| `grok-4.7` | 500k | Grok 4.7 flagship, xAI's recommended model (Default) — $2/$6 per 1M tokens |
| `grok-4.6` | 500k | Grok 4.6 — $2/$6 per 1M tokens |
| `grok-4.5` | 500k | Grok 4.5 — $2/$6 per 1M tokens |
| `grok-4.3` | 1M | Grok 4.3, cheaper, reasoning can be turned off — $1.25/$2.50 per 1M tokens |
| `grok-4.20-0309-reasoning` | 1M | Grok 4.20 with reasoning — $1.25/$2.50 per 1M tokens |
| `grok-4.20-0309-non-reasoning` | 1M | Grok 4.20 without reasoning — $1.25/$2.50 per 1M tokens |
| `grok-4.20-multi-agent-0309` | 1M | Grok 4.20 multi-agent research (4 or 16 agents via `reasoning_effort`) — $1.25/$2.50 per 1M tokens |
| `grok-imagine-image` | — | Imagine image gen + editing ($0.02/img) |
| `grok-imagine-image-2.0` | — | Imagine Image 2.0 — higher quality, `quality` control, multi-image editing (from $0.04/img at low quality) |
| `grok-imagine-video-1.5-lite` | — | Imagine Video 1.5 Lite (Default video model) — text/image-to-video, 1080p upscaled from 720p ($0.02/sec) |
| `grok-imagine-video-1.5` | — | Imagine Video 1.5 — text/image/reference-to-video, native 1080p, last frame, keyframes, voices ($0.08/sec) |
| `grok-imagine-video` | — | Imagine Video 1.0 — up to 720p; the only model for video editing and extension ($0.05/sec) |

Text model prices apply below 200k prompt tokens; at 200k+ the whole request is billed at 2x. `grok-build-0.1` and `grok-imagine-image-quality` have been retired. See xAI's [models page](https://docs.grok.com/developers/models) for the latest list.

### Reasoning Effort

| Model | `reasoning_effort` values |
|-------|---------------------------|
| `grok-4.7`, `grok-4.6` | `low`, `medium`, `high` (default), `xhigh` |
| `grok-4.5` | `low`, `medium`, `high`, `xhigh` (served as `high`) |
| `grok-4.3` | `none`, `low` (default), `medium` |
| `grok-4.20-multi-agent-0309` | `low` / `medium` = 4 agents, `high` / `xhigh` = 16 agents |
| `grok-4.20-0309-reasoning`, `grok-4.20-0309-non-reasoning` | Not supported |

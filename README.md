# Superclip

Turn a long recording into short vertical videos. Paste a supported YouTube, Twitch, or Kick recording URL, or upload a local video. Superclip transcribes the audio, uses an LLM to select and score promising moments, reframes the speaker into vertical 9:16 with word-synced captions and optional dynamic edits, and stores the clips in a library where you can preview, edit, export, or publish them.

Developed by [@SurajMoreTech](https://github.com/SurajMoreTech). [Repository](https://github.com/SurajMoreTech/Superclip) · [Report an issue](https://github.com/SurajMoreTech/Superclip/issues) · [Documentation](docs/README.md)

Superclip is a **modified version of SupoClip**. [Original SupoClip repository](https://github.com/FujiwaraChoki/supoclip) · [Original SupoClip website](https://www.supoclip.com/)

---

## Table of Contents

- [What This Version Adds](#what-this-version-adds)
- [What You Get Free](#what-you-get-free)
- [AI Models, LLMs, and Transcription Engines](#ai-models-llms-and-transcription-engines)
- [How Everything Works](#how-everything-works)
- [Project File Structure](#project-file-structure)
- [Install on Windows, macOS, or Linux](#install-on-windows-macos-or-linux)
  - [Option A: Native Desktop Dashboard (Recommended for Local Workstation)](#option-a-native-desktop-dashboard-recommended-for-local-workstation)
  - [Option B: Docker Compose (Containerized Stack)](#option-b-docker-compose-containerized-stack)
- [Make Your First Clip](#make-your-first-clip)
- [License and Credits](#license-and-credits)

---

## What This Version Adds

- **Local native workspace:** Automatic local owner session on `localhost:3001`, launched without Docker via `Start-Dashboard.ps1` (Windows) or `scripts/native-dashboard.mjs` (Windows/macOS/Linux).
- **Configurable AI providers & live model discovery:** Configure and test keys in `/admin/ai`, discover compatible models from provider catalogs, and configure ordered fallback chains (`AI_MAIN_MODELS`, `AI_CHEAP_MODELS`, `AI_AUDIO_MODELS`, `RERANK_LLM`).
- **Captions-first & Gemini transcription options:** Supports `TRANSCRIPTION_PROVIDER=youtube_captions_first` (YouTube captions with local CPU `sherpa-onnx` Parakeet INT8 fallback), `TRANSCRIPTION_PROVIDER=gemini` (`gemini-3.5-transcribe` with chunked word timestamps), local `whisper`, `assemblyai`, `soniox`, and `youtube_captions`.
- **Laptop-friendly local worker profile:** Single-job concurrency (`VIDEO_WORKER_MAX_JOBS=1`), NVENC auto-probe with `libx264` fallback, and real-time download/pipeline progress streaming.
- **Social publishing with confirmation:** Dedicated Social page for YouTube, TikTok, and Instagram using your own OAuth credentials, with an explicit confirmation step before publishing.
- **Standalone desktop runner:** Lightweight local runner (`Start-Desktop.ps1`) for quick batch CLI or local SQLite web runs.

---

## What You Get Free

### 1. Free Self-Hosting for Individual Creators & Noncommercial Use

Under the [SupoClip Noncommercial Source License (v1.1)](LICENSE):

| What's Included Free | Details |
| --- | --- |
| **Unlimited self-hosted clipping** | Run on your own hardware (`SELF_HOST=true`) with no watermarks and no platform duration/minute limits. |
| **Monetization for individual creators** | One person running their own self-hosted copy can post and monetize clips on their own YouTube, TikTok, Instagram Reels, and Shorts channels without asking for a commercial license. |
| **5 AI clipping workflows** | `highlights`, `series`, `topic`, `recap`, and `trailer` workflows. |
| **Smart vertical framing & captions** | 9:16 face-centered cropping, active-speaker cuts, gaming/interview layouts, burned-in caption avoidance, custom fonts (`backend/fonts/`), and hook titles. |
| **Built-in studio editor & Dynamic FX** | Trim, split, merge, reorder, restyle captions, color grades, camera shake, zooms, speed ramps, transitions, censorship bleeps, and AI-assisted editing. |
| **Direct social publishing & MCP server** | Publish to YouTube, TikTok, and Instagram using your own OAuth credentials, plus an included [`mcp/`](mcp/) server for Claude/Cursor. |

> **Commercial restriction:** Companies, agencies, teams sharing an installation, freelance/client editing, and hosted commercial services require prior written permission from Shiori LLC (`support@supoclip.com`). See [LICENSE](LICENSE) for the exact terms.

### 2. Zero-Cost Local Pipeline (No Paid API Keys Required)

You can run the entire video-to-clips pipeline locally at **\$0 API cost** by combining the built-in free providers:

| Pipeline Stage | Free / Local Option | Configuration |
| --- | --- | --- |
| **Video download** | `yt-dlp` + local file uploads | `YOUTUBE_DOWNLOAD_PROVIDER=yt_dlp` (default) |
| **Metadata lookup** | `yt-dlp` | `YOUTUBE_METADATA_PROVIDER=yt_dlp` (default) |
| **Transcription** | Local Whisper, YouTube captions, or local CPU Parakeet INT8 (`sherpa-onnx`) | `TRANSCRIPTION_PROVIDER=whisper`, `youtube_captions`, or `youtube_captions_first` |
| **Highlight selection LLM** | Local Ollama models (plus optional free-tier APIs from Google AI Studio, Groq, or OpenRouter depending on your account) | `LLM=ollama:gpt-oss:20b` (or your local Ollama model) |
| **Face & framing detection** | Bundled OpenCV `YuNet` ONNX model (`face_detection_yunet_2023mar.onnx`) + Haar fallback | Automatic (built in) |
| **Rendering, DB & queue** | Local FFmpeg (`h264_nvenc` or `libx264`), PostgreSQL, Redis, local disk (`MEDIA_STORAGE=local`) | Built in |

---

## AI Models, LLMs, and Transcription Engines

Superclip uses `pydantic-ai` (`backend/src/ai.py`) with `provider:model` identifiers for clip selection, windowed transcript analysis, cross-window reranking, workflow planning, and AI studio editing.

### Supported LLM Providers

| Provider Prefix | Env Key / Endpoint | Example Models in Repo | Notes |
| --- | --- | --- | --- |
| `openrouter:` | `OPENROUTER_API_KEY` | `openrouter:anthropic/claude-sonnet-5.5` (`.env.example` default), fallback `openai/gpt-6-luna` | Multi-provider routing via OpenRouter |
| `google-gla:` / `google:` | `GOOGLE_API_KEY` | `google-gla:gemini-3.8-flash`, `google-gla:gemini-3-flash-preview`, `google-gla:gemini-3.5-flash-lite` | Text, image, and audio modalities; supports live catalog discovery |
| `openai:` | `OPENAI_API_KEY` | `openai:gpt-5.2` | Structured output + vision support |
| `anthropic:` | `ANTHROPIC_API_KEY` | `anthropic:claude-4-sonnet`, `claude-sonnet-5-5` (AI edit default) | Native structured output support |
| `groq:` | `GROQ_API_KEY` | `groq:<model-id>` | OpenAI-compatible Groq inference endpoint |
| `ollama:` | `OLLAMA_BASE_URL` (optional `OLLAMA_API_KEY`) | `ollama:gpt-oss:20b`, `ollama:qwen3.8:27b` | Free local inference (`http://localhost:11434/v1` locally, `http://host.docker.internal:11434/v1` in Docker) |
| `custom:` | `CUSTOM_AI_BASE_URL` (optional `CUSTOM_AI_API_KEY`) | `custom:<model-id>` | Any OpenAI-compatible HTTP endpoint |

> **Per-role model routing:** Set `LLM` for highlight selection, `RERANK_LLM` for cross-window reranking on long videos, `AI_EDIT_MODEL` for natural-language editor commands, and `AI_MAIN_MODELS` / `AI_CHEAP_MODELS` / `AI_AUDIO_MODELS` in `/admin/ai` for automatic sequential fallback chains.

### Supported Transcription & Vision Models

| Engine (`TRANSCRIPTION_PROVIDER`) | Model / Source | Credentials Needed | Capabilities |
| --- | --- | --- | --- |
| `assemblyai` (`.env.example` default) | `FAST_MODE_TRANSCRIPT_MODEL=universal-3-5-pro` (or `ASSEMBLY_AI_SPEECH_MODEL`) | `ASSEMBLY_AI_API_KEY` | Word-level timestamps, speaker diarization, 99+ languages |
| `soniox` | `SONIOX_MODEL=stt-async-v6` | `SONIOX_API_KEY` | Word timings, speaker diarization, 60 languages |
| `gemini` | `GEMINI_TRANSCRIBE_MODEL=gemini-3.5-transcribe` | `GOOGLE_API_KEY` | 29-minute chunked audio transcription with word timestamps |
| `whisper` | Local `openai-whisper` (`tiny`, `base`, `small`, `medium`, `large`, `large-v3`) | None (local CPU/GPU) | Word-level timestamps locally (`WHISPER_MODEL_SIZE`) |
| `youtube_captions` | YouTube caption track via `yt-dlp` | None | Instant caption extraction for YouTube videos |
| `youtube_captions_first` | YouTube captions first, then local CPU `sherpa-onnx` Parakeet INT8 (`SHERPA_MODEL_DIR`) | None (local model files) | Zero-API-key workflow with local English ASR fallback |
| **Face Detection (built-in)** | `face_detection_yunet_2023mar.onnx` (OpenCV `FaceDetectorYN`, Haar fallback) | None (bundled in repo) | Speaker-centered 9:16 reframing |

---

## How Everything Works

### System Architecture

```mermaid
flowchart LR
    User["Creator Browser (localhost:3001 / 3107)"] --> FE["Next.js 15 Frontend (React 19 + Better Auth + Prisma)"]
    FE -->|"/api/* proxy & SSE"| BE["FastAPI Backend (:8000)"]
    FE --> PG["PostgreSQL (Users, Tasks, Clips, Settings)"]
    BE --> PG
    BE -->|"Enqueue jobs & read progress"| Redis["Redis Queue & Pub/Sub"]
    Redis --> VW["Video + Cron Workers (ARQ: run_workers)"]
    Redis --> AW["AI Edit Worker (ARQ: AIWorkerSettings)"]
    VW --> PG
    AW --> PG
    VW --> Media["FFmpeg + OpenCV YuNet + Deno FX Runtime"]
    Media --> Store["Local Media Storage (TEMP_DIR) or S3"]
    VW -.->|"Optional LLM / ASR / Stock"| Cloud["LLMs (Ollama / Gemini / OpenAI / Anthropic / OpenRouter) + ASR + Pexels"]
    AW -.->|"NL Editor Ops & Beat Plan"| Cloud
    BE -->|"User-approved OAuth"| Social["YouTube / TikTok / Instagram"]
```

### Video-to-Clips Pipeline

```mermaid
flowchart TD
    A["1. Submit Input (YouTube / Twitch / Kick URL or Local Upload)"] --> B["2. FastAPI Validates & Queues Task in Redis (ARQ)"]
    B --> C["3. Acquire Media (yt-dlp + Deno / Multipart Upload)"]
    C --> D["4. Transcribe Audio (AssemblyAI / Soniox / Gemini / Whisper / Captions + Parakeet)"]
    D --> E["5. Windowed LLM Analysis & Rerank (pydantic-ai: Highlights, Series, Topic, Recap, or Trailer)"]
    E --> F["6. Smart Reframing & Subtitles (YuNet Face Detection, Speaker Cuts, Word-Synced Captions, Hook Title)"]
    F --> G["7. Render Clips & Dynamic FX (FFmpeg NVENC / libx264 + shared/fx runtime)"]
    G --> H["8. Save to Library -> Preview, Studio Edit, Export MP4, or OAuth Social Publish"]
```

1. **Fast task creation:** Next.js proxies requests to FastAPI (`backend/src/main.py`), which validates the source, creates a `tasks` row in PostgreSQL, and enqueues an ARQ job in Redis.
2. **Out-of-band processing:** `src.workers.run_workers` executes download, transcription, windowed LLM highlight selection/reranking (`backend/src/ai.py` + `backend/src/workflows/`), face/speaker tracking (`backend/src/media/`), and FFmpeg rendering while streaming progress over Redis -> SSE to the browser.
3. **Fast studio AI edits:** `src.workers.ai_worker.AIWorkerSettings` runs on a separate `supoclip_ai` queue so natural-language editor edits and dynamic-edit beat plans respond quickly even while a video render is running.
4. **Clean empty initialization:** A fresh install initializes an empty PostgreSQL schema from [`init.sql`](init.sql) and empty media storage, so every user starts with their own empty library and connects their own API keys and social accounts.

---

## Project File Structure

```text
Superclip/
├── .env.example                 # Placeholder-only environment template (copy to .env)
├── .gitignore                   # Excludes .env, logs, media, node_modules, .venv, DB dumps
├── docker-compose.yml           # Full stack (frontend, backend, worker, postgres, redis)
├── init.sql                     # PostgreSQL schema bootstrap for a fresh empty database
├── Makefile                     # Lint, typecheck, unit/integration, and E2E test targets
├── start.sh                     # One-command Docker startup script
├── Start-Dashboard.ps1          # Windows native dashboard launcher (no Docker)
├── Start-Desktop.ps1            # Standalone Windows desktop/CLI runner
├── install_cron.sh              # Optional auto-update cron installer
├── LICENSE                      # SupoClip Noncommercial Source License v1.1
├── QUICKSTART.md                # Quick Docker setup walkthrough
├── frontend/                    # Next.js 15 + React 19 + Tailwind + Better Auth + Prisma
│   ├── package.json             # Frontend dependencies & scripts (pnpm@10.27.0)
│   ├── pnpm-lock.yaml           # Locked Node dependency graph
│   ├── prisma/                  # Prisma schema & migrations
│   ├── src/
│   │   ├── app/                 # App Router pages (Create, Library, Editor, Social, Admin AI) & API proxies
│   │   ├── components/          # UI & studio editor components
│   │   ├── hooks/               # React hooks
│   │   ├── i18n/ & messages/    # Multi-language localization (en, de, es, id, pt, zh)
│   │   ├── lib/                 # Auth, branding, API clients, helpers
│   │   └── server/              # Server-side utilities
│   ├── e2e/                     # Playwright E2E tests
│   └── tests/                   # Vitest unit/integration tests
├── backend/                     # FastAPI API + ARQ Video/Cron/AI Workers
│   ├── pyproject.toml & uv.lock # Python >=3.11 dependencies (uv, CPU/CUDA Torch extras)
│   ├── migrations/              # Backend SQL migrations
│   ├── fonts/                   # Bundled caption fonts & font attribution (SOURCES.md)
│   ├── fx_library/ & transitions/ # Sound/music/transition assets & manifests
│   ├── src/
│   │   ├── main.py              # FastAPI app entrypoint & lifespan setup
│   │   ├── api/                 # HTTP routes (tasks, media, admin, social, billing, feedback)
│   │   ├── services/            # Business logic (task orchestration, AI edits, clip editing)
│   │   ├── repositories/        # Async PostgreSQL queries & guards
│   │   ├── workers/             # ARQ video, cron, and AI edit workers
│   │   ├── workflows/           # Highlight, series, topic, recap, and trailer planners
│   │   ├── media/               # Transcription, YuNet face detection, reframing, FFmpeg, captions
│   │   ├── edit_fx/ & fx_runtime/ # Dynamic edit timeline planner & Deno FX runtime
│   │   ├── social/              # YouTube, TikTok, and Instagram OAuth & upload providers
│   │   ├── ai.py & ai_catalog.py # pydantic-ai model routing & live provider catalog discovery
│   │   └── config.py            # Environment & runtime settings configuration
│   └── tests/                   # Pytest unit, integration, and live test suites
├── shared/fx/                   # Shared FX schemas, core runtime, and golden fixtures
├── mcp/                         # Python MCP server for Claude, Cursor, and MCP clients
├── scripts/                     # Native launcher (native-dashboard.mjs), workers, Deno setup, reframing tools
├── docs/                        # Setup, architecture, configuration, API, and troubleshooting guides
├── deploy/                      # Serving rollout, render worker, and autoscaler configs
├── observability/               # Vector logging pipeline config
└── assets/                      # README banner & Blender render scripts
```

---

## Install on Windows, macOS, or Linux

Every new installation should start from a fresh clone, its own `.env` created from `.env.example`, and a newly initialized empty PostgreSQL database.

### 1. Clone and Create `.env`

```sh
git clone https://github.com/SurajMoreTech/Superclip.git
cd Superclip
```

Copy the template once:
- **Windows PowerShell:** `Copy-Item .env.example .env`
- **macOS / Linux:** `cp .env.example .env`

### 2. Configure AI Keys and Application Secrets

1. Open `.env` in a text editor. Generate **three independent random secrets** and replace the sample values for `BETTER_AUTH_SECRET`, `BACKEND_AUTH_SECRET`, and `APP_SETTINGS_ENCRYPTION_KEY`. Keep `APP_SETTINGS_ENCRYPTION_KEY` backed up safely so saved settings remain decryptable across restarts.
   - **macOS / Linux:** run `openssl rand -hex 32` once per secret.
   - **Windows PowerShell 5.1:** run this block once per secret:
     ```powershell
     $bytes = New-Object byte[] 32
     $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
     $rng.GetBytes($bytes)
     $rng.Dispose()
     [BitConverter]::ToString($bytes).Replace('-', '')
     ```
2. **Choose a highlight-selection LLM (`LLM`):**
   - For Gemini: set `GOOGLE_API_KEY` and `LLM=google-gla:YOUR_MODEL_ID` (e.g. `google-gla:gemini-3-flash-preview` or `google-gla:gemini-3.8-flash`).
   - For free local inference with Ollama: set `LLM=ollama:gpt-oss:20b` (and optionally `OLLAMA_BASE_URL`).
   - The `.env.example` template defaults to OpenRouter (`LLM=openrouter:anthropic/claude-sonnet-5.5`).
3. **Choose transcription (`TRANSCRIPTION_PROVIDER`):**
   - `assemblyai` (template default): set `ASSEMBLY_AI_API_KEY`.
   - `gemini`: set `GOOGLE_API_KEY` and `GEMINI_TRANSCRIBE_MODEL` to an audio-capable Gemini model available to your key.
   - `whisper`: runs locally with no API key (`WHISPER_MODEL_SIZE=base` or `medium`).
   - `youtube_captions` / `youtube_captions_first`: uses YouTube caption tracks with zero transcription API cost.
4. **Local dashboard URLs (for Native Dashboard):** Keep `SELF_HOST=true`, set `NEXT_PUBLIC_APP_URL`, `BETTER_AUTH_URL`, and `CORS_ORIGINS` to `http://localhost:3001`, and set `NEXT_PUBLIC_API_URL=http://localhost:8000`.

---

### Option A: Native Desktop Dashboard (Recommended for Local Workstation)

The native dashboard runs on **http://localhost:3001** and opens a local owner workspace automatically. Windows with Ubuntu under WSL is the configuration exercised on the maintainer's machine. The launcher also supports native PostgreSQL and Redis on Windows, macOS, and Linux when `DATABASE_URL` is configured in `.env`.

**Prerequisites:** Node.js `22.23.4` (or compatible), pnpm `10.27.0`, Python `3.11`, `uv`, `FFmpeg` with `ffprobe`, `Deno`, PostgreSQL (with the `uuid-ossp` extension available), and Redis. On Windows with WSL, install the backend tools, PostgreSQL, and Redis **inside Ubuntu**, and install Node.js and pnpm on Windows.

1. **Install frontend dependencies** (from the repo root):
   ```sh
   cd frontend
   pnpm install --frozen-lockfile
   pnpm exec prisma generate
   cd ..
   ```

2. **Install backend dependencies** (inside Ubuntu on Windows via `/mnt/c/...`, or in your normal terminal on macOS/Linux):
   ```sh
   cd backend
   uv sync --frozen --extra cpu --python 3.11
   cd ..
   ```

3. **Initialize & launch:**
   - **Windows with WSL (Ubuntu):** Ensure systemd is enabled and `postgresql` and `redis-server` are installed in Ubuntu. Leave `DATABASE_URL` unset in `.env` — on first launch the launcher creates the `supoclip_native` database and imports [`init.sql`](init.sql) automatically. From PowerShell in the repo root:
     ```powershell
     .\Start-Dashboard.ps1 -Build
     ```
     On subsequent runs: `.\Start-Dashboard.ps1`
   - **macOS, Linux, or Windows with local PostgreSQL/Redis:** Start PostgreSQL and Redis, then create an empty database once:
     ```sh
     createuser --pwprompt superclip
     createdb --owner=superclip superclip
     psql -h 127.0.0.1 -U superclip -d superclip -v ON_ERROR_STOP=1 -f init.sql
     ```
     Set `DATABASE_URL=postgresql://superclip:YOUR_URL_ENCODED_PASSWORD@127.0.0.1:5432/superclip` and `REDIS_HOST=127.0.0.1` in `.env`. Then build and launch:
     ```sh
     node scripts/native-dashboard.mjs --build
     node scripts/native-dashboard.mjs
     ```
     On subsequent runs, only run `node scripts/native-dashboard.mjs`.

Open [http://localhost:3001](http://localhost:3001) and keep the launcher running while processing clips.

---

### Option B: Docker Compose (Containerized Stack)

If you prefer Docker (no local Python, FFmpeg, PostgreSQL, or Redis installation needed):

```sh
./start.sh
# or: docker compose up -d --build
```

Docker Compose initializes PostgreSQL from [`init.sql`](init.sql) on first boot and starts the frontend (`http://localhost:3107` when `FRONTEND_PORT=3107` in `.env.example`, or `http://localhost:3001` if unset), FastAPI backend (`http://localhost:8000`), worker, PostgreSQL, and Redis. See [QUICKSTART.md](QUICKSTART.md) and [docs/setup.md](docs/setup.md) for details.

---

## Make Your First Clip

1. Open **Create**, select a workflow (`highlights`, `series`, `topic`, `recap`, or `trailer`), and paste a YouTube, Twitch, or Kick VOD URL or upload a local video file.
2. Choose clip duration and caption styling, then start generation. Progress updates stream live while downloading, transcribing, analyzing, and rendering.
3. Open **Library** to preview, edit in the built-in studio, or export finished MP4 clips.
4. To publish directly from **Social**, add your own platform OAuth credentials using the comments in [`.env.example`](.env.example), connect your own YouTube, TikTok, or Instagram account, review the clip, and confirm publishing.

A fresh installation with a newly initialized database starts with an empty library. Native media is stored under `desktop-output/uploads/` by default, and Docker Compose uses persistent Docker volumes. Never commit `.env`, database dumps, OAuth tokens, logs, `desktop-output/`, or `Finished-Clips/`.

---

## License and Credits

Maintained by [@SurajMoreTech](https://github.com/SurajMoreTech), based on SupoClip by Shiori LLC. Distribution and permitted uses are governed by the [SupoClip Noncommercial Source License](LICENSE). Individual creators should consult its monetized-use provisions, and commercial operators should consult its permission requirements.

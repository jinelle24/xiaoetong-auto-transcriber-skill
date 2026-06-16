---
name: xiaoetong-auto-transcriber
description: Use when the user wants one-command processing of authorized Xiaoetong 小鹅通 replay links, course replay URLs, local course videos, or extracted audio into transcript documents. The goal is link/file to audio extraction, raw timestamped transcription, cleaned readable manuscript, visual-review watchlist, and optional AI-ready chunks for learning or knowledge-base use.
metadata:
  short-description: Xiaoetong replay link or media to transcript document
---

# Xiaoetong Auto Transcriber

## Boundary

Only process content the user owns, purchased, manages, or is explicitly authorized to handle. Do not bypass payment, account limits, DRM, encryption, anti-hotlinking, or platform access controls.

Never print cookies or tokens. For Xiaoetong URLs, first try to refresh the downloader config from the user's logged-in Chrome cookies automatically. Only fall back to clipboard Cookie refresh when browser-cookie extraction fails.

## Inputs

Accept any of:

- Xiaoetong replay/course URL
- Local video file: `mp4`, `mov`, `mkv`
- Local audio file: `mp3`, `m4a`, `wav`
- Existing subtitle/transcript: `srt`, `vtt`, `json`, `txt`

If both a local media file and a URL are available, prefer the local file.

## Default Promise

The user's acceptance standard is the manuscript, not the audio. The default workflow is:

```text
authorized Xiaoetong link or local media
-> acquire media if needed
-> extract original audio
-> create 1.5x and 2.0x audio
-> produce raw timestamped transcript
-> clean into a readable manuscript
-> list moments that require looking at the screen
-> return file links
```

## Quick Workflow

1. Confirm authorization only if the source is ambiguous.
2. Before first use on a new machine, read `references/dependencies.md` and verify the downloader, browser login, ffmpeg, and ASR runtime are available.
3. Use `scripts/one_click_transcribe.py` for acquisition, audio extraction, speed audio, and local raw STT when possible.
4. For Xiaoetong URLs, let the script auto-read Chrome cookies by default. If it reports `Redirect.auth.login`, ask the user to open the replay in Chrome while logged in, then rerun.
5. Use FunASR `paraformer-zh` by default for Chinese speech. Use `--asr-backend whisper` only as fallback.
6. If the script produces raw transcript files, read the FunASR simplified transcript first and clean it into the manuscript template in `templates/manuscript.md`.
7. Remove intro music, outro music, countdowns, repeated ASR fragments, platform chatter, and filler.
8. Preserve meaning, order, concrete examples, names, tools, claims, and timestamps.
9. Mark uncertain names or terms with `[疑似: ...]`; do not invent.
10. Create a visual-review watchlist when the transcript says "看屏幕", "这张图", "这个表", "左边/右边", "代码", "PPT", "截图", "公式", "白板", or when visual context is clearly required.
11. Save deliverables under the current workspace `outputs/` directory unless the user asks for another location.

## Dependencies

This repository contains the skill instructions, orchestration scripts, and templates. It does not contain user credentials, course media, model weights, downloader project output, or large third-party binaries.

For a new machine or another agent, read `references/dependencies.md` before running. The practical dependency split is:

- Required for Xiaoetong links: an authorized Xiaoetong account logged into Chrome, plus the `xiaoetong-video-downloader` project at `work/xiaoetong-video-downloader`.
- Required for local media only: ffmpeg or `imageio-ffmpeg`.
- Required for accurate Chinese transcription: FunASR runtime created by `scripts/bootstrap_funasr.py`, or a reusable FunASR runtime from `bilibili-auto-transcriber`.
- Optional for faster HLS download: N_m3u8DL-RE installed at `tools/n-m3u8dl-re/N_m3u8DL-RE` or available on `PATH` as `N_m3u8DL-RE`.

## Script Use

Run from the active workspace:

```bash
python work/skills/xiaoetong-auto-transcriber/scripts/one_click_transcribe.py INPUT --output-dir outputs
```

Use the installed skill copy if available:

```bash
python ~/.codex/skills/xiaoetong-auto-transcriber/scripts/one_click_transcribe.py INPUT --output-dir outputs
```

Typical inputs:

```bash
python ~/.codex/skills/xiaoetong-auto-transcriber/scripts/one_click_transcribe.py "https://.../v4/course/alive/l_xxx?app_id=..." --output-dir outputs
python ~/.codex/skills/xiaoetong-auto-transcriber/scripts/one_click_transcribe.py "/path/to/video.mp4" --output-dir outputs
python ~/.codex/skills/xiaoetong-auto-transcriber/scripts/one_click_transcribe.py "/path/to/audio.mp3" --output-dir outputs
```

The script writes a run folder under `outputs/` and prints the paths it created.

ASR quality:

```bash
# Default: FunASR paraformer-zh, better for Chinese speech than faster-whisper base
python ~/.codex/skills/xiaoetong-auto-transcriber/scripts/one_click_transcribe.py URL --output-dir outputs

# Explicit FunASR
python ~/.codex/skills/xiaoetong-auto-transcriber/scripts/one_click_transcribe.py URL --asr-backend funasr --model paraformer-zh --output-dir outputs

# Fallback only
python ~/.codex/skills/xiaoetong-auto-transcriber/scripts/one_click_transcribe.py URL --asr-backend whisper --model base --output-dir outputs
```

If FunASR is missing, run:

```bash
python ~/.codex/skills/xiaoetong-auto-transcriber/scripts/bootstrap_funasr.py
```

HLS download speed:

```bash
# Default: prefer N_m3u8DL-RE concurrent fragment downloading, fallback to ffmpeg
python ~/.codex/skills/xiaoetong-auto-transcriber/scripts/one_click_transcribe.py URL --output-dir outputs

# Force N_m3u8DL-RE and use 16 concurrent fragment workers
python ~/.codex/skills/xiaoetong-auto-transcriber/scripts/one_click_transcribe.py URL --hls-downloader n-m3u8dl --hls-thread-count 16 --output-dir outputs

# Diagnostic smoke test: process only the first 11 HLS fragments
python ~/.codex/skills/xiaoetong-auto-transcriber/scripts/one_click_transcribe.py URL --hls-downloader n-m3u8dl --hls-custom-range 0-10 --output-dir outputs
```

N_m3u8DL-RE is optional and should be installed under `tools/n-m3u8dl-re/` or made available on `PATH`. It is used through a pseudo-terminal wrapper on macOS because the tool can crash when its progress UI is run through a plain non-interactive pipe. If it is missing and `--hls-downloader auto` is used, the script falls back to ffmpeg.

When N_m3u8DL-RE is used, the temporary `_source.mp4` is deleted after audio extraction by default to keep batch runs from consuming too much disk. Add `--keep-source-video` only when the user explicitly wants the video file.

Cookie handling:

```bash
# Default: automatically refresh Cookie from Chrome for Xiaoetong URLs
python ~/.codex/skills/xiaoetong-auto-transcriber/scripts/one_click_transcribe.py URL --output-dir outputs

# Explicit Chrome refresh
python ~/.codex/skills/xiaoetong-auto-transcriber/scripts/one_click_transcribe.py URL --cookie-source chrome --output-dir outputs

# Last-resort fallback if Chrome extraction fails
python ~/.codex/skills/xiaoetong-auto-transcriber/scripts/one_click_transcribe.py URL --refresh-cookie-from-clipboard --output-dir outputs
```

## Quality Ladder

Use the best configured transcription backend available:

1. AI-Media2Doc or another user-configured paid/high-quality ASR backend, if ready.
2. Local FunASR `paraformer-zh` for Chinese speech.
3. Local `faster-whisper` from the existing Xiaoetong/STT setup as fallback.
4. Audio-only deliverables plus a clear note that transcription backend is not configured.

If local ASR quality is weak, still produce a cleaned manuscript when the content is short enough to manually correct from context and sampled frames. Otherwise, state the quality risk and keep a faithful raw transcript.

## Deliverables

Default files:

- `*_audio.mp3`
- `*_audio_1.5x.mp3`
- `*_audio_2.0x.mp3`
- `*_raw.srt`
- `*_raw.txt`
- `*_funasr.txt`
- `*_funasr_simplified.txt`
- `*_manuscript.md`

Optional files when useful:

- `*_raw.json`
- `*_visual_watchlist.md`
- `*_ai_chunks.jsonl`

## Manuscript Rules

Use `templates/manuscript.md`.

The manuscript should be readable enough that the user does not need to watch the replay. Keep it faithful, not over-polished into a different article unless requested.

Include:

- Title
- Source and processing note
- Cleaned manuscript
- High-signal summary
- Key concepts and tools
- Visual-review watchlist
- Remaining uncertainty

## Integration Notes

This skill can reuse the existing `xiaoetong-replay-polisher` assets:

- downloader project: `work/xiaoetong-video-downloader`
- local STT project: `~/.codex/skills/xiaoetong-replay-polisher/tools/stt`
- local faster-whisper helper, if present

It can also reuse the FunASR runtime from `~/.codex/skills/bilibili-auto-transcriber/tools/funasr/venv` when that skill has already been bootstrapped.

When a URL is a short link, resolve it through the user's logged-in browser or normal redirect handling before updating downloader config.

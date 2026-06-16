# Dependencies

Use this reference when installing the skill on a new machine or packaging it for another agent.

## What This Repository Includes

- `SKILL.md`: agent workflow and safety boundaries.
- `scripts/one_click_transcribe.py`: one-command orchestration for Xiaoetong/local media to audio, speed audio, and transcript.
- `scripts/bootstrap_funasr.py`: creates a local FunASR Python environment.
- `scripts/transcribe_funasr_sensevoice.py`: FunASR transcription helper.
- `scripts/transcribe_faster_whisper.py`: fallback faster-whisper helper.
- `templates/manuscript.md`: final manuscript template.
- `references/configuration.md`: downloader configuration notes.

## What This Repository Does Not Include

- User cookies, tokens, account files, or course credentials.
- Downloaded course audio/video/transcripts.
- Model weights or Python virtual environments.
- The `xiaoetong-video-downloader` project.
- Large third-party downloader binaries such as N_m3u8DL-RE.

## Required For Xiaoetong Replay URLs

The user must have legitimate access to the replay and be logged into Xiaoetong in Chrome.

Expected downloader project location from the active workspace:

```text
work/xiaoetong-video-downloader
```

Expected downloader files:

```text
work/xiaoetong-video-downloader/config.json
work/xiaoetong-video-downloader/scripts/download_alive_replay.py
```

The script updates `config.json` with the URL host/product id and refreshes the Cookie from Chrome automatically when possible. Never print or commit `config.json` when it contains a real Cookie.

## Required For Local Audio Or Video Files

For local media files, Xiaoetong downloader is not needed. The machine only needs:

- Python 3.9+
- ffmpeg on `PATH`, or `imageio-ffmpeg` importable from Python

## Recommended ASR Runtime

For accurate Chinese speech transcription, use FunASR:

```bash
python ~/.codex/skills/xiaoetong-auto-transcriber/scripts/bootstrap_funasr.py
```

The script creates:

```text
~/.codex/skills/xiaoetong-auto-transcriber/tools/funasr/venv
```

The one-click script also reuses this runtime when available:

```text
~/.codex/skills/bilibili-auto-transcriber/tools/funasr/venv
```

Default model:

```text
paraformer-zh
```

Fallback:

```bash
python ~/.codex/skills/xiaoetong-auto-transcriber/scripts/one_click_transcribe.py INPUT --asr-backend whisper --model base --output-dir outputs
```

## Optional HLS Speedup

For faster Xiaoetong HLS replay downloads, install N_m3u8DL-RE either on `PATH`:

```text
N_m3u8DL-RE
```

or inside the skill:

```text
~/.codex/skills/xiaoetong-auto-transcriber/tools/n-m3u8dl-re/N_m3u8DL-RE
```

If N_m3u8DL-RE is absent, `--hls-downloader auto` falls back to ffmpeg.

## Smoke Tests

Check CLI args:

```bash
python ~/.codex/skills/xiaoetong-auto-transcriber/scripts/one_click_transcribe.py --help
```

Test local audio:

```bash
python ~/.codex/skills/xiaoetong-auto-transcriber/scripts/one_click_transcribe.py /path/to/audio.mp3 --output-dir outputs
```

Test a short HLS range after N_m3u8DL-RE is installed:

```bash
python ~/.codex/skills/xiaoetong-auto-transcriber/scripts/one_click_transcribe.py "https://.../v4/course/alive/l_xxx?app_id=..." --hls-downloader n-m3u8dl --hls-custom-range 0-10 --output-dir outputs
```

## Safety Rule

Only process content the user owns, purchased, manages, or is explicitly authorized to handle. This skill is for automation of authorized study material, not for bypassing access controls.

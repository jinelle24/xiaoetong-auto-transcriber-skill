#!/usr/bin/env python3
"""Acquire authorized media, extract audio, create speed audio, and run raw STT.

This script intentionally does not clean/polish the manuscript. Codex should read
the raw transcript and create the final user-facing document with context.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from urllib.parse import urlencode
from urllib.request import Request, urlopen


MEDIA_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".mp3", ".m4a", ".wav", ".aac"}
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm"}
AUDIO_EXTS = {".mp3", ".m4a", ".wav", ".aac"}


def run(cmd: list[str], cwd: Path | None = None, display: str | None = None) -> None:
    print(display if display is not None else "+ " + " ".join(cmd))
    subprocess.run(cmd, cwd=str(cwd) if cwd else None, check=True)


def run_with_retries(cmd: list[str], attempts: int = 3, cwd: Path | None = None, display: str | None = None) -> None:
    last_error = None
    for attempt in range(1, attempts + 1):
        try:
            print(f"Attempt {attempt}/{attempts}")
            run(cmd, cwd=cwd, display=display)
            return
        except subprocess.CalledProcessError as exc:
            last_error = exc
            if attempt == attempts:
                break
            print("Command failed; retrying.")
    raise last_error  # type: ignore[misc]


def safe_stem(value: str) -> str:
    value = re.sub(r"[\\/:*?\"<>|#&=%]+", "_", value).strip(" ._")
    return value[:80] or "xiaoetong_replay"


def ffmpeg_from_python(python: Path) -> str | None:
    if not python.exists():
        return None
    try:
        result = subprocess.run(
            [
                str(python),
                "-c",
                "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
    except Exception:
        return None
    path = Path(result.stdout.strip())
    return str(path) if path.exists() else None


def find_ffmpeg(workspace: Path) -> str:
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        return ffmpeg
    bundled = ffmpeg_from_python(workspace / "work" / "xiaoetong-video-downloader" / ".venv" / "bin" / "python")
    if bundled:
        return bundled
    try:
        import imageio_ffmpeg  # type: ignore
    except Exception as exc:  # pragma: no cover
        raise RuntimeError("ffmpeg not found; install ffmpeg or imageio-ffmpeg") from exc
    return imageio_ffmpeg.get_ffmpeg_exe()


def find_n_m3u8dl(workspace: Path) -> str | None:
    candidates = [
        workspace / "work" / "skills" / "xiaoetong-auto-transcriber" / "tools" / "n-m3u8dl-re" / "N_m3u8DL-RE",
        Path.home() / ".codex" / "skills" / "xiaoetong-auto-transcriber" / "tools" / "n-m3u8dl-re" / "N_m3u8DL-RE",
    ]
    from_path = shutil.which("N_m3u8DL-RE")
    if from_path:
        candidates.append(Path(from_path))
    for path in candidates:
        if path.exists():
            return str(path)
    return None


def parse_xiaoetong_url(url: str) -> dict[str, str]:
    parsed = urlparse(url)
    query = parse_qs(parsed.query)
    match = re.search(r"/alive/([^/?#]+)", parsed.path)
    product_id = match.group(1) if match else ""
    app_id = (query.get("app_id") or [""])[0]
    return {
        "host": parsed.netloc,
        "app_id": app_id,
        "product_id": product_id,
    }


def http_get_json(url: str, params: dict[str, str | int], headers: dict[str, str]) -> dict:
    full_url = f"{url}?{urlencode(params)}"
    request = Request(full_url, headers=headers)
    with urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def choose_play_url(alive_play: dict) -> tuple[str, str]:
    candidates = []
    for priority, item in enumerate(alive_play.get("alive_video_more_sharpness") or []):
        url = item.get("url") or ""
        if ".m3u8" in url:
            quality = item.get("definition_name") or item.get("definition_p") or f"quality_{priority + 1}"
            candidates.append((priority, url, str(quality)))
    if candidates:
        candidates.sort(key=lambda item: item[0])
        return candidates[0][1], candidates[0][2]

    for key in ("alive_video_url", "mini_alive_video_url"):
        url = alive_play.get(key) or ""
        if ".m3u8" in url:
            return url, key
    raise RuntimeError("No m3u8 replay URL found")


def get_xiaoetong_headers(host: str, product_id: str, cookie: str) -> dict[str, str]:
    return {
        "Cookie": cookie,
        "Referer": f"https://{host}/v4/course/alive/{product_id}?type=2",
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"
        ),
    }


def get_xiaoetong_play_url(config: dict) -> tuple[str, str, str]:
    host = config["host"].removeprefix("https://").removeprefix("http://").rstrip("/")
    product_id = config["product_id"]
    headers = get_xiaoetong_headers(host, product_id, config["cookie"])

    base_info = http_get_json(
        f"https://{host}/_alive/v3/base_info",
        {
            "resource_id": product_id,
            "product_id": "",
            "type": 12,
            "is_direct": 1,
            "file_tag": 1,
        },
        headers,
    )
    if base_info.get("code") != 0:
        raise RuntimeError(
            f"base_info failed: code={base_info.get('code')} "
            f"message={base_info.get('message') or base_info.get('msg')}"
        )

    title = base_info.get("data", {}).get("alive_info", {}).get("title") or product_id
    try:
        lookback = http_get_json(
            f"https://{host}/_alive/v3/get_lookback_list",
            {
                "app_id": config["app_id"],
                "alive_id": product_id,
                "protection": 0,
            },
            headers,
        )
        if lookback.get("code") == 0:
            for line in lookback.get("data") or []:
                for sharpness in line.get("line_sharpness") or []:
                    url = sharpness.get("url") or ""
                    if ".m3u8" in url:
                        quality = sharpness.get("name") or sharpness.get("resolution") or line.get("line_name")
                        return title, url, str(quality or "lookback")
    except Exception:
        pass

    play_url, quality = choose_play_url(base_info.get("data", {}).get("alive_play", {}))
    return title, play_url, quality


def update_downloader_config(downloader_dir: Path, url: str) -> Path:
    config_path = downloader_dir / "config.json"
    if not config_path.exists():
        raise RuntimeError(f"Downloader config not found: {config_path}")
    config = json.loads(config_path.read_text(encoding="utf-8"))
    parsed = parse_xiaoetong_url(url)
    if not parsed["host"] or not parsed["product_id"]:
        raise RuntimeError("Could not parse Xiaoetong host/product_id from URL. Use the resolved /v4/course/alive/... URL.")
    config["host"] = parsed["host"]
    config["product_id"] = parsed["product_id"]
    if parsed["app_id"]:
        config["app_id"] = parsed["app_id"]
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    return config_path


def write_cookie_to_config(downloader_dir: Path, cookie: str) -> None:
    config_path = downloader_dir / "config.json"
    if not config_path.exists():
        raise RuntimeError(f"Downloader config not found: {config_path}")
    if not cookie or "=" not in cookie:
        raise RuntimeError("Cookie value is empty or invalid")
    if cookie.lower().startswith("cookie:"):
        cookie = cookie.split(":", 1)[1].strip()
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["cookie"] = cookie
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")


def cookie_from_chrome(downloader_dir: Path, host: str) -> str | None:
    python = downloader_dir / ".venv" / "bin" / "python"
    if not python.exists():
        python = Path(sys.executable)
    snippet = r"""
import browser_cookie3
import sys

host = sys.argv[1]
domains = [host]
parts = host.split(".")
for i in range(1, max(len(parts) - 1, 1)):
    domains.append(".".join(parts[i:]))

seen = set()
pairs = []
for domain in domains:
    try:
        jar = browser_cookie3.chrome(domain_name=domain)
    except Exception:
        continue
    for cookie in jar:
        key = (cookie.name, cookie.domain, cookie.path)
        if key in seen:
            continue
        seen.add(key)
        pairs.append(f"{cookie.name}={cookie.value}")

print("; ".join(pairs))
"""
    try:
        result = subprocess.run(
            [str(python), "-c", snippet, host],
            check=True,
            capture_output=True,
            text=True,
        )
    except Exception:
        return None
    cookie = result.stdout.strip()
    return cookie if cookie and "=" in cookie else None


def refresh_cookie_from_chrome(downloader_dir: Path, host: str) -> bool:
    cookie = cookie_from_chrome(downloader_dir, host)
    if not cookie:
        return False
    write_cookie_to_config(downloader_dir, cookie)
    print("Updated downloader cookie from Chrome without printing it.")
    return True


def refresh_cookie_from_clipboard(downloader_dir: Path) -> None:
    try:
        result = subprocess.run(["pbpaste"], check=True, capture_output=True, text=True)
    except Exception as exc:
        raise RuntimeError("Could not read macOS clipboard with pbpaste") from exc
    cookie = result.stdout.strip()
    write_cookie_to_config(downloader_dir, cookie)
    print("Updated downloader cookie from clipboard without printing it.")


def newest_file(directory: Path, suffixes: set[str], after: set[Path]) -> Path:
    files = [
        path
        for path in directory.rglob("*")
        if path.is_file() and path.suffix.lower() in suffixes and path.resolve() not in after
    ]
    if not files:
        raise RuntimeError(f"No files with suffixes {sorted(suffixes)} found in {directory}")
    return max(files, key=lambda path: path.stat().st_mtime)


def acquire_media(input_value: str, workspace: Path, cookie_source: str) -> Path:
    input_path = Path(input_value).expanduser()
    if input_path.exists():
        return input_path.resolve()

    if not input_value.startswith(("http://", "https://")):
        raise RuntimeError(f"Input is neither an existing file nor a URL: {input_value}")

    downloader_dir = workspace / "work" / "xiaoetong-video-downloader"
    script = downloader_dir / "scripts" / "download_alive_replay.py"
    if not script.exists():
        raise RuntimeError(f"Downloader script not found: {script}")

    before = {path.resolve() for path in (downloader_dir / "download").rglob("*") if path.is_file()}
    parsed = parse_xiaoetong_url(input_value)
    if cookie_source in {"auto", "chrome"}:
        refreshed = refresh_cookie_from_chrome(downloader_dir, parsed["host"])
        if not refreshed and cookie_source == "chrome":
            raise RuntimeError("Could not read Xiaoetong cookies from Chrome. Open the replay in Chrome while logged in, then retry.")
    update_downloader_config(downloader_dir, input_value)
    config = json.loads((downloader_dir / "config.json").read_text(encoding="utf-8"))
    if not config.get("cookie"):
        raise RuntimeError("Downloader config has no cookie. Open the replay in Chrome while logged in, or use --refresh-cookie-from-clipboard.")

    python = str(downloader_dir / ".venv" / "bin" / "python")
    if not Path(python).exists():
        python = sys.executable
    try:
        run([python, str(script), "--config", "config.json", "--output-dir", "download"], cwd=downloader_dir)
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(
            "Xiaoetong download failed. If the log contains code 11302 or "
            "Redirect.auth.login, open the replay in Chrome while logged in and rerun. "
            "The script refreshes Chrome cookies automatically by default."
        ) from exc
    return newest_file(downloader_dir / "download", VIDEO_EXTS, before).resolve()


def extract_audio(media: Path, out_prefix: Path, ffmpeg: str) -> Path:
    if media.suffix.lower() in AUDIO_EXTS:
        audio = out_prefix.with_name(out_prefix.name + "_audio" + media.suffix.lower())
        if media.resolve() != audio.resolve():
            shutil.copy2(media, audio)
        return audio

    audio = out_prefix.with_name(out_prefix.name + "_audio.mp3")
    run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(media), "-vn", "-acodec", "mp3", "-b:a", "128k", str(audio)])
    return audio


def download_hls_with_n_m3u8dl(
    play_url: str,
    run_dir: Path,
    stem: str,
    workspace: Path,
    ffmpeg: str,
    thread_count: int,
    custom_range: str | None,
) -> Path:
    exe = find_n_m3u8dl(workspace)
    if not exe:
        raise RuntimeError("N_m3u8DL-RE not found")

    before = {path.resolve() for path in run_dir.glob("*") if path.is_file()}
    cmd = [
        "script",
        "-q",
        "/dev/null",
        exe,
        play_url,
        "--save-dir",
        str(run_dir),
        "--save-name",
        f"{stem}_source",
        "--thread-count",
        str(thread_count),
        "--download-retry-count",
        "8",
        "--http-request-timeout",
        "20",
        "--ffmpeg-binary-path",
        ffmpeg,
        "--log-level",
        "WARN",
        "--no-ansi-color",
    ]
    if custom_range:
        cmd.extend(["--custom-range", custom_range])

    run(
        cmd,
        display=f"+ N_m3u8DL-RE <signed-m3u8-url> --thread-count {thread_count}"
        + (f" --custom-range {custom_range}" if custom_range else ""),
    )
    candidates = [
        path
        for path in run_dir.glob("*")
        if path.is_file()
        and path.resolve() not in before
        and path.suffix.lower() in {".mp4", ".m4a", ".mkv", ".ts"}
    ]
    if not candidates:
        raise RuntimeError("N_m3u8DL-RE finished but no media file was created")
    return max(candidates, key=lambda path: path.stat().st_mtime)


def extract_audio_from_hls_with_ffmpeg(play_url: str, audio: Path, ffmpeg: str) -> None:
    run_with_retries(
        [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-rw_timeout",
            "15000000",
            "-reconnect",
            "1",
            "-reconnect_streamed",
            "1",
            "-reconnect_delay_max",
            "10",
            "-i",
            play_url,
            "-vn",
            "-acodec",
            "mp3",
            "-b:a",
            "128k",
            str(audio),
        ],
        display="+ ffmpeg <signed-m3u8-url> -vn -acodec mp3",
    )


def extract_audio_from_xiaoetong_url(
    input_value: str,
    workspace: Path,
    output_dir: Path,
    cookie_source: str,
    ffmpeg: str,
    hls_downloader: str,
    hls_thread_count: int,
    hls_custom_range: str | None,
    keep_source_video: bool,
) -> tuple[Path, str]:
    downloader_dir = workspace / "work" / "xiaoetong-video-downloader"
    parsed = parse_xiaoetong_url(input_value)
    if cookie_source in {"auto", "chrome"}:
        refreshed = refresh_cookie_from_chrome(downloader_dir, parsed["host"])
        if not refreshed and cookie_source == "chrome":
            raise RuntimeError("Could not read Xiaoetong cookies from Chrome. Open the replay in Chrome while logged in, then retry.")
    update_downloader_config(downloader_dir, input_value)
    config_path = downloader_dir / "config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    if not config.get("cookie"):
        raise RuntimeError("Downloader config has no cookie. Open the replay in Chrome while logged in, or use --refresh-cookie-from-clipboard.")

    title, play_url, quality = get_xiaoetong_play_url(config)
    stem = safe_stem(title)
    run_dir = output_dir / stem
    run_dir.mkdir(parents=True, exist_ok=True)
    audio = run_dir / f"{stem}_audio.mp3"
    print(f"Replay title: {title}")
    print(f"Quality: {quality}")

    use_n = hls_downloader in {"auto", "n-m3u8dl"}
    if use_n:
        try:
            print("Downloading replay stream with N_m3u8DL-RE concurrent fragments.")
            media = download_hls_with_n_m3u8dl(
                play_url,
                run_dir,
                stem,
                workspace,
                ffmpeg,
                hls_thread_count,
                hls_custom_range,
            )
            run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(media), "-vn", "-acodec", "mp3", "-b:a", "128k", str(audio)])
            if not keep_source_video and media.exists():
                media.unlink()
                print("Deleted temporary source media after audio extraction.")
            return audio, stem
        except Exception as exc:
            if hls_downloader == "n-m3u8dl":
                raise
            print(f"N_m3u8DL-RE failed; falling back to ffmpeg. Reason: {type(exc).__name__}")

    print("Extracting audio directly from replay stream with ffmpeg.")
    extract_audio_from_hls_with_ffmpeg(play_url, audio, ffmpeg)
    return audio, stem


def speed_audio(audio: Path, out_prefix: Path, ffmpeg: str) -> list[Path]:
    created = []
    for speed in ("1.5", "2.0"):
        out = out_prefix.with_name(out_prefix.name + f"_audio_{speed}x.mp3")
        run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(audio), "-filter:a", f"atempo={speed}", "-vn", str(out)])
        created.append(out)
    return created


def transcribe_whisper(audio: Path, out_prefix: Path, model: str, language: str) -> list[Path]:
    skill_stt = Path.home() / ".codex" / "skills" / "xiaoetong-replay-polisher" / "tools" / "stt"
    python = skill_stt / "venv" / "bin" / "python"
    model_dir = skill_stt / "models"

    helper_candidates = [
        Path.cwd() / "work" / "scripts" / "transcribe_faster_whisper.py",
        Path.home() / ".codex" / "skills" / "xiaoetong-auto-transcriber" / "scripts" / "transcribe_faster_whisper.py",
    ]
    helper = next((path for path in helper_candidates if path.exists()), None)
    if not python.exists() or helper is None:
        print("STT helper not configured; skipped raw transcription.")
        return []

    run([
        str(python),
        str(helper),
        str(audio),
        "--model",
        model,
        "--language",
        language,
        "--model-dir",
        str(model_dir),
        "--out-prefix",
        str(out_prefix) + "_raw",
    ])
    return [
        out_prefix.with_name(out_prefix.name + "_raw.json"),
        out_prefix.with_name(out_prefix.name + "_raw.srt"),
        out_prefix.with_name(out_prefix.name + "_raw.txt"),
    ]


def find_funasr_runtime(workspace: Path) -> tuple[Path, Path] | None:
    candidates = [
        workspace / "work" / "skills" / "xiaoetong-auto-transcriber",
        Path.home() / ".codex" / "skills" / "xiaoetong-auto-transcriber",
        Path.home() / ".codex" / "skills" / "bilibili-auto-transcriber",
    ]
    for skill_dir in candidates:
        python = skill_dir / "tools" / "funasr" / "venv" / "bin" / "python"
        helper = skill_dir / "scripts" / "transcribe_funasr_sensevoice.py"
        if python.exists() and helper.exists():
            return python, helper
    return None


def transcribe_funasr(audio: Path, out_prefix: Path, workspace: Path, model: str, language: str) -> list[Path]:
    runtime = find_funasr_runtime(workspace)
    if runtime is None:
        print("FunASR helper not configured; skipped raw transcription. Run scripts/bootstrap_funasr.py or use --asr-backend whisper.")
        return []
    python, helper = runtime
    funasr_prefix = out_prefix.with_name(out_prefix.name + "_funasr")
    run([
        str(python),
        str(helper),
        str(audio),
        "--model",
        model,
        "--language",
        language,
        "--out-prefix",
        str(funasr_prefix),
    ])
    created = [
        funasr_prefix.with_name(funasr_prefix.name + ".json"),
        funasr_prefix.with_name(funasr_prefix.name + ".txt"),
        funasr_prefix.with_name(funasr_prefix.name + "_simplified.txt"),
    ]
    return [path for path in created if path.exists()]


def transcribe(audio: Path, out_prefix: Path, workspace: Path, backend: str, model: str, language: str) -> list[Path]:
    if backend == "funasr":
        created = transcribe_funasr(audio, out_prefix, workspace, model, language)
        if created:
            return created
        print("Falling back to faster-whisper because FunASR did not create transcript files.")
        return transcribe_whisper(audio, out_prefix, "base", language)
    if backend == "whisper":
        return transcribe_whisper(audio, out_prefix, model, language)
    raise RuntimeError(f"Unknown ASR backend: {backend}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Xiaoetong/local media to audio and raw transcript")
    parser.add_argument("input", help="Authorized Xiaoetong URL or local media path")
    parser.add_argument("--output-dir", default="outputs")
    parser.add_argument("--workspace", default=".")
    parser.add_argument("--asr-backend", choices=["funasr", "whisper"], default="funasr")
    parser.add_argument("--model", default=None)
    parser.add_argument("--language", default="zh")
    parser.add_argument("--cookie-source", choices=["auto", "chrome", "clipboard", "config", "none"], default="auto")
    parser.add_argument("--refresh-cookie-from-clipboard", action="store_true")
    parser.add_argument("--hls-downloader", choices=["auto", "n-m3u8dl", "ffmpeg"], default="auto")
    parser.add_argument("--hls-thread-count", type=int, default=16)
    parser.add_argument("--hls-custom-range")
    parser.add_argument("--keep-source-video", action="store_true")
    args = parser.parse_args()

    workspace = Path(args.workspace).expanduser().resolve()
    if args.refresh_cookie_from_clipboard or args.cookie_source == "clipboard":
        refresh_cookie_from_clipboard(workspace / "work" / "xiaoetong-video-downloader")
    output_dir = Path(args.output_dir).expanduser()
    if not output_dir.is_absolute():
        output_dir = workspace / output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    cookie_source = "config" if args.refresh_cookie_from_clipboard else args.cookie_source
    ffmpeg = find_ffmpeg(workspace)
    input_path = Path(args.input).expanduser()
    if not input_path.exists() and args.input.startswith(("http://", "https://")):
        audio, stem = extract_audio_from_xiaoetong_url(
            args.input,
            workspace,
            output_dir,
            cookie_source,
            ffmpeg,
            args.hls_downloader,
            args.hls_thread_count,
            args.hls_custom_range,
            args.keep_source_video,
        )
        media_source = args.input
        run_dir = audio.parent
        out_prefix = run_dir / stem
    else:
        media = acquire_media(args.input, workspace, cookie_source)
        media_source = str(media)
        stem = safe_stem(media.stem)
        run_dir = output_dir / stem
        run_dir.mkdir(parents=True, exist_ok=True)
        out_prefix = run_dir / stem
        audio = extract_audio(media, out_prefix, ffmpeg)
    speed_files = speed_audio(audio, out_prefix, ffmpeg)
    asr_model = args.model or ("paraformer-zh" if args.asr_backend == "funasr" else "base")
    transcript_files = transcribe(audio, out_prefix, workspace, args.asr_backend, asr_model, args.language)

    manifest = {
        "input": args.input,
        "media": media_source,
        "audio": str(audio),
        "speed_audio": [str(path) for path in speed_files],
        "transcripts": [str(path) for path in transcript_files if path.exists()],
        "asr_backend": args.asr_backend,
        "asr_model": asr_model,
        "run_dir": str(run_dir),
    }
    manifest_path = run_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\nCreated:")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

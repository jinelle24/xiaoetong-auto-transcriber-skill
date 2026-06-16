#!/usr/bin/env python3
"""Transcribe audio with FunASR and emit plain Chinese transcript files."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import stat
import tempfile
from pathlib import Path

from funasr import AutoModel


def clean_sensevoice_text(text: str) -> str:
    text = re.sub(r"<\|[^|]+?\|>", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def to_simplified(text: str) -> str:
    try:
        from opencc import OpenCC  # type: ignore
    except Exception:
        return text
    return OpenCC("t2s").convert(text)


def normalize_chinese_spacing(text: str) -> str:
    text = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", text)
    text = re.sub(r"\s+([，。！？、；：])", r"\1", text)
    text = re.sub(r"([，。！？、；：])\s+", r"\1", text)
    return text.strip()


def normalize_result(result: object) -> list[dict]:
    if isinstance(result, dict):
        return [result]
    if isinstance(result, list):
        return [item for item in result if isinstance(item, dict)]
    return [{"text": str(result)}]


def ensure_ffmpeg_on_path() -> None:
    if shutil.which("ffmpeg"):
        return
    try:
        import imageio_ffmpeg  # type: ignore
    except Exception:
        return
    ffmpeg = Path(imageio_ffmpeg.get_ffmpeg_exe())
    wrapper_dir = Path(tempfile.mkdtemp(prefix="bilibili-ffmpeg-"))
    wrapper = wrapper_dir / "ffmpeg"
    wrapper.write_text(f'#!/usr/bin/env bash\nexec "{ffmpeg}" "$@"\n', encoding="utf-8")
    wrapper.chmod(wrapper.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    os.environ["PATH"] = str(wrapper_dir) + os.pathsep + os.environ.get("PATH", "")


def main() -> None:
    parser = argparse.ArgumentParser(description="FunASR transcription helper")
    parser.add_argument("audio")
    parser.add_argument("--model", default="paraformer-zh")
    parser.add_argument("--vad-model", default="fsmn-vad")
    parser.add_argument("--punc-model", default="")
    parser.add_argument("--language", default="zh")
    parser.add_argument("--out-prefix", required=True)
    parser.add_argument("--disable-update", action="store_true", default=True)
    args = parser.parse_args()

    audio = Path(args.audio).expanduser().resolve()
    out_prefix = Path(args.out_prefix).expanduser().resolve()
    out_prefix.parent.mkdir(parents=True, exist_ok=True)
    ensure_ffmpeg_on_path()

    if "sensevoice" in args.model.lower():
        model = AutoModel(
            model=args.model,
            vad_model=args.vad_model,
            trust_remote_code=True,
            disable_update=args.disable_update,
        )
        result = model.generate(
            input=str(audio),
            language=args.language,
            use_itn=True,
            batch_size_s=60,
            merge_vad=True,
            merge_length_s=15,
        )
    else:
        model_kwargs = {
            "model": args.model,
            "vad_model": args.vad_model,
            "disable_update": args.disable_update,
        }
        if args.punc_model:
            model_kwargs["punc_model"] = args.punc_model
        model = AutoModel(**model_kwargs)
        result = model.generate(input=str(audio), batch_size_s=60, merge_vad=True, merge_length_s=15)
    items = normalize_result(result)
    for item in items:
        if "text" in item:
            item["text"] = clean_sensevoice_text(str(item["text"]))

    text = normalize_chinese_spacing("\n".join(item.get("text", "") for item in items))
    simplified = normalize_chinese_spacing(to_simplified(text))

    out_prefix.with_name(out_prefix.name + ".json").write_text(
        json.dumps({"backend": "funasr", "model": args.model, "language": args.language, "result": items}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    out_prefix.with_name(out_prefix.name + ".txt").write_text(text + "\n", encoding="utf-8")
    out_prefix.with_name(out_prefix.name + "_simplified.txt").write_text(simplified + "\n", encoding="utf-8")
    print(out_prefix)


if __name__ == "__main__":
    main()

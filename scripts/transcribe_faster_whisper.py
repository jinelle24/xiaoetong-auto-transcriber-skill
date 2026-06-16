#!/usr/bin/env python3
import argparse
import json
from pathlib import Path

from faster_whisper import WhisperModel


def fmt_ts(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, rem = divmod(ms, 3600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("audio")
    parser.add_argument("--model", default="base")
    parser.add_argument("--language", default="zh")
    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--out-prefix", required=True)
    args = parser.parse_args()

    audio = Path(args.audio).expanduser().resolve()
    out_prefix = Path(args.out_prefix).expanduser().resolve()
    out_prefix.parent.mkdir(parents=True, exist_ok=True)

    model = WhisperModel(
        args.model,
        device="cpu",
        compute_type="int8",
        download_root=args.model_dir,
    )
    segments_iter, info = model.transcribe(
        str(audio),
        language=args.language,
        vad_filter=True,
        beam_size=5,
        best_of=5,
        condition_on_previous_text=False,
    )

    segments = []
    for seg in segments_iter:
        text = seg.text.strip()
        if not text:
            continue
        segments.append({"start": seg.start, "end": seg.end, "text": text})

    json_path = Path(str(out_prefix) + ".json")
    srt_path = Path(str(out_prefix) + ".srt")
    txt_path = Path(str(out_prefix) + ".txt")

    json_path.write_text(
        json.dumps(
            {
                "language": info.language,
                "language_probability": info.language_probability,
                "duration": info.duration,
                "segments": segments,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    srt_lines = []
    for idx, seg in enumerate(segments, start=1):
        srt_lines.append(str(idx))
        srt_lines.append(f"{fmt_ts(seg['start'])} --> {fmt_ts(seg['end'])}")
        srt_lines.append(seg["text"])
        srt_lines.append("")
    srt_path.write_text("\n".join(srt_lines), encoding="utf-8")
    txt_path.write_text(
        "\n".join(seg["text"] for seg in segments),
        encoding="utf-8",
    )

    print(out_prefix)


if __name__ == "__main__":
    main()

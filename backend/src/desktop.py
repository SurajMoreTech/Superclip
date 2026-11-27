"""Single-user desktop batch runner. Run from backend with python -m src.desktop."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sqlite3
import tempfile
import uuid


def _cuts(words, limit=3):
    """Select up to three non-overlapping speech-dense windows on the original timeline."""
    from bisect import bisect_left
    starts = [word["start"] for word in words]
    candidates = []
    for i in range(0, len(words), 6):
        stop = bisect_left(starts, starts[i] + 30000)
        end = min(words[stop - 1]["end"], starts[i] + 30000)
        if end - starts[i] >= min(12000, words[-1]["end"] - starts[0]):
            candidates.append((stop - i, starts[i], end))
    chosen = []
    for _, start, end in sorted(candidates, key=lambda c: (-c[0], c[1])):
        if all(end <= a or b <= start for a,b in chosen):
            chosen.append((start,end))
            if len(chosen) == limit:
                break
    return sorted(chosen)


def run(sources, output, use_ai=False):
    from .media.local_asr import transcribe
    from urllib.parse import urlsplit

    with sqlite3.connect(output / "history.sqlite3") as db:
        db.execute("CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, source TEXT, status TEXT, clips TEXT)")
        for source in sources:
            job = uuid.uuid4().hex
            db.execute("INSERT INTO jobs VALUES (?, ?, 'processing', '[]')", (job, source))
            db.commit()
            try:
                with tempfile.TemporaryDirectory(dir=output) as scratch:
                    scratch_path = Path(scratch)
                    if source.startswith(("https://", "http://")):
                        import yt_dlp
                        host = urlsplit(source).hostname or ""
                        if host not in {"youtu.be", "youtube.com"} and not host.endswith(".youtube.com"):
                            raise ValueError("Use a YouTube link or a local file.")
                        with yt_dlp.YoutubeDL({"noplaylist": True, "format": "best[height<=720]/best",
                                               "outtmpl": str(scratch_path / "source.%(ext)s"),
                                               "writesubtitles": True, "writeautomaticsub": True,
                                               "subtitleslangs": ["en"], "subtitlesformat": "json3"}) as ydl:
                            info = ydl.extract_info(source)
                            path = Path(ydl.prepare_filename(info))
                    else:
                        path = Path(source).resolve(strict=True)
                    words = []
                    subtitles = scratch_path / "source.en.json3"
                    if subtitles.exists():
                        for cue in json.loads(subtitles.read_text(encoding="utf-8")).get("events", []):
                            tokens = "".join(s.get("utf8", "") for s in cue.get("segs", [])).split()
                            start, duration = cue.get("tStartMs", 0), cue.get("dDurationMs", 0)
                            if tokens and duration > 0:
                                words.extend(dict(text=t, start=start+i*duration//len(tokens),
                                                  end=start+(i+1)*duration//len(tokens)) for i,t in enumerate(tokens))
                    if not words:
                        model = Path(os.environ.get("SHERPA_MODEL_DIR", "models/parakeet-int8"))
                        words = transcribe(path, model, 0)["words"]
                    words.sort(key=lambda w: w["start"])
                    target = output / job
                    target.mkdir()
                    files = []
                    windows = _cuts(words, 24 if use_ai else 3)
                    if use_ai:
                        from .desktop_gemini import rank
                        windows = rank(windows, words)
                    for idx, (start, end) in enumerate(windows, 1):
                        saved = target / f"clip-{idx}.mp4"
                        stamp = lambda ms: f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"
                        selected = [w for w in words if start <= w["start"] < end]
                        cues = []
                        for j in range(0, len(selected), 6):
                            group = selected[j:j+6]
                            cues.append(f"{len(cues)+1}\n{stamp(group[0]['start']-start)} --> {stamp(min(end,group[-1]['end'])-start)}\n"
                                        + " ".join(w["text"] for w in group))
                        (scratch_path/"captions.srt").write_text("\n\n".join(cues)+"\n", encoding="utf-8")
                        subprocess.run(["ffmpeg","-nostdin","-loglevel","error","-ss",str(start/1000),"-i",str(path.resolve()),
                                        "-t",str((end-start)/1000),"-map","0:v:0","-map","0:a:0","-vf",
                                        "scale=360:640:force_original_aspect_ratio=increase,crop=360:640,setsar=1,subtitles=captions.srt",
                                        "-c:v","libx264","-preset","veryfast","-threads","2","-pix_fmt","yuv420p",
                                        "-c:a","aac","-movflags","+faststart",str(saved)],cwd=scratch,check=True)
                        files.append(str(saved))
                    if not files:
                        raise RuntimeError("No suitable spoken passage was found.")
                    db.execute("UPDATE jobs SET status='completed', clips=? WHERE id=?", (json.dumps(files), job))
                    print(*files, sep="\n")
            except BaseException:
                db.execute("UPDATE jobs SET status='interrupted' WHERE id=?", (job,))
                raise
            finally:
                db.commit()


def main():
    parser = argparse.ArgumentParser(description="Generate Super Clip Shorts locally, one video at a time.")
    parser.add_argument("sources", nargs="+", help="Local video files or YouTube URLs, in processing order")
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[2] / "desktop-output")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    os.environ.update(TRANSCRIPTION_PROVIDER="youtube_captions_first", MEDIA_STORAGE="local", SELF_HOST="true")
    os.environ.setdefault("VIDEO_ENCODER", "libx264")
    print("Desktop mode uses speech density to choose clips. AI enhancement unavailable in this mode.")
    run(args.sources, output)


if __name__ == "__main__":
    main()

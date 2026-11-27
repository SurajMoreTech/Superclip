"""Bounded-memory English ASR using a local INT8 NeMo transducer."""

from pathlib import Path
from subprocess import DEVNULL, PIPE, Popen


def transcribe(path: Path, model_dir: Path, audio_index: int) -> dict:
    import numpy as np
    import sherpa_onnx

    names = ("encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt")
    if not all((model_dir / name).is_file() for name in names):
        raise RuntimeError("Set SHERPA_MODEL_DIR to an installed English INT8 Parakeet model directory.")
    recognizer = sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=str(model_dir / names[0]), decoder=str(model_dir / names[1]),
        joiner=str(model_dir / names[2]), tokens=str(model_dir / names[3]),
        num_threads=2, sample_rate=16000, feature_dim=80,
        model_type="nemo_transducer", provider="cpu",
    )
    words = []
    offset = 0
    sample_rate = 16000
    command = ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-map", f"0:a:{audio_index}",
               "-vn", "-ac", "1", "-ar", str(sample_rate), "-f", "s16le", "pipe:1"]
    with Popen(command, stdout=PIPE, stderr=DEVNULL) as decoder:
        try:
            pending = b""
            while True:
                raw = decoder.stdout.read(sample_rate * 2 * 24 - len(pending))
                block = pending + raw
                if not block:
                    break
                pcm = np.frombuffer(block, dtype="<i2")
                cut = len(pcm)
                if len(block) == sample_rate * 2 * 24:
                    # Split at a low-energy boundary in the final four seconds.
                    tail = pcm[-4 * sample_rate:].astype(np.float32).reshape(-1, 320)
                    cut = 20 * sample_rate + int(np.argmin(np.mean(tail * tail, axis=1))) * 320 + 160
                pending = block[cut * 2:]
                samples = pcm[:cut].astype(np.float32) / 32768
                if np.max(np.abs(samples)) >= 0.0003:
                    stream = recognizer.create_stream()
                    stream.accept_waveform(sample_rate, samples)
                    recognizer.decode_stream(stream)
                    tokens, stamps = stream.result.tokens, stream.result.timestamps
                    boundary = True
                    for i, (token, stamp) in enumerate(zip(tokens, stamps)):
                        value = token.replace("▁", " ")
                        if not value.strip():
                            boundary = True
                            continue
                        start = offset + max(0, min(cut - 1, round(stamp * sample_rate)))
                        until = stamps[i + 1] if i + 1 < len(stamps) else stamp + 0.16
                        end = offset + min(cut, max(start - offset + 16, round(until * sample_rate)))
                        start_ms, end_ms = round(start / 16), round(end / 16)
                        if not words or ((boundary or value.startswith(" ")) and any(c.isalnum() for c in value)):
                            words.append({"text": value.strip(), "start": start_ms, "end": max(start_ms + 1, end_ms),
                                          "speaker": None, "confidence": None})
                        else:
                            words[-1]["text"] += value.strip()
                            words[-1]["end"] = max(words[-1]["end"], end_ms)
                        boundary = False
                offset += cut
            if decoder.wait():
                raise RuntimeError("FFmpeg could not decode the selected audio track.")
        finally:
            if decoder.poll() is None:
                decoder.kill()
    if not words:
        raise RuntimeError("The local speech model found no English speech.")
    return {"words": words, "utterances": [], "text": " ".join(w["text"] for w in words), "language_code": "en"}

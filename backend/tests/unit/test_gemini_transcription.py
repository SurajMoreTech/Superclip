from types import SimpleNamespace

from src.config import Config
from src.media import transcription


def test_config_accepts_gemini_transcription_provider(monkeypatch):
    monkeypatch.setenv("TRANSCRIPTION_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_TRANSCRIBE_MODEL", "gemini-3.5-transcribe")

    config = Config()

    assert config.transcription_provider == "gemini"
    assert config.gemini_transcription_model == "gemini-3.5-transcribe"


def test_config_accepts_youtube_captions_first_provider(monkeypatch):
    monkeypatch.setenv("TRANSCRIPTION_PROVIDER", "youtube_captions_first")

    assert Config().transcription_provider == "youtube_captions_first"


def test_gemini_word_annotations_keep_timestamp_offsets():
    response = SimpleNamespace(
        steps=[
            SimpleNamespace(
                content=[
                    SimpleNamespace(
                        annotations=[
                            SimpleNamespace(
                                type="word_info",
                                text="Hello",
                                start_offset="0.100s",
                                end_offset="0.400s",
                                speaker=None,
                            ),
                            SimpleNamespace(
                                type="word_info",
                                text="world.",
                                start_offset="0.500s",
                                end_offset="0.800s",
                                speaker=None,
                            ),
                        ]
                    )
                ]
            )
        ]
    )

    transcript = transcription._gemini_transcript_data(response, offset_ms=30_000)

    assert transcript["text"] == "Hello world."
    assert [(word["start"], word["end"]) for word in transcript["words"]] == [
        (30_100, 30_400),
        (30_500, 30_800),
    ]
    assert transcript["utterances"][0]["start"] == 30_100
    assert transcript["utterances"][0]["end"] == 30_800


def test_youtube_vtt_creates_deduplicated_approximate_word_timings():
    transcript = transcription._youtube_vtt_to_transcript_data("""WEBVTT

00:00:01.000 --> 00:00:03.000
<c>Hello world</c>

00:00:02.500 --> 00:00:04.500
<c>world again</c>
""")

    assert transcript["text"] == "Hello world again"
    assert [word["text"] for word in transcript["words"]] == ["Hello", "world", "again"]
    assert transcript["words"][0]["start"] == 1000
    assert transcript["words"][-1]["end"] == 4500

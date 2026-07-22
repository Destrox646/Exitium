"""Audio transcription using faster-whisper."""

import os
import ffmpeg
from faster_whisper import WhisperModel
from config import WHISPER_MODEL, TEMP_DIR

_model = None


def get_model():
    """Load faster-whisper model (cached)."""
    global _model
    if _model is None:
        _model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
    return _model


def extract_audio(video_path, callback=None):
    """Extract audio track from video as WAV for Whisper."""
    audio_path = os.path.join(TEMP_DIR, "audio.wav")

    if callback:
        callback({"status": "extracting_audio", "percent": 0})

    (
        ffmpeg
        .input(video_path)
        .output(audio_path, acodec="pcm_s16le", ar=16000, ac=1)
        .overwrite_output()
        .run(quiet=True)
    )

    if callback:
        callback({"status": "extracting_audio", "percent": 100})

    return audio_path


def transcribe(video_path, callback=None):
    """Transcribe video audio. Returns segments with timestamps."""
    audio_path = extract_audio(video_path, callback)

    if callback:
        callback({"status": "transcribing", "percent": 0})

    model = get_model()
    segments_gen, info = model.transcribe(
        audio_path,
        beam_size=5,
        language="en",
        word_timestamps=True,
        vad_filter=True,
        vad_parameters=dict(
            min_silence_duration_ms=500,
            speech_pad_ms=200,
        ),
    )

    segments = []
    full_text_parts = []
    for i, seg in enumerate(segments_gen):
        words = []
        if seg.words:
            words = [
                {"word": w.word, "start": w.start, "end": w.end}
                for w in seg.words
            ]

        segments.append({
            "id": i,
            "start": seg.start,
            "end": seg.end,
            "text": seg.text.strip(),
            "words": words,
        })
        full_text_parts.append(seg.text.strip())

        if callback and i % 10 == 0:
            callback({
                "status": "transcribing",
                "percent": min(90, int(seg.end / (info.duration or 1) * 90)),
            })

    if callback:
        callback({"status": "transcribing", "percent": 100})

    return {
        "text": " ".join(full_text_parts),
        "language": info.language,
        "segments": segments,
    }

"""Smart video cutter - removes silence and dead air."""

import os
import subprocess
import ffmpeg
from config import (
    TEMP_DIR, SILENCE_THRESHOLD_DB, MIN_SILENCE_DURATION,
    MIN_SPEECH_DURATION, KEEP_PADDING
)


def detect_silence(video_path, callback=None, silence_threshold_db=None, min_silence_duration=None):
    """Detect silent regions in video audio using ffmpeg silencedetect."""
    if callback:
        callback({"status": "analyzing_audio", "percent": 0})

    threshold = silence_threshold_db if silence_threshold_db is not None else SILENCE_THRESHOLD_DB
    duration = min_silence_duration if min_silence_duration is not None else MIN_SILENCE_DURATION

    cmd = [
        "ffmpeg", "-i", video_path, "-af",
        f"silencedetect=noise={threshold}dB:d={duration}",
        "-f", "null", "-"
    ]

    result = subprocess.run(
        cmd, capture_output=True, text=True, timeout=300
    )

    # Parse silence regions from stderr
    silence_regions = []
    lines = result.stderr.split("\n")
    silence_start = None

    for line in lines:
        if "silence_start:" in line:
            try:
                start_str = line.split("silence_start:")[1].strip().split()[0]
                silence_start = float(start_str)
            except (ValueError, IndexError):
                continue
        elif "silence_end:" in line and silence_start is not None:
            try:
                parts = line.split("silence_end:")[1].strip().split()
                silence_end = float(parts[0])
                silence_regions.append({
                    "start": silence_start,
                    "end": silence_end,
                    "duration": silence_end - silence_start,
                })
                silence_start = None
            except (ValueError, IndexError):
                continue

    if callback:
        callback({
            "status": "analyzing_audio",
            "percent": 100,
            "silence_count": len(silence_regions),
        })

    return silence_regions


def get_speech_segments(transcription_segments, silence_regions, video_duration, keep_padding=None):
    """Combine transcription and silence data to identify keep-worthy segments.

    Returns list of {start, end} segments to keep.
    """
    padding = keep_padding if keep_padding is not None else KEEP_PADDING

    if not transcription_segments:
        # No speech detected - keep nothing
        return []

    # Build speech regions from transcription
    speech_regions = []
    for seg in transcription_segments:
        if len(seg["text"].strip()) < 2:
            continue
        speech_regions.append({
            "start": max(0, seg["start"] - padding),
            "end": min(video_duration, seg["end"] + padding),
        })

    if not speech_regions:
        return []

    # Merge overlapping speech regions
    merged = [speech_regions[0]]
    for region in speech_regions[1:]:
        if region["start"] <= merged[-1]["end"] + 0.5:
            merged[-1]["end"] = max(merged[-1]["end"], region["end"])
        else:
            merged.append(region)

    # Remove speech segments that are too short
    filtered = [
        seg for seg in merged
        if (seg["end"] - seg["start"]) >= MIN_SPEECH_DURATION
    ]

    return filtered


def get_video_duration(video_path):
    """Get video duration in seconds."""
    probe = ffmpeg.probe(video_path)
    return float(probe["format"]["duration"])


def cut_and_concat(video_path, segments, output_path, callback=None):
    """Cut video to keep only specified segments and concatenate."""
    if callback:
        callback({"status": "cutting", "percent": 0})

    if not segments:
        # Nothing to keep - copy as-is
        ffmpeg.input(video_path).output(output_path).overwrite_output().run(quiet=True)
        if callback:
            callback({"status": "cutting", "percent": 100})
        return output_path

    # Create temporary segment files
    segment_files = []
    total = len(segments)

    for i, seg in enumerate(segments):
        seg_path = os.path.join(TEMP_DIR, f"seg_{i:04d}.mp4")
        segment_files.append(seg_path)

        (
            ffmpeg
            .input(video_path, ss=seg["start"], to=seg["end"])
            .output(seg_path, c="copy")
            .overwrite_output()
            .run(quiet=True)
        )

        if callback:
            callback({
                "status": "cutting",
                "percent": round((i + 1) / total * 70),
            })

    # Concatenate segments
    if callback:
        callback({"status": "concatenating", "percent": 70})

    if len(segment_files) == 1:
        ffmpeg.input(segment_files[0]).output(output_path).overwrite_output().run(quiet=True)
    else:
        concat_file = os.path.join(TEMP_DIR, "concat.txt")
        with open(concat_file, "w") as f:
            for sf in segment_files:
                f.write(f"file '{sf}'\n")

        (
            ffmpeg
            .input(concat_file, format="concat", safe=0)
            .output(output_path, c="copy")
            .overwrite_output()
            .run(quiet=True)
        )

    # Cleanup temp segments
    for sf in segment_files:
        try:
            os.remove(sf)
        except OSError:
            pass

    if callback:
        callback({"status": "cutting", "percent": 100})

    return output_path


def smart_cut(video_path, transcription_segments, callback=None, cut_settings=None):
    """Main entry: detect silence, identify speech, cut video.

    Returns: (output_path, segments_kept, new_duration)
    """
    settings = cut_settings or {}

    # Step 1: Detect silence
    silence_regions = detect_silence(
        video_path, callback,
        silence_threshold_db=settings.get("silence_threshold_db"),
        min_silence_duration=settings.get("min_silence_duration"),
    )

    # Step 2: Get video duration
    duration = get_video_duration(video_path)

    # Step 3: Identify speech segments to keep
    keep_segments = get_speech_segments(
        transcription_segments, silence_regions, duration,
        keep_padding=settings.get("keep_padding"),
    )

    if callback:
        callback({
            "status": "planning",
            "segments_to_keep": len(keep_segments),
            "original_duration": round(duration, 1),
            "silence_regions_found": len(silence_regions),
        })

    # Step 4: Cut and concatenate
    output_path = os.path.join(TEMP_DIR, "cut_video.mp4")
    cut_and_concat(video_path, keep_segments, output_path, callback)

    # Get new duration
    new_duration = get_video_duration(output_path)

    return output_path, keep_segments, new_duration

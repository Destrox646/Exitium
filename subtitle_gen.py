"""Subtitle generation and burning into video."""

import os
import subprocess
from config import (
    TEMP_DIR, OUTPUT_DIR,
    DEFAULT_SUBTITLE_FONT_SIZE,
    DEFAULT_SUBTITLE_OUTLINE_COLOR,
    DEFAULT_SUBTITLE_OUTLINE_WIDTH,
    DEFAULT_SUBTITLE_BG_OPACITY,
)


def format_timestamp(seconds):
    """Convert seconds to SRT timestamp format."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def generate_srt(segments, output_path=None):
    """Generate SRT subtitle file from transcription segments."""
    if output_path is None:
        output_path = os.path.join(TEMP_DIR, "subtitles.srt")

    with open(output_path, "w", encoding="utf-8") as f:
        for i, seg in enumerate(segments, 1):
            start = format_timestamp(seg["start"])
            end = format_timestamp(seg["end"])
            text = seg["text"].strip()
            if text:
                f.write(f"{i}\n{start} --> {end}\n{text}\n\n")

    return output_path


def generate_ass(segments, output_path=None, font_size=None, position=None,
                  font_name=None, bold=False, italic=False,
                  font_color=None, outline_color=None, outline_width=None,
                  shadow=True, bg_box=False, bg_opacity=None):
    """Generate ASS subtitle file with styling."""
    if output_path is None:
        output_path = os.path.join(TEMP_DIR, "subtitles.ass")
    if font_size is None:
        font_size = DEFAULT_SUBTITLE_FONT_SIZE
    if font_name is None:
        font_name = "Arial"
    if font_color is None:
        font_color = DEFAULT_SUBTITLE_FONT_COLOR
    if outline_color is None:
        outline_color = DEFAULT_SUBTITLE_OUTLINE_COLOR
    if outline_width is None:
        outline_width = DEFAULT_SUBTITLE_OUTLINE_WIDTH
    if bg_opacity is None:
        bg_opacity = DEFAULT_SUBTITLE_BG_OPACITY

    # ASS alignment: 2=bottom, 5=center, 8=top
    pos_map = {"bottom": 2, "center": 5, "top": 8}
    alignment = pos_map.get(position, 2)
    margin_v = 40 if position != "center" else 0

    # Bold/Italic flags (-1 = on, 0 = off in ASS)
    bold_val = -1 if bold else 0
    italic_val = -1 if italic else 0

    # Shadow: 0 or 1
    shadow_val = 1 if shadow else 0

    # BorderStyle: 1 = outline+shadow, 3 = opaque box
    border_style = 3 if bg_box else 1

    # BackColour with opacity (ASS format is &HAABBGGRR where AA is opacity)
    opacity_hex = format(int((1 - bg_opacity) * 255), '02X')
    back_color = f"&H{opacity_hex}000000"

    # ASS header with styling
    header = f"""[Script Info]
Title: Exitium Subtitles
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},{font_size},{font_color},&H000000FF,{outline_color},{back_color},{bold_val},{italic_val},0,0,100,100,0,0,{border_style},{outline_width},{shadow_val},{alignment},20,20,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    def ass_time(seconds):
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = seconds % 60
        return f"{h}:{m:02d}:{s:05.2f}"

    events = []
    for seg in segments:
        text = seg["text"].strip().replace("\n", "\\N")
        if text:
            start = ass_time(seg["start"])
            end = ass_time(seg["end"])
            events.append(
                f"Dialogue: 0,{start},{end},Default,,0,0,0,,{text}"
            )

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(header)
        f.write("\n".join(events))
        f.write("\n")

    return output_path


def burn_subtitles(video_path, subtitle_path, output_path=None, callback=None):
    """Burn subtitles into video using ffmpeg subprocess."""
    if output_path is None:
        title = os.path.splitext(os.path.basename(video_path))[0]
        output_path = os.path.join(OUTPUT_DIR, f"{title}_subtitled.mp4")

    if callback:
        callback({"status": "burning_subtitles", "percent": 0})

    # Use subprocess for reliable path handling on Windows
    # ffmpeg subtitle filters need forward-slash paths with colons escaped
    sub_escaped = subtitle_path.replace("\\", "/").replace(":", "\\:")
    vf = f"subtitles='{sub_escaped}'" if subtitle_path.endswith(".srt") else f"ass='{sub_escaped}'"

    cmd = ["ffmpeg", "-i", video_path, "-vf", vf, "-c:a", "copy", output_path, "-y"]
    subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=600)

    if callback:
        callback({"status": "burning_subtitles", "percent": 100})

    return output_path


def generate_and_burn(video_path, segments, subtitle_style="default",
                      font_size=None, position=None, output_path=None, callback=None,
                      font_name=None, bold=False, italic=False,
                      font_color=None, outline_color=None, outline_width=None,
                      shadow=True, bg_box=False, bg_opacity=None):
    """Generate subtitles and burn into video. Returns output path."""
    # Generate subtitle file
    if callback:
        callback({"status": "generating_subtitles", "percent": 0})

    sub_path = generate_ass(
        segments, font_size=font_size, position=position,
        font_name=font_name, bold=bold, italic=italic,
        font_color=font_color, outline_color=outline_color,
        outline_width=outline_width, shadow=shadow,
        bg_box=bg_box, bg_opacity=bg_opacity,
    )

    if callback:
        callback({"status": "generating_subtitles", "percent": 100})

    # Burn into video
    return burn_subtitles(video_path, sub_path, output_path, callback)

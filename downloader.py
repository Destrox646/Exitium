"""Video downloader using yt-dlp."""

import os
import re
import yt_dlp
from config import DOWNLOADS_DIR, DOWNLOAD_FORMAT, VIDEO_QUALITY_PRESETS, AUDIO_QUALITY_PRESETS


class DownloadProgress:
    def __init__(self):
        self.status = "idle"
        self.percent = 0.0
        self.speed = ""
        self.eta = ""
        self.filename = ""
        self.total_bytes = 0
        self.downloaded_bytes = 0


def progress_hook(d, callback=None):
    """Process yt-dlp progress updates."""
    if d["status"] == "downloading":
        total = d.get("total_bytes") or d.get("total_bytes_estimate", 0)
        downloaded = d.get("downloaded_bytes", 0)
        percent = (downloaded / total * 100) if total > 0 else 0
        speed = d.get("_speed_str", "")
        eta = d.get("_eta_str", "")
        if callback:
            callback({
                "status": "downloading",
                "percent": round(percent, 1),
                "speed": speed,
                "eta": eta,
                "filename": os.path.basename(d.get("filename", "")),
            })
    elif d["status"] == "finished":
        if callback:
            callback({
                "status": "processing",
                "percent": 100,
                "filename": os.path.basename(d.get("filename", "")),
            })


def download_video(url, callback=None, video_quality="Best", audio_quality="Best", output_dir=None):
    """Download video from URL. Returns path to downloaded file."""
    dl_dir = output_dir or DOWNLOADS_DIR
    os.makedirs(dl_dir, exist_ok=True)
    output_template = os.path.join(dl_dir, "%(title)s.%(ext)s")

    fmt = VIDEO_QUALITY_PRESETS.get(video_quality, DOWNLOAD_FORMAT)
    audio_br = AUDIO_QUALITY_PRESETS.get(audio_quality, 0)

    ydl_opts = {
        "format": fmt,
        "outtmpl": output_template,
        "merge_output_format": "mp4",
        "progress_hooks": [lambda d: progress_hook(d, callback)],
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "postprocessors": [{
            "key": "FFmpegVideoConvertor",
            "preferedformat": "mp4",
        }],
    }

    if audio_br > 0:
        ydl_opts["postprocessors"].append({
            "key": "FFmpegVideoConvertor",
            "preferedformat": "mp4",
        })
        ydl_opts["audioquality"] = audio_br

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)
        # Ensure mp4 extension
        if not filename.endswith(".mp4"):
            filename = os.path.splitext(filename)[0] + ".mp4"

    return filename


def get_video_info(url):
    """Extract video metadata without downloading."""
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)

    return {
        "title": info.get("title", "Unknown"),
        "duration": info.get("duration", 0),
        "uploader": info.get("uploader", "Unknown"),
        "view_count": info.get("view_count", 0),
        "description": info.get("description", "")[:200],
        "thumbnail": info.get("thumbnail", ""),
        "filesize_approx": info.get("filesize_approx", 0),
    }

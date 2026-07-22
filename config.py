import os

APP_NAME = "Exitium"
VERSION = "1.0.0"

# Directories
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOWNLOADS_DIR = os.path.join(BASE_DIR, "downloads")
TEMP_DIR = os.path.join(BASE_DIR, "temp")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")

for d in [DOWNLOADS_DIR, TEMP_DIR, OUTPUT_DIR]:
    os.makedirs(d, exist_ok=True)

# Video download settings
DOWNLOAD_FORMAT = "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best"
MAX_FILESIZE_MB = 2000

# Quality presets
VIDEO_QUALITY_PRESETS = {
    "Best": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
    "1080p": "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080][ext=mp4]/best",
    "720p": "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]/best",
    "480p": "bestvideo[height<=480][ext=mp4]+bestaudio[ext=m4a]/best[height<=480][ext=mp4]/best",
    "360p": "bestvideo[height<=360][ext=mp4]+bestaudio[ext=m4a]/best[height<=360][ext=mp4]/best",
}

AUDIO_QUALITY_PRESETS = {
    "Best": 0,    # 0 = best available
    "192 kbps": 192,
    "128 kbps": 128,
    "64 kbps": 64,
}

# Whisper settings
WHISPER_MODEL = "base"  # tiny, base, small, medium, large

# Smart cut settings
SILENCE_THRESHOLD_DB = -35      # dB below which is considered silence
MIN_SILENCE_DURATION = 1.5      # seconds of silence to consider cutting
MIN_SPEECH_DURATION = 0.3       # ignore speech shorter than this
KEEP_PADDING = 0.15             # seconds of padding around speech segments

# Subtitle defaults
DEFAULT_SUBTITLE_FONT_SIZE = 24
DEFAULT_SUBTITLE_FONT_COLOR = "&HFFFFFF"  # ASS format white
DEFAULT_SUBTITLE_OUTLINE_COLOR = "&H000000"
DEFAULT_SUBTITLE_OUTLINE_WIDTH = 2
DEFAULT_SUBTITLE_POSITION = "bottom"  # bottom, center, top
DEFAULT_SUBTITLE_BG_OPACITY = 0.6

SUBTITLE_FONTS = [
    "Arial", "Calibri", "Consolas", "Courier New", "Georgia",
    "Impact", "Lucida Console", "Segoe UI", "Tahoma", "Times New Roman",
    "Trebuchet MS", "Verdana",
]

SUBTITLE_COLOR_PRESETS = {
    "White": "&H00FFFFFF",
    "Yellow": "&H0000FFFF",
    "Cyan": "&H00FFFF00",
    "Green": "&H0000FF00",
    "Red": "&H000000FF",
    "Orange": "&H000080FF",
}

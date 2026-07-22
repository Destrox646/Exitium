"""Pipeline orchestrator - chains download, cut, transcribe, subtitle."""

import os
import threading
import traceback
from downloader import download_video, get_video_info
from transcriber import transcribe
from smart_cutter import smart_cut
from subtitle_gen import generate_srt, generate_and_burn
from config import OUTPUT_DIR, TEMP_DIR


class Pipeline:
    """Manages the full Exitium processing pipeline."""

    STAGES = [
        "idle",
        "downloading",
        "analyzing_audio",
        "transcribing",
        "planning",
        "cutting",
        "concatenating",
        "generating_subtitles",
        "burning_subtitles",
        "complete",
        "error",
    ]

    def __init__(self):
        self.status = "idle"
        self.percent = 0
        self.message = ""
        self.video_path = None
        self.video_info = None
        self.transcription = None
        self.cut_segments = None
        self.output_path = None
        self.error = None
        self._thread = None
        self._callbacks = []

    def on_update(self, callback):
        """Register a callback for status updates."""
        self._callbacks.append(callback)

    def _notify(self, data):
        """Notify all registered callbacks."""
        self.status = data.get("status", self.status)
        self.percent = data.get("percent", self.percent)
        self.message = data.get("message", "")
        for cb in self._callbacks:
            try:
                cb(data)
            except Exception:
                pass

    def process(self, url, subtitle_style="default", font_size=None, position=None,
                cut_settings=None, video_quality="Best", audio_quality="Best", output_dir=None,
                font_name=None, bold=False, italic=False,
                font_color=None, outline_color=None, outline_width=None,
                shadow=True, bg_box=False, bg_opacity=None):
        """Run the full pipeline. Blocks until complete."""
        self._notify({"status": "starting", "percent": 0, "message": "Starting..."})

        try:
            # Stage 1: Download
            self._notify({
                "status": "downloading",
                "percent": 0,
                "message": "Downloading video...",
            })

            def dl_callback(data):
                self._notify(data)

            self.video_path = download_video(
                url, callback=dl_callback,
                video_quality=video_quality, audio_quality=audio_quality,
                output_dir=output_dir,
            )

            self._notify({
                "status": "downloading",
                "percent": 100,
                "message": "Download complete.",
            })

            # Stage 2: Transcribe (needed before cutting to identify speech)
            self._notify({
                "status": "transcribing",
                "percent": 0,
                "message": "Transcribing audio...",
            })

            def tr_callback(data):
                self._notify(data)

            self.transcription = transcribe(self.video_path, callback=tr_callback)

            self._notify({
                "status": "transcribing",
                "percent": 100,
                "message": f"Transcribed {len(self.transcription['segments'])} segments.",
            })

            # Stage 3: Smart cut
            self._notify({
                "status": "analyzing_audio",
                "percent": 0,
                "message": "Analyzing audio for silence...",
            })

            def cut_callback(data):
                self._notify(data)

            cut_path, self.cut_segments, new_duration = smart_cut(
                self.video_path,
                self.transcription["segments"],
                callback=cut_callback,
                cut_settings=cut_settings,
            )

            self._notify({
                "status": "cutting",
                "percent": 100,
                "message": f"Cut to {new_duration:.1f}s ({len(self.cut_segments)} segments kept).",
            })

            # Stage 4: Re-transcribe cut video for accurate timestamps
            self._notify({
                "status": "transcribing",
                "percent": 0,
                "message": "Re-transcribing cut video...",
            })

            self.transcription = transcribe(cut_path, callback=tr_callback)

            # Stage 5: Generate SRT (always save a standalone copy)
            srt_path = generate_srt(self.transcription["segments"])

            # Stage 6: Burn subtitles into final video
            final_dir = output_dir or OUTPUT_DIR
            os.makedirs(final_dir, exist_ok=True)
            title = os.path.splitext(os.path.basename(self.video_path))[0]
            self.output_path = os.path.join(final_dir, f"{title}_final.mp4")

            self._notify({
                "status": "burning_subtitles",
                "percent": 0,
                "message": "Burning subtitles into video...",
            })

            def sub_callback(data):
                self._notify(data)

            self.output_path = generate_and_burn(
                cut_path,
                self.transcription["segments"],
                subtitle_style=subtitle_style,
                font_size=font_size,
                position=position,
                output_path=self.output_path,
                callback=sub_callback,
                font_name=font_name, bold=bold, italic=italic,
                font_color=font_color, outline_color=outline_color,
                outline_width=outline_width, shadow=shadow,
                bg_box=bg_box, bg_opacity=bg_opacity,
            )

            # Also save SRT alongside output
            srt_output = os.path.splitext(self.output_path)[0] + ".srt"
            generate_srt(self.transcription["segments"], srt_output)

            self._notify({
                "status": "complete",
                "percent": 100,
                "message": f"Done! Saved to {self.output_path}",
                "output_path": self.output_path,
                "srt_path": srt_output,
            })

        except Exception as e:
            self.error = str(e)
            self._notify({
                "status": "error",
                "percent": 0,
                "message": f"Error: {e}",
                "traceback": traceback.format_exc(),
            })

    def start(self, url, subtitle_style="default", font_size=None, position=None,
              cut_settings=None, video_quality="Best", audio_quality="Best", output_dir=None,
              font_name=None, bold=False, italic=False,
              font_color=None, outline_color=None, outline_width=None,
              shadow=True, bg_box=False, bg_opacity=None):
        """Run pipeline in background thread."""
        if self._thread and self._thread.is_alive():
            return False

        self._thread = threading.Thread(
            target=self.process,
            args=(url, subtitle_style, font_size, position, cut_settings,
                  video_quality, audio_quality, output_dir,
                  font_name, bold, italic, font_color, outline_color,
                  outline_width, shadow, bg_box, bg_opacity),
            daemon=True,
        )
        self._thread.start()
        return True

    def is_running(self):
        return self._thread is not None and self._thread.is_alive()

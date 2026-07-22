"""Exitium - Video Download, Smart Cut, Transcribe & Subtitle Sync."""

import os
import sys
import time
import threading
import customtkinter as ctk
from tkinter import filedialog, messagebox
from config import (
    APP_NAME, VERSION, OUTPUT_DIR, DOWNLOADS_DIR,
    VIDEO_QUALITY_PRESETS, AUDIO_QUALITY_PRESETS,
    SUBTITLE_FONTS, SUBTITLE_COLOR_PRESETS,
)
from pipeline import Pipeline


# ─── Theme ────────────────────────────────────────────────────────────────────

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

# Exitium palette
BG = "#08080E"
SURFACE = "#0E0E18"
SURFACE_2 = "#141422"
ACCENT = "#FF2D2D"      # destructive red
ACCENT_DIM = "#991C1C"
CYAN = "#00E5FF"
GREEN = "#00FF88"
YELLOW = "#FFD700"
TEXT = "#E0E0F0"
TEXT_DIM = "#6B6B80"
BORDER = "#1E1E30"
INPUT_BG = "#12121E"

# Fonts
FONT_TITLE = ("Consolas", 28, "bold")
FONT_H2 = ("Consolas", 14, "bold")
FONT_BODY = ("Segoe UI", 13)
FONT_MONO = ("Consolas", 11)
FONT_SMALL = ("Segoe UI", 11)


# ─── Collapsible Section Widget ───────────────────────────────────────────────

class CollapsibleSection(ctk.CTkFrame):
    """A section with a clickable header that toggles content visibility."""

    def __init__(self, master, title, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self._expanded = True

        # Header bar
        self._header = ctk.CTkFrame(self, fg_color="transparent")
        self._header.pack(fill="x")

        self._arrow_label = ctk.CTkLabel(
            self._header, text="▼", width=16, font=("Consolas", 10),
            text_color=TEXT_DIM
        )
        self._arrow_label.pack(side="left")

        self._title_label = ctk.CTkLabel(
            self._header, text=title,
            font=("Consolas", 10, "bold"), text_color=TEXT_DIM, anchor="w"
        )
        self._title_label.pack(side="left", padx=(2, 0))

        # Make header clickable
        for widget in (self._header, self._arrow_label, self._title_label):
            widget.bind("<Button-1>", lambda e: self.toggle())
            widget.configure(cursor="hand2")

        # Content container
        self._content = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=4)
        self._content.pack(fill="x", pady=(4, 0))

    @property
    def content_frame(self):
        """Access the inner frame to pack child widgets."""
        return self._content

    def toggle(self):
        """Toggle visibility of the content."""
        if self._expanded:
            self._content.pack_forget()
            self._arrow_label.configure(text="▶")
            self._expanded = False
        else:
            self._content.pack(fill="x", pady=(4, 0))
            self._arrow_label.configure(text="▼")
            self._expanded = True


# ─── Pipeline Stage Widget ────────────────────────────────────────────────────

class StageIndicator(ctk.CTkFrame):
    """Single pipeline stage: icon + label + progress bar."""

    STAGE_LABELS = {
        "downloading": "Download",
        "analyzing_audio": "Analyze",
        "transcribing": "Transcribe",
        "planning": "Plan Cuts",
        "cutting": "Smart Cut",
        "concatenating": "Concat",
        "generating_subtitles": "Gen Subs",
        "burning_subtitles": "Burn Subs",
        "complete": "Complete",
        "error": "Error",
    }

    def __init__(self, master, stage_id, label, **kwargs):
        super().__init__(master, fg_color=SURFACE, corner_radius=4, **kwargs)
        self.stage_id = stage_id
        self._active = False
        self._done = False

        # Icon
        self._icon = ctk.CTkLabel(
            self, text="○", width=20, font=("Consolas", 14),
            text_color=TEXT_DIM
        )
        self._icon.pack(side="left", padx=(8, 4), pady=6)

        # Label
        self._label = ctk.CTkLabel(
            self, text=label, width=100, anchor="w",
            font=FONT_SMALL, text_color=TEXT_DIM
        )
        self._label.pack(side="left", padx=4, pady=6)

        # Progress bar
        self._bar_frame = ctk.CTkFrame(
            self, fg_color=SURFACE_2, height=8, corner_radius=2
        )
        self._bar_frame.pack(side="left", fill="x", expand=True, padx=8, pady=6)

        self._bar_fill = ctk.CTkFrame(
            self._bar_frame, fg_color=ACCENT, height=8, corner_radius=2, width=0
        )
        self._bar_fill.place(relx=0, rely=0, relheight=1.0, relwidth=0)

        # Percent label
        self._pct = ctk.CTkLabel(
            self, text="--", width=40, anchor="e",
            font=FONT_MONO, text_color=TEXT_DIM
        )
        self._pct.pack(side="right", padx=(4, 8), pady=6)

    def set_progress(self, percent):
        """Update progress bar (0-100)."""
        pct = max(0, min(100, percent))
        self._bar_fill.place(relx=0, rely=0, relheight=1.0, relwidth=pct / 100)
        self._pct.configure(text=f"{pct:.0f}%")

    def set_active(self):
        """Mark stage as active."""
        self._active = True
        self._done = False
        self._icon.configure(text="▸", text_color=ACCENT)
        self._label.configure(text_color=TEXT)
        self._bar_fill.configure(fg_color=ACCENT)
        self.configure(fg_color="#1A0A0A")

    def set_done(self):
        """Mark stage as complete."""
        self._active = False
        self._done = True
        self._icon.configure(text="■", text_color=GREEN)
        self._label.configure(text_color=GREEN)
        self._bar_fill.configure(fg_color=GREEN)
        self.set_progress(100)
        self.configure(fg_color=SURFACE)

    def set_error(self):
        """Mark stage as error."""
        self._active = False
        self._icon.configure(text="✕", text_color=ACCENT)
        self._label.configure(text_color=ACCENT)
        self._bar_fill.configure(fg_color=ACCENT)
        self.configure(fg_color="#1A0808")

    def reset(self):
        """Reset to waiting state."""
        self._active = False
        self._done = False
        self._icon.configure(text="○", text_color=TEXT_DIM)
        self._label.configure(text_color=TEXT_DIM)
        self._bar_fill.configure(fg_color=ACCENT)
        self.set_progress(0)
        self.configure(fg_color=SURFACE)


# ─── Terminal Log Widget ──────────────────────────────────────────────────────

class TerminalLog(ctk.CTkTextbox):
    """Scrolling terminal-style log output."""

    def __init__(self, master, **kwargs):
        super().__init__(
            master,
            fg_color="#06060C",
            text_color=GREEN,
            font=FONT_MONO,
            border_width=1,
            border_color=BORDER,
            corner_radius=4,
            wrap="word",
            state="disabled",
            **kwargs,
        )

    def log(self, message, color=None):
        """Append a log line with timestamp."""
        timestamp = time.strftime("%H:%M:%S")
        line = f"[{timestamp}] {message}\n"

        self.configure(state="normal")
        self.insert("end", line)
        self.see("end")
        self.configure(state="disabled")

        if color:
            # Apply color to the last line
            line_num = int(self.index("end-1c").split(".")[0])
            start = f"{line_num}.0"
            end = f"{line_num}.end"
            self.tag_add(color, start, end)
            self.tag_config(color, foreground=color)

    def clear(self):
        self.configure(state="normal")
        self.delete("1.0", "end")
        self.configure(state="disabled")


# ─── Main Application ─────────────────────────────────────────────────────────

class ExitiumApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title(f"{APP_NAME} v{VERSION}")
        self.geometry("900x780")
        self.minsize(800, 650)
        self.configure(fg_color=BG)

        # Center on screen
        self.update_idletasks()
        w = self.winfo_width()
        h = self.winfo_height()
        x = (self.winfo_screenwidth() // 2) - (w // 2)
        y = (self.winfo_screenheight() // 2) - (h // 2)
        self.geometry(f"+{x}+{y}")

        self.pipeline = Pipeline()
        self.pipeline.on_update(self._on_pipeline_update)

        self._build_ui()

    def _build_ui(self):
        # ── Header ────────────────────────────────────────────────────────
        header = ctk.CTkFrame(self, fg_color=BG, height=80)
        header.pack(fill="x", padx=20, pady=(16, 0))

        # Title with decorative bars
        title_frame = ctk.CTkFrame(header, fg_color=BG)
        title_frame.pack(anchor="w")

        ctk.CTkLabel(
            title_frame, text="██████",
            font=("Consolas", 10), text_color=ACCENT
        ).pack(side="left")

        ctk.CTkLabel(
            title_frame, text=f"  {APP_NAME.upper()}",
            font=FONT_TITLE, text_color=TEXT
        ).pack(side="left")

        ctk.CTkLabel(
            title_frame, text=f"  v{VERSION}",
            font=("Consolas", 10), text_color=TEXT_DIM
        ).pack(side="left", padx=(4, 0), pady=(12, 0))

        ctk.CTkLabel(
            header, text="Download  ·  Smart Cut  ·  Transcribe  ·  Subtitle Sync",
            font=FONT_SMALL, text_color=TEXT_DIM
        ).pack(anchor="w", pady=(2, 0))

        # ── URL Input ─────────────────────────────────────────────────────
        input_frame = ctk.CTkFrame(self, fg_color=BG)
        input_frame.pack(fill="x", padx=20, pady=(16, 0))

        self.url_entry = ctk.CTkEntry(
            input_frame,
            placeholder_text="Paste video URL here...",
            height=44,
            font=FONT_BODY,
            fg_color=INPUT_BG,
            border_width=1,
            border_color=BORDER,
            corner_radius=4,
            text_color=TEXT,
            placeholder_text_color=TEXT_DIM,
        )
        self.url_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.url_entry.bind("<Return>", lambda e: self._start_processing())

        self.go_btn = ctk.CTkButton(
            input_frame,
            text="▶  PROCESS",
            width=130,
            height=44,
            font=("Consolas", 13, "bold"),
            fg_color=ACCENT,
            hover_color="#CC2424",
            corner_radius=4,
            command=self._start_processing,
        )
        self.go_btn.pack(side="right")

        # ── Video Info ────────────────────────────────────────────────────
        self.info_frame = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=4)
        self.info_frame.pack(fill="x", padx=20, pady=(12, 0))

        self.info_title = ctk.CTkLabel(
            self.info_frame, text="No video loaded",
            font=FONT_H2, text_color=TEXT_DIM, anchor="w"
        )
        self.info_title.pack(fill="x", padx=12, pady=(10, 2))

        self.info_meta = ctk.CTkLabel(
            self.info_frame, text="",
            font=FONT_SMALL, text_color=TEXT_DIM, anchor="w"
        )
        self.info_meta.pack(fill="x", padx=12, pady=(0, 10))

        # ── Download Options ───────────────────────────────────────────────
        dl_section = CollapsibleSection(self, "DOWNLOAD OPTIONS")
        dl_section.pack(fill="x", padx=20, pady=(12, 0))
        dl_frame = dl_section.content_frame

        dl_row = ctk.CTkFrame(dl_frame, fg_color="transparent")
        dl_row.pack(fill="x", padx=12, pady=(10, 10))

        # Video Quality
        vq_col = ctk.CTkFrame(dl_row, fg_color="transparent")
        vq_col.pack(side="left", fill="x", expand=True, padx=(0, 12))

        ctk.CTkLabel(vq_col, text="Video Quality", font=FONT_SMALL, text_color=TEXT, anchor="w").pack(fill="x")

        self.video_quality_menu = ctk.CTkOptionMenu(
            vq_col,
            values=list(VIDEO_QUALITY_PRESETS.keys()),
            fg_color=INPUT_BG,
            button_color=SURFACE_2,
            button_hover_color=BORDER,
            dropdown_fg_color=SURFACE,
            dropdown_hover_color=BORDER,
            text_color=TEXT,
            font=FONT_SMALL,
            width=140,
        )
        self.video_quality_menu.set("Best")
        self.video_quality_menu.pack(fill="x", pady=(4, 0))

        # Audio Quality
        aq_col = ctk.CTkFrame(dl_row, fg_color="transparent")
        aq_col.pack(side="left", fill="x", expand=True, padx=(0, 12))

        ctk.CTkLabel(aq_col, text="Audio Quality", font=FONT_SMALL, text_color=TEXT, anchor="w").pack(fill="x")

        self.audio_quality_menu = ctk.CTkOptionMenu(
            aq_col,
            values=list(AUDIO_QUALITY_PRESETS.keys()),
            fg_color=INPUT_BG,
            button_color=SURFACE_2,
            button_hover_color=BORDER,
            dropdown_fg_color=SURFACE,
            dropdown_hover_color=BORDER,
            text_color=TEXT,
            font=FONT_SMALL,
            width=140,
        )
        self.audio_quality_menu.set("Best")
        self.audio_quality_menu.pack(fill="x", pady=(4, 0))

        # Output Directory
        dir_col = ctk.CTkFrame(dl_row, fg_color="transparent")
        dir_col.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(dir_col, text="Output Directory", font=FONT_SMALL, text_color=TEXT, anchor="w").pack(fill="x")

        dir_row = ctk.CTkFrame(dir_col, fg_color="transparent")
        dir_row.pack(fill="x", pady=(4, 0))

        self.output_dir_entry = ctk.CTkEntry(
            dir_row,
            placeholder_text="Default: output/",
            height=32,
            font=FONT_SMALL,
            fg_color=INPUT_BG,
            border_width=1,
            border_color=BORDER,
            corner_radius=4,
            text_color=TEXT,
            placeholder_text_color=TEXT_DIM,
        )
        self.output_dir_entry.pack(side="left", fill="x", expand=True, padx=(0, 4))

        self.browse_btn = ctk.CTkButton(
            dir_row, text="Browse", width=70, height=32,
            font=FONT_SMALL, fg_color=SURFACE_2, hover_color=BORDER,
            corner_radius=4, command=self._browse_output_dir,
        )
        self.browse_btn.pack(side="right")

        # ── Cut Settings ───────────────────────────────────────────────────
        cut_section = CollapsibleSection(self, "CUT SETTINGS")
        cut_section.pack(fill="x", padx=20, pady=(12, 0))
        settings_frame = cut_section.content_frame

        # Row 1: Silence Threshold + Min Silence Duration
        row1 = ctk.CTkFrame(settings_frame, fg_color="transparent")
        row1.pack(fill="x", padx=12, pady=(10, 4))

        # Silence Threshold
        st_col = ctk.CTkFrame(row1, fg_color="transparent")
        st_col.pack(side="left", fill="x", expand=True, padx=(0, 12))

        st_header = ctk.CTkFrame(st_col, fg_color="transparent")
        st_header.pack(fill="x")
        ctk.CTkLabel(st_header, text="Silence Threshold", font=FONT_SMALL, text_color=TEXT).pack(side="left")
        self.silence_val_label = ctk.CTkLabel(st_header, text="-35 dB", font=FONT_MONO, text_color=CYAN)
        self.silence_val_label.pack(side="right")

        self.silence_slider = ctk.CTkSlider(
            st_col, from_=-60, to=-10, number_of_steps=50,
            fg_color=SURFACE_2, progress_color=ACCENT, button_color=TEXT,
            button_hover_color=CYAN,
            command=self._on_silence_slider,
        )
        self.silence_slider.set(-35)
        self.silence_slider.pack(fill="x", pady=(2, 0))

        # Min Silence Duration
        ms_col = ctk.CTkFrame(row1, fg_color="transparent")
        ms_col.pack(side="left", fill="x", expand=True)

        ms_header = ctk.CTkFrame(ms_col, fg_color="transparent")
        ms_header.pack(fill="x")
        ctk.CTkLabel(ms_header, text="Min Silence Duration", font=FONT_SMALL, text_color=TEXT).pack(side="left")
        self.duration_val_label = ctk.CTkLabel(ms_header, text="1.5s", font=FONT_MONO, text_color=CYAN)
        self.duration_val_label.pack(side="right")

        self.duration_slider = ctk.CTkSlider(
            ms_col, from_=0.5, to=5.0, number_of_steps=45,
            fg_color=SURFACE_2, progress_color=ACCENT, button_color=TEXT,
            button_hover_color=CYAN,
            command=self._on_duration_slider,
        )
        self.duration_slider.set(1.5)
        self.duration_slider.pack(fill="x", pady=(2, 0))

        # Row 2: Keep Padding
        row2 = ctk.CTkFrame(settings_frame, fg_color="transparent")
        row2.pack(fill="x", padx=12, pady=(4, 10))

        pad_col = ctk.CTkFrame(row2, fg_color="transparent")
        pad_col.pack(side="left", fill="x", expand=True)

        pad_header = ctk.CTkFrame(pad_col, fg_color="transparent")
        pad_header.pack(fill="x")
        ctk.CTkLabel(pad_header, text="Speech Padding", font=FONT_SMALL, text_color=TEXT).pack(side="left")
        self.padding_val_label = ctk.CTkLabel(pad_header, text="0.15s", font=FONT_MONO, text_color=CYAN)
        self.padding_val_label.pack(side="right")

        self.padding_slider = ctk.CTkSlider(
            pad_col, from_=0.0, to=1.0, number_of_steps=20,
            fg_color=SURFACE_2, progress_color=ACCENT, button_color=TEXT,
            button_hover_color=CYAN,
            command=self._on_padding_slider,
        )
        self.padding_slider.set(0.15)
        self.padding_slider.pack(fill="x", pady=(2, 0))

        # ── Subtitle Settings ─────────────────────────────────────────────
        sub_section = CollapsibleSection(self, "SUBTITLE SETTINGS")
        sub_section.pack(fill="x", padx=20, pady=(12, 0))
        sub_frame = sub_section.content_frame

        # Row 1: Font, Size, Position
        sub_row1 = ctk.CTkFrame(sub_frame, fg_color="transparent")
        sub_row1.pack(fill="x", padx=12, pady=(10, 4))

        # Font Family
        ff_col = ctk.CTkFrame(sub_row1, fg_color="transparent")
        ff_col.pack(side="left", fill="x", expand=True, padx=(0, 12))

        ctk.CTkLabel(ff_col, text="Font", font=FONT_SMALL, text_color=TEXT, anchor="w").pack(fill="x")
        self.font_menu = ctk.CTkOptionMenu(
            ff_col,
            values=SUBTITLE_FONTS,
            fg_color=INPUT_BG,
            button_color=SURFACE_2,
            button_hover_color=BORDER,
            dropdown_fg_color=SURFACE,
            dropdown_hover_color=BORDER,
            text_color=TEXT,
            font=FONT_SMALL,
            width=140,
        )
        self.font_menu.set("Arial")
        self.font_menu.pack(fill="x", pady=(4, 0))

        # Font Size
        fs_col = ctk.CTkFrame(sub_row1, fg_color="transparent")
        fs_col.pack(side="left", fill="x", expand=True, padx=(0, 12))

        fs_header = ctk.CTkFrame(fs_col, fg_color="transparent")
        fs_header.pack(fill="x")
        ctk.CTkLabel(fs_header, text="Size", font=FONT_SMALL, text_color=TEXT).pack(side="left")
        self.fontsize_val_label = ctk.CTkLabel(fs_header, text="24px", font=FONT_MONO, text_color=CYAN)
        self.fontsize_val_label.pack(side="right")

        self.fontsize_slider = ctk.CTkSlider(
            fs_col, from_=12, to=48, number_of_steps=36,
            fg_color=SURFACE_2, progress_color=ACCENT, button_color=TEXT,
            button_hover_color=CYAN,
            command=self._on_fontsize_slider,
        )
        self.fontsize_slider.set(24)
        self.fontsize_slider.pack(fill="x", pady=(2, 0))

        # Position
        pos_col = ctk.CTkFrame(sub_row1, fg_color="transparent")
        pos_col.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(pos_col, text="Position", font=FONT_SMALL, text_color=TEXT, anchor="w").pack(fill="x")
        self.position_menu = ctk.CTkOptionMenu(
            pos_col,
            values=["Bottom", "Center", "Top"],
            fg_color=INPUT_BG,
            button_color=SURFACE_2,
            button_hover_color=BORDER,
            dropdown_fg_color=SURFACE,
            dropdown_hover_color=BORDER,
            text_color=TEXT,
            font=FONT_SMALL,
            width=140,
        )
        self.position_menu.set("Bottom")
        self.position_menu.pack(fill="x", pady=(4, 0))

        # Row 2: Colors
        sub_row2 = ctk.CTkFrame(sub_frame, fg_color="transparent")
        sub_row2.pack(fill="x", padx=12, pady=(4, 4))

        # Font Color
        fc_col = ctk.CTkFrame(sub_row2, fg_color="transparent")
        fc_col.pack(side="left", fill="x", expand=True, padx=(0, 12))

        ctk.CTkLabel(fc_col, text="Text Color", font=FONT_SMALL, text_color=TEXT, anchor="w").pack(fill="x")
        self.font_color_menu = ctk.CTkOptionMenu(
            fc_col,
            values=list(SUBTITLE_COLOR_PRESETS.keys()),
            fg_color=INPUT_BG,
            button_color=SURFACE_2,
            button_hover_color=BORDER,
            dropdown_fg_color=SURFACE,
            dropdown_hover_color=BORDER,
            text_color=TEXT,
            font=FONT_SMALL,
            width=140,
        )
        self.font_color_menu.set("White")
        self.font_color_menu.pack(fill="x", pady=(4, 0))

        # Outline Color
        oc_col = ctk.CTkFrame(sub_row2, fg_color="transparent")
        oc_col.pack(side="left", fill="x", expand=True, padx=(0, 12))

        ctk.CTkLabel(oc_col, text="Outline Color", font=FONT_SMALL, text_color=TEXT, anchor="w").pack(fill="x")
        self.outline_color_menu = ctk.CTkOptionMenu(
            oc_col,
            values=["Black", "White", "Gray"],
            fg_color=INPUT_BG,
            button_color=SURFACE_2,
            button_hover_color=BORDER,
            dropdown_fg_color=SURFACE,
            dropdown_hover_color=BORDER,
            text_color=TEXT,
            font=FONT_SMALL,
            width=140,
        )
        self.outline_color_menu.set("Black")
        self.outline_color_menu.pack(fill="x", pady=(4, 0))

        # Outline Width
        ow_col = ctk.CTkFrame(sub_row2, fg_color="transparent")
        ow_col.pack(side="left", fill="x", expand=True)

        ow_header = ctk.CTkFrame(ow_col, fg_color="transparent")
        ow_header.pack(fill="x")
        ctk.CTkLabel(ow_header, text="Outline Width", font=FONT_SMALL, text_color=TEXT).pack(side="left")
        self.outline_width_label = ctk.CTkLabel(ow_header, text="2", font=FONT_MONO, text_color=CYAN)
        self.outline_width_label.pack(side="right")

        self.outline_width_slider = ctk.CTkSlider(
            ow_col, from_=0, to=6, number_of_steps=6,
            fg_color=SURFACE_2, progress_color=ACCENT, button_color=TEXT,
            button_hover_color=CYAN,
            command=self._on_outline_width_slider,
        )
        self.outline_width_slider.set(2)
        self.outline_width_slider.pack(fill="x", pady=(2, 0))

        # Row 3: Style toggles + Background
        sub_row3 = ctk.CTkFrame(sub_frame, fg_color="transparent")
        sub_row3.pack(fill="x", padx=12, pady=(4, 10))

        # Bold
        self.bold_var = ctk.BooleanVar(value=False)
        self.bold_check = ctk.CTkCheckBox(
            sub_row3, text="Bold", variable=self.bold_var,
            font=FONT_SMALL, text_color=TEXT,
            fg_color=ACCENT, hover_color=ACCENT_DIM,
            border_color=BORDER, checkmark_color=TEXT,
        )
        self.bold_check.pack(side="left", padx=(0, 16))

        # Italic
        self.italic_var = ctk.BooleanVar(value=False)
        self.italic_check = ctk.CTkCheckBox(
            sub_row3, text="Italic", variable=self.italic_var,
            font=FONT_SMALL, text_color=TEXT,
            fg_color=ACCENT, hover_color=ACCENT_DIM,
            border_color=BORDER, checkmark_color=TEXT,
        )
        self.italic_check.pack(side="left", padx=(0, 16))

        # Shadow
        self.shadow_var = ctk.BooleanVar(value=True)
        self.shadow_check = ctk.CTkCheckBox(
            sub_row3, text="Shadow", variable=self.shadow_var,
            font=FONT_SMALL, text_color=TEXT,
            fg_color=ACCENT, hover_color=ACCENT_DIM,
            border_color=BORDER, checkmark_color=TEXT,
        )
        self.shadow_check.pack(side="left", padx=(0, 16))

        # Background Box
        self.bg_box_var = ctk.BooleanVar(value=False)
        self.bg_box_check = ctk.CTkCheckBox(
            sub_row3, text="BG Box", variable=self.bg_box_var,
            font=FONT_SMALL, text_color=TEXT,
            fg_color=ACCENT, hover_color=ACCENT_DIM,
            border_color=BORDER, checkmark_color=TEXT,
            command=self._on_bg_box_toggle,
        )
        self.bg_box_check.pack(side="left", padx=(0, 16))

        # BG Opacity
        bg_col = ctk.CTkFrame(sub_row3, fg_color="transparent")
        bg_col.pack(side="left", fill="x", expand=True)

        bg_header = ctk.CTkFrame(bg_col, fg_color="transparent")
        bg_header.pack(fill="x")
        ctk.CTkLabel(bg_header, text="BG Opacity", font=FONT_SMALL, text_color=TEXT).pack(side="left")
        self.bg_opacity_label = ctk.CTkLabel(bg_header, text="60%", font=FONT_MONO, text_color=TEXT_DIM)
        self.bg_opacity_label.pack(side="right")

        self.bg_opacity_slider = ctk.CTkSlider(
            bg_col, from_=0.1, to=1.0, number_of_steps=9,
            fg_color=SURFACE_2, progress_color=ACCENT, button_color=TEXT,
            button_hover_color=CYAN,
            command=self._on_bg_opacity_slider,
            state="disabled",
        )
        self.bg_opacity_slider.set(0.6)
        self.bg_opacity_slider.pack(fill="x", pady=(2, 0))

        # ── Pipeline Stages ───────────────────────────────────────────────
        pipeline_label = ctk.CTkLabel(
            self, text="PIPELINE",
            font=("Consolas", 10, "bold"), text_color=TEXT_DIM, anchor="w"
        )
        pipeline_label.pack(fill="x", padx=20, pady=(16, 4))

        stages_frame = ctk.CTkFrame(self, fg_color=BG)
        stages_frame.pack(fill="x", padx=20)

        self.stages = {}
        stage_defs = [
            ("downloading", "Download"),
            ("transcribing", "Transcribe"),
            ("analyzing_audio", "Analyze"),
            ("cutting", "Smart Cut"),
            ("burning_subtitles", "Subtitles"),
        ]

        for i, (sid, label) in enumerate(stage_defs):
            stage = StageIndicator(stages_frame, sid, label)
            stage.pack(fill="x", pady=1)
            self.stages[sid] = stage

        # ── Terminal Log ──────────────────────────────────────────────────
        log_label = ctk.CTkLabel(
            self, text="OUTPUT",
            font=("Consolas", 10, "bold"), text_color=TEXT_DIM, anchor="w"
        )
        log_label.pack(fill="x", padx=20, pady=(12, 4))

        self.log = TerminalLog(self, height=160)
        self.log.pack(fill="both", expand=True, padx=20, pady=(0, 4))

        # ── Bottom Bar ────────────────────────────────────────────────────
        bottom = ctk.CTkFrame(self, fg_color=BG, height=50)
        bottom.pack(fill="x", padx=20, pady=(4, 12))

        self.status_label = ctk.CTkLabel(
            bottom, text="Ready",
            font=FONT_SMALL, text_color=TEXT_DIM, anchor="w"
        )
        self.status_label.pack(side="left", fill="x", expand=True)

        self.open_btn = ctk.CTkButton(
            bottom, text="Open Output", width=110, height=32,
            font=FONT_SMALL, fg_color=SURFACE_2, hover_color=BORDER,
            corner_radius=4, command=self._open_output,
            state="disabled",
        )
        self.open_btn.pack(side="right", padx=(4, 0))

        self.open_folder_btn = ctk.CTkButton(
            bottom, text="Open Folder", width=100, height=32,
            font=FONT_SMALL, fg_color=SURFACE_2, hover_color=BORDER,
            corner_radius=4, command=self._open_folder,
            state="disabled",
        )
        self.open_folder_btn.pack(side="right")

        self._last_output_dir = OUTPUT_DIR

    def _on_silence_slider(self, val):
        self.silence_val_label.configure(text=f"{val:.0f} dB")

    def _on_duration_slider(self, val):
        self.duration_val_label.configure(text=f"{val:.1f}s")

    def _on_padding_slider(self, val):
        self.padding_val_label.configure(text=f"{val:.2f}s")

    def _on_fontsize_slider(self, val):
        self.fontsize_val_label.configure(text=f"{val:.0f}px")

    def _on_outline_width_slider(self, val):
        self.outline_width_label.configure(text=f"{val:.0f}")

    def _on_bg_opacity_slider(self, val):
        self.bg_opacity_label.configure(text=f"{val*100:.0f}%")

    def _on_bg_box_toggle(self):
        if self.bg_box_var.get():
            self.bg_opacity_slider.configure(state="normal")
        else:
            self.bg_opacity_slider.configure(state="disabled")

    def _browse_output_dir(self):
        path = filedialog.askdirectory(title="Select Output Directory")
        if path:
            self.output_dir_entry.delete(0, "end")
            self.output_dir_entry.insert(0, path)

    def _start_processing(self):
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showwarning("No URL", "Please paste a video URL first.")
            return

        if self.pipeline.is_running():
            messagebox.showinfo("Running", "A video is already being processed.")
            return

        # Reset UI
        self.log.clear()
        for stage in self.stages.values():
            stage.reset()
        self.open_btn.configure(state="disabled")
        self.open_folder_btn.configure(state="disabled")
        self.info_title.configure(text="Fetching info...", text_color=TEXT_DIM)
        self.info_meta.configure(text="")
        self.status_label.configure(text="Starting...", text_color=YELLOW)

        # Read cut settings from sliders
        cut_settings = {
            "silence_threshold_db": self.silence_slider.get(),
            "min_silence_duration": self.duration_slider.get(),
            "keep_padding": self.padding_slider.get(),
        }

        # Fetch video info in background
        threading.Thread(
            target=self._fetch_info, args=(url,), daemon=True
        ).start()

        # Subtitle settings
        font_size = int(self.fontsize_slider.get())
        position = self.position_menu.get().lower()
        font_name = self.font_menu.get()
        bold = self.bold_var.get()
        italic = self.italic_var.get()
        font_color = SUBTITLE_COLOR_PRESETS.get(self.font_color_menu.get())
        outline_color_map = {"Black": "&H00000000", "White": "&H00FFFFFF", "Gray": "&H00808080"}
        outline_color = outline_color_map.get(self.outline_color_menu.get(), "&H00000000")
        outline_width = int(self.outline_width_slider.get())
        shadow = self.shadow_var.get()
        bg_box = self.bg_box_var.get()
        bg_opacity = self.bg_opacity_slider.get()

        # Read download options
        video_quality = self.video_quality_menu.get()
        audio_quality = self.audio_quality_menu.get()
        output_dir = self.output_dir_entry.get().strip() or None

        # Start pipeline
        self.pipeline.start(
            url, cut_settings=cut_settings, font_size=font_size, position=position,
            video_quality=video_quality, audio_quality=audio_quality, output_dir=output_dir,
            font_name=font_name, bold=bold, italic=italic,
            font_color=font_color, outline_color=outline_color,
            outline_width=outline_width, shadow=shadow,
            bg_box=bg_box, bg_opacity=bg_opacity,
        )
        self.log.log(f"Processing: {url}", CYAN)
        self.log.log(
            f"Video: {video_quality}  ·  Audio: {audio_quality}  ·  "
            f"Dir: {output_dir or 'default'}",
            TEXT_DIM,
        )
        self.log.log(
            f"Subtitles: {font_name} {font_size}px"
            f"{'  Bold' if bold else ''}{'  Italic' if italic else ''}"
            f"  {self.font_color_menu.get()}"
            f"  outline={outline_width}"
            f"{'  shadow' if shadow else ''}"
            f"{'  bg_box' if bg_box else ''}",
            TEXT_DIM,
        )

    def _fetch_info(self, url):
        """Fetch and display video metadata."""
        try:
            from downloader import get_video_info
            info = get_video_info(url)
            self.after(0, self._display_info, info)
        except Exception as e:
            self.after(0, self.log.log, f"Could not fetch info: {e}", ACCENT)

    def _display_info(self, info):
        title = info.get("title", "Unknown")
        duration = info.get("duration", 0)
        uploader = info.get("uploader", "Unknown")

        dur_m = int(duration // 60)
        dur_s = int(duration % 60)

        self.info_title.configure(text=title, text_color=TEXT)
        self.info_meta.configure(
            text=f"{dur_m}m {dur_s}s  ·  {uploader}",
            text_color=TEXT_DIM,
        )

    def _on_pipeline_update(self, data):
        """Handle pipeline status updates (called from worker thread)."""
        self.after(0, self._update_ui, data)

    def _update_ui(self, data):
        """Update UI on main thread."""
        status = data.get("status", "")
        percent = data.get("percent", 0)
        message = data.get("message", "")

        # Update status bar
        if status == "complete":
            self.status_label.configure(text="Complete", text_color=GREEN)
            self.open_btn.configure(state="normal")
            self.open_folder_btn.configure(state="normal")
            self._last_output_dir = data.get("output_path", OUTPUT_DIR)
        elif status == "error":
            self.status_label.configure(text="Error", text_color=ACCENT)
            self.log.log(message, ACCENT)
            if "traceback" in data:
                self.log.log(data["traceback"], ACCENT_DIM)
        else:
            label = StageIndicator.STAGE_LABELS.get(status, status)
            self.status_label.configure(
                text=f"{label}... {percent:.0f}%", text_color=YELLOW
            )

        # Update pipeline stages
        stage_order = ["downloading", "transcribing", "analyzing_audio", "cutting", "burning_subtitles"]
        status_to_stage = {
            "downloading": "downloading",
            "transcribing": "transcribing",
            "extracting_audio": "transcribing",
            "analyzing_audio": "analyzing_audio",
            "planning": "analyzing_audio",
            "cutting": "cutting",
            "concatenating": "cutting",
            "generating_subtitles": "burning_subtitles",
            "burning_subtitles": "burning_subtitles",
        }

        active_stage = status_to_stage.get(status)
        active_idx = stage_order.index(active_stage) if active_stage in stage_order else -1

        for i, sid in enumerate(stage_order):
            stage = self.stages[sid]
            if i < active_idx:
                stage.set_done()
            elif i == active_idx:
                stage.set_active()
                stage.set_progress(percent)

        if status == "complete":
            for stage in self.stages.values():
                stage.set_done()

        if status == "error":
            for sid in stage_order:
                stage = self.stages[sid]
                if stage._active:
                    stage.set_error()

        # Log messages
        if message and status not in ("complete", "error"):
            self.log.log(message)

        if status == "complete":
            self.log.log("─" * 50, GREEN)
            self.log.log(f"Output: {data.get('output_path', 'N/A')}", GREEN)
            self.log.log(f"Subtitles: {data.get('srt_path', 'N/A')}", GREEN)
            self.log.log("Processing complete!", GREEN)

    def _open_output(self):
        """Open the output video file."""
        path = self._last_output_dir
        if os.path.isfile(path):
            os.startfile(path)
        else:
            messagebox.showinfo("Not Found", "Output file not found.")

    def _open_folder(self):
        """Open the output folder in Explorer."""
        path = self._last_output_dir
        if os.path.isfile(path):
            os.startfile(os.path.dirname(path))
        elif os.path.isdir(path):
            os.startfile(path)
        else:
            os.startfile(OUTPUT_DIR)


def main():
    app = ExitiumApp()
    app.mainloop()


if __name__ == "__main__":
    main()

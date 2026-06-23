#!/usr/bin/env python3
"""
Pomodoro Timer - A desktop productivity timer built with Python tkinter.

Features:
  - 25-minute work sessions, 5-minute short breaks, 15-minute long breaks
  - Start / Pause / Reset controls
  - Visual countdown, progress bar, session type indicator
  - Completed Pomodoro counter
  - Desktop notification when a session ends
  - Configurable durations via Settings dialog
  - Always-on-top toggle
  - Clean tomato-red color theme

Requirements: Python 3.6+ (uses only built-in modules: tkinter, winsound)
"""

import tkinter as tk
from tkinter import ttk
from tkinter import messagebox
import winsound

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Durations in seconds
DEFAULT_WORK = 25 * 60          # 25 minutes
DEFAULT_SHORT_BREAK = 5 * 60    #  5 minutes
DEFAULT_LONG_BREAK = 15 * 60    # 15 minutes

# Color palette (tomato-red theme)
COLOR_PRIMARY = "#E74C3C"       # tomato red
COLOR_DARK = "#C0392B"          # dark red
COLOR_LIGHT_BG = "#FADBD8"      # light pink accent
COLOR_BACKGROUND = "#FFF5F0"    # warm white background
COLOR_CARD = "#FFFFFF"          # timer display card
COLOR_TEXT = "#2C3E50"          # dark slate for labels
COLOR_TEXT_LIGHT = "#7F8C8D"    # muted text
COLOR_GREEN = "#27AE60"         # short break accent
COLOR_BLUE = "#2980B9"          # long break accent
COLOR_PROGRESS_BG = "#FDEBD0"   # progress bar background

# Fonts
FONT_TIMER = ("Consolas", 56, "bold")
FONT_SESSION = ("Segoe UI", 14, "bold")
FONT_BUTTON = ("Segoe UI", 11)
FONT_LABEL = ("Segoe UI", 10)
FONT_COUNTER = ("Segoe UI", 11, "bold")
FONT_TITLE = ("Segoe UI", 16, "bold")

# Window
WINDOW_WIDTH = 400
WINDOW_HEIGHT = 520

# Session cycle: 8 positions
# Index 0,2,4,6 = WORK; 1,3,5 = SHORT_BREAK; 7 = LONG_BREAK
SESSION_CYCLE = [
    "WORK", "SHORT_BREAK", "WORK", "SHORT_BREAK",
    "WORK", "SHORT_BREAK", "WORK", "LONG_BREAK",
]

# State machine states
STATE_IDLE = "IDLE"
STATE_RUNNING = "RUNNING"
STATE_PAUSED = "PAUSED"

# Session types
SESSION_WORK = "WORK"
SESSION_SHORT_BREAK = "SHORT_BREAK"
SESSION_LONG_BREAK = "LONG_BREAK"

# Session display labels
SESSION_LABELS = {
    SESSION_WORK: "🍅  Work Session",
    SESSION_SHORT_BREAK: "☕  Short Break",
    SESSION_LONG_BREAK: "🌿  Long Break",
}

SESSION_COLORS = {
    SESSION_WORK: COLOR_PRIMARY,
    SESSION_SHORT_BREAK: COLOR_GREEN,
    SESSION_LONG_BREAK: COLOR_BLUE,
}

# Notification messages
NOTIFICATION_MESSAGES = {
    SESSION_WORK: "Work session complete!\n\nTime for a break. 🍅",
    SESSION_SHORT_BREAK: "Short break is over.\n\nBack to work! 💪",
    SESSION_LONG_BREAK: "Long break finished.\n\nStart a new Pomodoro cycle! 🚀",
}


# ---------------------------------------------------------------------------
# TimerModel — pure logic, no UI dependencies
# ---------------------------------------------------------------------------

class TimerModel:
    """Manages the state and logic of the Pomodoro timer."""

    def __init__(self, work=DEFAULT_WORK, short=DEFAULT_SHORT_BREAK,
                 long=DEFAULT_LONG_BREAK):
        self.work_duration = work
        self.short_break_duration = short
        self.long_break_duration = long

        self.state = STATE_IDLE
        self.session_index = 0           # position in SESSION_CYCLE (0–7)
        self.remaining_seconds = work    # seconds left in current session
        self.completed_pomodoros = 0     # count of finished work sessions

    # ---- properties derived from current state ----

    @property
    def session_type(self):
        return SESSION_CYCLE[self.session_index]

    @property
    def session_label(self):
        return SESSION_LABELS[self.session_type]

    @property
    def session_color(self):
        return SESSION_COLORS[self.session_type]

    # ---- public API ----

    def start(self):
        """Transition IDLE or PAUSED → RUNNING. Auto-advance if session ended."""
        if self.state == STATE_RUNNING:
            return
        if self.state == STATE_IDLE and self.remaining_seconds == 0:
            self._advance_session()
        self.state = STATE_RUNNING

    def pause(self):
        """Transition RUNNING → PAUSED."""
        if self.state == STATE_RUNNING:
            self.state = STATE_PAUSED

    def reset(self):
        """Stop timer, return to IDLE, reset to first work session."""
        self.state = STATE_IDLE
        self.session_index = 0
        self.remaining_seconds = self.work_duration

    def tick(self):
        """Decrement by 1 second. Returns session_type if session ended, else None."""
        if self.state != STATE_RUNNING:
            return None
        if self.remaining_seconds <= 0:
            return None

        self.remaining_seconds -= 1
        if self.remaining_seconds <= 0:
            finished = self.session_type
            self.state = STATE_IDLE
            self._advance_session()
            return finished
        return None

    def get_progress(self):
        """Return progress as a float 0.0–1.0 for the current session."""
        total = self._get_total_duration()
        if total == 0:
            return 0.0
        elapsed = total - self.remaining_seconds
        return max(0.0, min(1.0, elapsed / total))

    def update_durations(self, work=None, short=None, long=None):
        """Update configured durations. Affects future sessions only."""
        changed = False
        if work is not None and work > 0:
            self.work_duration = work
            changed = True
        if short is not None and short > 0:
            self.short_break_duration = short
            changed = True
        if long is not None and long > 0:
            self.long_break_duration = long
            changed = True
        # If idle, reset remaining to match new work duration
        if changed and self.state == STATE_IDLE and self.session_index == 0:
            self.remaining_seconds = self.work_duration

    # ---- internal helpers ----

    def _advance_session(self):
        """Move to the next session in the cycle."""
        was_work = self.session_type == SESSION_WORK
        if was_work:
            self.completed_pomodoros += 1

        self.session_index = (self.session_index + 1) % len(SESSION_CYCLE)
        self.remaining_seconds = self._get_total_duration()

    def _get_total_duration(self):
        """Return the configured duration for the current session_type."""
        mapping = {
            SESSION_WORK: self.work_duration,
            SESSION_SHORT_BREAK: self.short_break_duration,
            SESSION_LONG_BREAK: self.long_break_duration,
        }
        return mapping.get(self.session_type, self.work_duration)


# ---------------------------------------------------------------------------
# SettingsDialog — Toplevel modal for configuring durations
# ---------------------------------------------------------------------------

class SettingsDialog:
    """Modal dialog for changing work/break durations (in minutes)."""

    def __init__(self, parent, model):
        self.model = model
        self.result = None  # (work, short, long) or None if cancelled

        self.window = tk.Toplevel(parent)
        self.window.title("Settings")
        self.window.resizable(False, False)
        self.window.transient(parent)
        self.window.grab_set()

        # Position over parent
        self._center_on_parent(parent)

        self._build_ui()

        # Wait for the dialog to close
        parent.wait_window(self.window)

    # ---- UI construction ----

    def _build_ui(self):
        frame = ttk.Frame(self.window, padding=20)
        frame.pack(fill=tk.BOTH, expand=True)

        # Title
        ttk.Label(frame, text="⏱  Timer Settings", font=FONT_SESSION,
                  foreground=COLOR_PRIMARY).pack(pady=(0, 15))

        # Work duration
        self.work_var = tk.IntVar(value=self.model.work_duration // 60)
        self._add_spin_row(frame, "Work session (min):", self.work_var, 1, 120)

        # Short break duration
        self.short_var = tk.IntVar(value=self.model.short_break_duration // 60)
        self._add_spin_row(frame, "Short break (min):", self.short_var, 1, 60)

        # Long break duration
        self.long_var = tk.IntVar(value=self.model.long_break_duration // 60)
        self._add_spin_row(frame, "Long break (min):", self.long_var, 1, 60)

        # Buttons
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(pady=(15, 0))
        ttk.Button(btn_frame, text="Save", command=self._on_save,
                   style="Accent.TButton").pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Cancel", command=self._on_cancel).pack(
            side=tk.LEFT, padx=5)

    def _add_spin_row(self, parent, label, variable, min_val, max_val):
        row = ttk.Frame(parent)
        row.pack(fill=tk.X, pady=4)
        ttk.Label(row, text=label, font=FONT_LABEL).pack(side=tk.LEFT)
        spin = ttk.Spinbox(row, from_=min_val, to=max_val, width=5,
                           textvariable=variable, font=FONT_LABEL)
        spin.pack(side=tk.RIGHT)

    # ---- window positioning ----

    def _center_on_parent(self, parent):
        pw, ph = parent.winfo_width(), parent.winfo_height()
        px, py = parent.winfo_x(), parent.winfo_y()
        w, h = 320, 230
        x = px + (pw - w) // 2
        y = py + (ph - h) // 2
        self.window.geometry(f"{w}x{h}+{x}+{y}")

    # ---- button callbacks ----

    def _on_save(self):
        self.result = (
            self.work_var.get() * 60,
            self.short_var.get() * 60,
            self.long_var.get() * 60,
        )
        self.window.destroy()

    def _on_cancel(self):
        self.result = None
        self.window.destroy()


# ---------------------------------------------------------------------------
# PomodoroApp — main tkinter application window
# ---------------------------------------------------------------------------

class PomodoroApp:
    """Main desktop Pomodoro timer window."""

    def __init__(self):
        self.model = TimerModel()
        self.timer_job_id = None  # after() job ID for the tick loop

        self.root = tk.Tk()
        self.root.title("Pomodoro Timer")
        self.root.resizable(False, False)
        self.root.configure(bg=COLOR_BACKGROUND)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self._configure_styles()
        self._center_window()
        self._build_ui()
        self._update_display()

    # ---- style configuration ----

    def _configure_styles(self):
        style = ttk.Style()
        available = style.theme_names()
        # Use clam if available (reliable custom-color support)
        if "clam" in available:
            style.theme_use("clam")

        style.configure("TLabel", background=COLOR_BACKGROUND,
                        foreground=COLOR_TEXT, font=FONT_LABEL)
        style.configure("TButton", font=FONT_BUTTON, padding=(15, 6))

        # Accent button (Save in settings, or Start)
        style.configure("Accent.TButton",
                        background=COLOR_PRIMARY,
                        foreground="white")

        style.configure("TLabelFrame", background=COLOR_BACKGROUND,
                        foreground=COLOR_PRIMARY, font=FONT_LABEL)
        style.configure("TLabelFrame.Label",
                        background=COLOR_BACKGROUND,
                        foreground=COLOR_PRIMARY, font=FONT_SESSION)

        # Progress bar style
        style.configure("red.Horizontal.TProgressbar",
                        troughcolor=COLOR_PROGRESS_BG,
                        background=COLOR_PRIMARY,
                        bordercolor=COLOR_PRIMARY,
                        lightcolor=COLOR_PRIMARY,
                        darkcolor=COLOR_DARK)

        style.configure("TCheckbutton", background=COLOR_BACKGROUND,
                        foreground=COLOR_TEXT, font=FONT_LABEL)

        style.configure("TSeparator", background=COLOR_TEXT_LIGHT)

    # ---- window positioning ----

    def _center_window(self):
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - WINDOW_WIDTH) // 2
        y = (sh - WINDOW_HEIGHT) // 2
        self.root.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}+{x}+{y}")

    # ---- main UI construction ----

    def _build_ui(self):
        # Outer frame with padding
        outer = ttk.Frame(self.root, padding=20)
        outer.pack(fill=tk.BOTH, expand=True)

        # --- Session type indicator ---
        self.session_frame = ttk.LabelFrame(outer, text="",
                                            padding=8)
        self.session_frame.pack(fill=tk.X, pady=(0, 15))

        self.session_label = ttk.Label(self.session_frame, text="",
                                       font=FONT_SESSION)
        self.session_label.pack()

        # --- Timer display card ---
        card = tk.Frame(outer, bg=COLOR_CARD,
                        highlightthickness=3,
                        highlightbackground=COLOR_PRIMARY,
                        highlightcolor=COLOR_PRIMARY)
        card.pack(pady=(0, 15))

        self.timer_label = tk.Label(card, text="25:00",
                                    font=FONT_TIMER,
                                    bg=COLOR_CARD,
                                    fg=COLOR_PRIMARY,
                                    width=5)
        self.timer_label.pack(padx=30, pady=20)

        # --- Progress bar ---
        self.progress = ttk.Progressbar(outer,
                                        style="red.Horizontal.TProgressbar",
                                        mode="determinate",
                                        length=340)
        self.progress.pack(pady=(0, 2))

        self.progress_pct_label = ttk.Label(outer, text="0%",
                                            font=("Segoe UI", 8),
                                            foreground=COLOR_TEXT_LIGHT)
        self.progress_pct_label.pack(pady=(0, 12))

        # --- Control buttons ---
        btn_frame = ttk.Frame(outer)
        btn_frame.pack(pady=(0, 12))

        self.btn_start = ttk.Button(btn_frame, text="▶  Start",
                                    command=self._on_start,
                                    style="Accent.TButton")
        self.btn_start.pack(side=tk.LEFT, padx=4)

        self.btn_pause = ttk.Button(btn_frame, text="⏸  Pause",
                                    command=self._on_pause)
        self.btn_pause.pack(side=tk.LEFT, padx=4)

        self.btn_reset = ttk.Button(btn_frame, text="↺  Reset",
                                    command=self._on_reset)
        self.btn_reset.pack(side=tk.LEFT, padx=4)

        # --- Completed counter ---
        self.counter_label = ttk.Label(outer,
                                       text="",
                                       font=FONT_COUNTER)
        self.counter_label.pack(pady=(0, 8))

        # --- Separator ---
        ttk.Separator(outer, orient=tk.HORIZONTAL).pack(
            fill=tk.X, pady=(0, 10))

        # --- Bottom controls ---
        bottom = ttk.Frame(outer)
        bottom.pack(fill=tk.X)

        self.btn_settings = ttk.Button(bottom, text="⚙  Settings",
                                       command=self._on_settings)
        self.btn_settings.pack(side=tk.LEFT)

        self.topmost_var = tk.BooleanVar(value=False)
        self.topmost_check = ttk.Checkbutton(
            bottom, text="Always on Top",
            variable=self.topmost_var,
            command=self._toggle_topmost)
        self.topmost_check.pack(side=tk.RIGHT)

    # ---- display update ----

    def _update_display(self):
        """Refresh all UI elements to reflect current model state."""
        m = self.model

        # Timer label
        self.timer_label.config(text=_format_time(m.remaining_seconds),
                                fg=m.session_color)

        # Card border color
        self.timer_label.master.config(highlightbackground=m.session_color,
                                       highlightcolor=m.session_color)

        # Session indicator
        self.session_label.config(text=m.session_label,
                                  foreground=m.session_color)
        self.session_frame.config(text="  Current Session  ")

        # Progress bar
        progress_val = m.get_progress() * 100
        self.progress["value"] = progress_val
        self.progress_pct_label.config(text=f"{int(progress_val)}%")

        # Counter
        self.counter_label.config(
            text=f"🍅  Completed Pomodoros: {m.completed_pomodoros}")

        # Button states
        if m.state == STATE_RUNNING:
            self.btn_start.config(state=tk.DISABLED)
            self.btn_pause.config(state=tk.NORMAL)
            self.btn_reset.config(state=tk.NORMAL)
        elif m.state == STATE_PAUSED:
            self.btn_start.config(state=tk.NORMAL)
            self.btn_pause.config(state=tk.DISABLED)
            self.btn_reset.config(state=tk.NORMAL)
        else:  # IDLE
            self.btn_start.config(state=tk.NORMAL)
            self.btn_pause.config(state=tk.DISABLED)
            if m.session_index == 0 and m.remaining_seconds == m.work_duration:
                self.btn_reset.config(state=tk.DISABLED)
            else:
                self.btn_reset.config(state=tk.NORMAL)

    # ---- timer loop ----

    def _start_tick_loop(self):
        """Begin (or resume) the 1-second tick loop."""
        self.timer_job_id = self.root.after(1000, self._tick)

    def _stop_tick_loop(self):
        """Cancel the pending tick callback."""
        if self.timer_job_id is not None:
            self.root.after_cancel(self.timer_job_id)
            self.timer_job_id = None

    def _tick(self):
        """Called every second while the timer is running."""
        ended_session = self.model.tick()
        self._update_display()

        if ended_session:
            # Session just finished
            self._stop_tick_loop()
            self._notify_session_end(ended_session)
            # Auto-start the next session
            self.model.start()
            if self.model.state == STATE_RUNNING:
                self._start_tick_loop()
            self._update_display()
            return

        if self.model.state == STATE_RUNNING:
            self._start_tick_loop()

    # ---- notifications ----

    def _notify_session_end(self, session_type):
        """Show a desktop notification and play a sound."""
        msg = NOTIFICATION_MESSAGES.get(session_type,
                                        "Session complete!")
        try:
            self.root.attributes("-topmost", True)
            self.root.update()
            winsound.MessageBeep(winsound.MB_ICONINFORMATION)
            messagebox.showinfo("Pomodoro Timer", msg, parent=self.root)
        finally:
            self.root.attributes("-topmost",
                                 self.topmost_var.get())
            self.root.update()

    # ---- button callbacks ----

    def _on_start(self):
        self.model.start()
        if self.model.state == STATE_RUNNING:
            self._start_tick_loop()
        self._update_display()

    def _on_pause(self):
        self.model.pause()
        self._stop_tick_loop()
        self._update_display()

    def _on_reset(self):
        self.model.reset()
        self._stop_tick_loop()
        self._update_display()

    def _on_settings(self):
        # Pause first if running
        was_running = self.model.state == STATE_RUNNING
        if was_running:
            self._on_pause()

        dialog = SettingsDialog(self.root, self.model)
        if dialog.result is not None:
            w, s, l = dialog.result
            self.model.update_durations(work=w, short=s, long=l)
            self._update_display()

        # Resume if we paused
        if was_running:
            self._on_start()

    # ---- always-on-top ----

    def _toggle_topmost(self):
        self.root.attributes("-topmost", self.topmost_var.get())

    # ---- window close ----

    def _on_close(self):
        self._stop_tick_loop()
        self.root.destroy()

    # ---- public entry point ----

    def run(self):
        """Start the tkinter main loop."""
        self.root.mainloop()


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------

def _format_time(seconds):
    """Convert seconds to MM:SS string."""
    m = seconds // 60
    s = seconds % 60
    return f"{m:02d}:{s:02d}"


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    app = PomodoroApp()
    app.run()

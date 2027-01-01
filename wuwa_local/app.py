"""Score window with local features, built on upstream's ``ScoreWindow``."""

import ctypes
import logging
import subprocess
import sys
import tempfile
import tkinter as tk
from tkinter import font as tkfont, messagebox, ttk

from wuwa_score import app
from wuwa_score.scoring import default_template

from .overlay import LocalOverlay
from .priority import substat_priority, wrap_substat_priority

SINGLE_INSTANCE_MUTEX = "Local\\wuwa-score-live"
ERROR_ALREADY_EXISTS = 183


def find_widget(parent, match):
    for child in parent.winfo_children():
        if match(child):
            return child
        if (found := find_widget(child, match)) is not None:
            return found
    return None


class LocalScoreWindow(app.ScoreWindow):
    """Adds the substat priority label and a check-only program update."""

    def __init__(self, root, template, updates):
        self.priority_items = ()
        self.priority = None
        self.local_check = None  # None, or whether the running check is quiet
        # Upstream's __init__ builds its overlay from this module global.
        upstream_overlay, app.ScoreOverlay = app.ScoreOverlay, LocalOverlay
        try:
            super().__init__(root, template, updates)
        finally:
            app.ScoreOverlay = upstream_overlay

        # Upstream keeps no reference to the template row. Find it from the
        # "置顶" checkbox and put the priority label under it.
        topmost = find_widget(root, lambda widget: isinstance(widget, ttk.Checkbutton)
                              and str(widget.cget("variable")) == str(self.topmost))
        if topmost is not None:
            self.controls = topmost.master
            self.priority = tk.StringVar()
            self.priority_font = tkfont.Font(root=root, family=app.FONT, size=9)
            tk.Label(self.controls, textvariable=self.priority, bg=app.BG, fg=app.MUTED,
                     font=self.priority_font, anchor="w", justify="left").grid(
                row=2, column=0, columnspan=4, sticky="ew", pady=(6, 0))
            # Re-wrap when the window width changes.
            self.controls.bind("<Configure>", lambda _event: self.wrap_priority(), add="+")

        self.program_button.configure(text="检查更新")
        self.render()
        root.after(1000, self.check_updates_on_startup)

    # Substat priority

    def resolve_template(self):
        """The template ``render`` will apply, without changing any state."""
        automatic = self.auto_match.get()
        matched = self.echo.automatic_template if automatic and self.echo is not None else None
        automatic_template = (matched or self.last_matched_template) if automatic else None
        return automatic_template or self.manual_template or default_template()

    def wrap_priority(self):
        if self.priority is None:
            return
        width = self.controls.winfo_width()
        if width <= 1:
            width = 360
        self.priority.set("\n".join(
            wrap_substat_priority(self.priority_items, self.priority_font.measure, width - 4)
        ))

    def render(self):
        self.priority_items = substat_priority(self.resolve_template())
        if hasattr(self, "overlay"):
            self.overlay.priority = self.priority_items
        self.wrap_priority()
        super().render()

    # Check-only program update

    def check_updates_on_startup(self):
        # Only a Git checkout just checks. A release folder would install the update.
        if (app.ROOT / ".git").exists() and app.find_git() is not None:
            self.start_update("program", quiet=True)

    def start_update(self, target, *, quiet=False):
        is_checkout = (app.ROOT / ".git").exists() and app.find_git() is not None
        if target != "program" or not is_checkout:
            if not quiet:
                super().start_update(target)
            return
        if self.update_job is not None or self.program_updated:
            return
        title = "检查更新"
        output = None
        try:
            output = tempfile.TemporaryFile()
            process = subprocess.Popen(
                [sys.executable, "-m", "wuwa_local.check_update"], cwd=app.ROOT,
                stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        except OSError as error:
            if output is not None:
                output.close()
            if not quiet:
                self.show_update_error(title, str(error))
            return
        self.local_check = quiet
        self.update_job = process, output, target, title
        self.program_button.state(["disabled"])
        self.update_button.state(["disabled"])
        self.update_status.set("正在检查更新…")

    def poll_update(self):
        if self.update_job is None or self.local_check is None:
            return super().poll_update()
        process, output, _, title = self.update_job
        code = process.poll()
        if code is None:
            return
        self.update_job = None
        quiet, self.local_check = self.local_check, None
        with output:
            output.seek(0)
            details = output.read().decode("utf-8", errors="replace").strip()
        self.program_button.state(["!disabled"])
        self.update_button.state(["!disabled"])
        if code != 0 and quiet:
            logging.warning("Startup update check failed: %s", details[-1400:])
            self.update_status.set("检查更新失败")
        elif code != 0:
            self.show_update_error(title, details[-1400:] or f"检查脚本退出, 错误码 {code}")
        else:
            self.update_status.set("有新版本" if details.endswith("PROGRAM_AVAILABLE") else "已是最新")


def acquire_single_instance():
    """Return a mutex handle, or None when another score window is running.

    Two windows would draw two topmost overlays that keep covering each other.
    """
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    handle = kernel32.CreateMutexW(None, False, SINGLE_INSTANCE_MUTEX)
    if handle and ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        kernel32.CloseHandle(ctypes.c_void_p(handle))
        return None
    # The handle stays open for the life of the process.
    return handle


def install():
    """Make upstream's ``run`` build the local window."""
    app.ScoreWindow = LocalScoreWindow


def run(template):
    app.enable_dpi_awareness()
    if acquire_single_instance() is None:
        notice = tk.Tk()
        notice.withdraw()
        messagebox.showinfo("wuwa-score", "评分窗口已经在运行。请先关闭旧窗口，再重新启动。", parent=notice)
        notice.destroy()
        return
    install()
    app.run(template)

from contextlib import contextmanager
from pathlib import Path
from queue import SimpleQueue
import subprocess
from tempfile import TemporaryDirectory
import tkinter as tk
import unittest
from unittest.mock import patch

from wuwa_local import app as local_app
from wuwa_local.check_update import check_checkout
from wuwa_local.overlay import LocalOverlay
from wuwa_local.priority import substat_priority
from wuwa_score import app
from wuwa_score.git_support import find_git
from wuwa_score.recognition import Echo, StatAnchor, StatRow


@contextmanager
def local_window(template=None):
    root = tk.Tk()
    root.withdraw()
    try:
        with patch.object(tk.Misc, "after", lambda *args, **kwargs: None):
            window = local_app.LocalScoreWindow(root, template, SimpleQueue())
        yield window
    finally:
        root.destroy()


class TestLocalApp(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(app, "TEMPLATE_PREFERENCES",
                                       Path(directory) / "cache" / "score-preferences.json"))

    def test_window_uses_local_overlay_and_shows_priority(self):
        with local_window("今汐-通用") as window:
            self.assertIsInstance(window.overlay, LocalOverlay)
            self.assertIs(app.ScoreOverlay.__name__, "ScoreOverlay")
            self.assertEqual(substat_priority("今汐-通用"), window.priority_items)
            self.assertEqual(window.priority_items, window.overlay.priority)
            self.assertTrue(window.priority.get().startswith("暴击 = 暴击伤害"))
            self.assertEqual("检查更新", window.program_button.cget("text"))

    def test_detailed_overlay_merges_probabilities_and_appends_priority(self):
        echo = Echo(3, (), (StatRow("暴击", 10.5, "10.5%"), StatRow("暴击伤害", 21, "21%")),
                    anchors=(StatAnchor(.8, .4), StatAnchor(.8, .45)))
        with local_window("今汐-通用") as window:
            window.echo = echo
            window.render()
            overlay = window.overlay
            overlay._score = window.score
            overlay._paint(1600, 900, window.echo, window.score, "模板", mode="详细")
            texts = [overlay.canvas.itemcget(i, "text") for i in overlay.canvas.find_all()
                     if overlay.canvas.type(i) == "text"]
            self.assertFalse(any(text.startswith("理论最高分概率") for text in texts))
            self.assertFalse(any(text.startswith("≥") for text in texts))
            self.assertTrue(any(text.startswith("期望 ") for text in texts))
            self.assertTrue(any(text.startswith("暴击 = 暴伤") for text in texts))

            # Other modes keep upstream's summary.
            overlay._paint(1600, 900, window.echo, window.score, "模板", mode="标准")
            texts = [overlay.canvas.itemcget(i, "text") for i in overlay.canvas.find_all()
                     if overlay.canvas.type(i) == "text"]
            self.assertTrue(any(text.startswith("≥") for text in texts))

    @unittest.skipIf(find_git() is None, "Git is not installed")
    def test_checkout_check_reports_upstream_commits_without_merging(self):
        git = str(find_git())
        with TemporaryDirectory() as directory:
            upstream, local = Path(directory) / "upstream", Path(directory) / "local"

            def run(cwd, *args):
                return subprocess.run([git, "-c", "user.name=t", "-c", "user.email=t@t", *args],
                                      cwd=cwd, check=True, capture_output=True, text=True).stdout

            upstream.mkdir()
            run(upstream, "init", "-q", "-b", "main")
            run(upstream, "commit", "-q", "--allow-empty", "-m", "base")
            # Like the real checkout: main tracks the fork (origin), and
            # updates come from a separate "upstream" remote.
            fork = Path(directory) / "fork"
            run(directory, "clone", "-q", "--bare", str(upstream), str(fork))
            run(directory, "clone", "-q", str(fork), str(local))
            run(local, "remote", "add", "upstream", str(upstream))
            run(local, "commit", "-q", "--allow-empty", "-m", "local change")
            self.assertFalse(check_checkout(local, git, None))

            run(upstream, "commit", "-q", "--allow-empty", "-m", "upstream change")
            head = run(local, "rev-parse", "HEAD")
            self.assertTrue(check_checkout(local, git, None))
            self.assertEqual(head, run(local, "rev-parse", "HEAD"))


if __name__ == "__main__":
    unittest.main()

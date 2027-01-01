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
from wuwa_score.scoring import preview_score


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

    def test_priority_label_does_not_overlap_the_template_bar(self):
        with local_window("今汐-通用") as window:
            cells = {}
            for widget in window.controls.grid_slaves():
                info = widget.grid_info()
                row, column = int(info["row"]), int(info["column"])
                for offset in range(int(info["columnspan"])):
                    cell = (row, column + offset)
                    self.assertNotIn(cell, cells, f"{widget} overlaps {cells.get(cell)}")
                    cells[cell] = widget

    def paint(self, window, mode, width=1600, anchor=.8):
        overlay = window.overlay
        window.echo = Echo(3, (), (StatRow("暴击", 10.5, "10.5%"), StatRow("暴击伤害", 21, "21%")),
                           anchors=(StatAnchor(anchor, .4), StatAnchor(anchor, .45)))
        window.render()
        overlay._paint(width, 900, window.echo, window.score, "今汐-通用（自动匹配）", mode=mode)
        canvas = overlay.canvas
        texts = [canvas.itemcget(i, "text") for i in canvas.find_all() if canvas.type(i) == "text"]
        boxes = [canvas.coords(i) for i in canvas.find_all() if canvas.type(i) == "rectangle"]
        return texts, boxes[-1][2] - boxes[-1][0]

    def test_detailed_overlay_shows_expected_score_and_appends_priority(self):
        with local_window("今汐-通用") as window:
            texts, width = self.paint(window, "详细")
            score = window.score
            self.assertFalse(any(text.startswith("≥") for text in texts))
            self.assertIn(f"期望 {score.expected_score:.2f}", " ".join(texts))
            potential = next(text for text in texts if text.startswith("理论最高分 "))
            self.assertNotIn("概率", potential)
            self.assertTrue(any(text.startswith("暴击 = 暴伤") for text in texts))
            # Priority lines wrap inside the box the other lines need.
            with patch.object(local_app, "substat_priority", return_value=()):
                plain_texts, plain = self.paint(window, "详细")
            self.assertFalse(any(text.startswith("暴击 = 暴伤") for text in plain_texts))
            self.assertLessEqual(width, plain + 1)

            # Standard mode keeps upstream's summary.
            texts, _ = self.paint(window, "标准")
            self.assertTrue(any(text.startswith("≥") for text in texts))
            self.assertFalse(any(text.startswith("暴击 = 暴伤") for text in texts))

    def test_finished_echo_shows_its_score_instead_of_the_gap(self):
        subs = (StatRow("暴击", 10.5, "10.5%"), StatRow("暴击伤害", 21, "21%"), StatRow("攻击%", 11.6, "11.6%"),
                StatRow("共鸣技能", 11.6, "11.6%"), StatRow("攻击", 60, "60"))
        anchors = tuple(StatAnchor(.8, .3 + index * .05) for index in range(5))
        with local_window("今汐-通用") as window:
            window.echo = Echo(3, (), subs, anchors=anchors)
            window.render()
            score = window.score
            for mode in ("详细", "标准"):
                with self.subTest(mode=mode):
                    window.overlay._paint(1600, 900, window.echo, score, "今汐-通用（自动匹配）", mode=mode)
                    canvas = window.overlay.canvas
                    texts = [canvas.itemcget(i, "text") for i in canvas.find_all() if canvas.type(i) == "text"]
                    self.assertIn(f"达标 · {score.current_score:.2f} 分 · 双暴", texts)
                    self.assertFalse(any("超出" in text or "还差" in text for text in texts))

    def test_provisional_review_keeps_upstream_summary(self):
        # Upstream shows "暂估" with a ScorePreview, which has no forecast fields.
        subs = (StatRow("暴击", 10.5, "10.5%"), StatRow("暴击伤害", 21, "21%"))
        with local_window("今汐-通用") as window:
            echo = Echo(3, (), subs, anchors=(StatAnchor(.8, .4), StatAnchor(.8, .45)), review="确认中")
            preview = preview_score("今汐-通用", echo)
            for mode in ("详细", "标准"):
                with self.subTest(mode=mode):
                    window.overlay._paint(1600, 900, echo, preview, "今汐-通用（自动匹配）", mode=mode)
                    canvas = window.overlay.canvas
                    texts = [canvas.itemcget(i, "text") for i in canvas.find_all() if canvas.type(i) == "text"]
                    self.assertTrue(any("暂估" in text for text in texts))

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

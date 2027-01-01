"""Detailed overlay with a shorter potential line, the expected score and substat priority."""

from wuwa_score.overlay import MAIN_COLOR, POTENTIAL_COLOR, TEMPLATE_COLOR, TIER_COLOR, ScoreOverlay, final_summary
from wuwa_score.scoring import EchoScoreResult, format_target_probability

from .priority import wrap_substat_priority

# Short names keep the priority lines narrow. Only the overlay uses them.
PRIORITY_SHORT_NAMES = {"暴击伤害": "暴伤", "共鸣效率": "共效", "共鸣技能": "共技", "共鸣解放": "共解"}


class LocalOverlay(ScoreOverlay):
    """Rewrites the detailed summary box of a single Echo; everything else stays upstream's.

    The window sets ``priority`` before each ``show``.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.priority = ()
        self._drawn_priority = ()
        self._score = None
        self._mode = None

    def show(self, game, echo=None, score=None, *args, **kwargs):
        self._score = score
        if self.priority != self._drawn_priority:
            # Upstream skips redraws by its own state, which has no priority.
            self.drawn = None
            self._drawn_priority = self.priority
        super().show(game, echo, score, *args, **kwargs)

    def _paint(self, width, height, echo, score, template, status=None, mode="详细", *args, **kwargs):
        self._score = score
        self._mode = None if status is not None else mode
        try:
            super()._paint(width, height, echo, score, template, status, mode, *args, **kwargs)
        finally:
            self._mode = None

    def _paint_summary(self, width, height, summary, padding, beside_list):
        # While OCR is still confirming values ("暂估") upstream passes a
        # ScorePreview, which has only the current score and row scores.
        if self._mode is not None and isinstance(self._score, EchoScoreResult):
            summary = [self._final_line(text, color) for text, color in summary]
        # Upstream ends only the finished single-Echo detailed summary with
        # the "<template>评分" line. Reviews, comparisons and notices do not.
        if (self._mode == "详细" and isinstance(self._score, EchoScoreResult) and summary
                and summary[-1][1] == TEMPLATE_COLOR and summary[-1][0].endswith("评分")):
            summary = self._detailed_summary(width, summary, padding, beside_list)
        super()._paint_summary(width, height, summary, padding, beside_list)

    def _final_line(self, text, color):
        """For a finished Echo show the score itself, not its distance to the target.

        ``达标 · 超出 2.31 分 · 双暴`` becomes ``达标 · 42.31 分 · 双暴``.
        """
        score = self._score
        if text != final_summary(score):
            return text, color
        delta = round(score.current_score - score.target, 2)
        result = "达标" if delta > 0 else "未达标" if delta < 0 else "刚好达标"
        crit = "双暴" if score.double_crit_probability == 1 else "无双暴"
        return f"{result} · {score.current_score:.2f} 分 · {crit}", color

    def _detailed_summary(self, width, summary, padding, beside_list):
        """Show the expected score instead of the target line, then append priority lines.

        Upstream lines this does not recognize are kept as they are.
        """
        score = self._score
        lines = []
        for text, color in summary:
            if text.startswith("≥ "):
                text = f"期望 {score.expected_score:.2f} {format_target_probability(score.target_probability)}"
                color = MAIN_COLOR
            elif text.startswith("理论最高分 "):
                text = text.replace("  概率 ", "  ", 1)
            lines.append((text, color))
        if self.priority:
            # Wrap inside the box the other lines already need, and inside
            # upstream's limit when the box sits beside the stat list.
            limit = max(self._drawn_width(text, color) for text, color in lines)
            if beside_list:
                # Same space _paint_summary leaves between the stats and the materials.
                center = round(width * .44)
                limit = min(limit, 2 * (round(width * .525) - center) - 2 * padding)
            short = [(PRIORITY_SHORT_NAMES.get(name, name), points) for name, points in self.priority]
            lines += [(line, TIER_COLOR) for line in wrap_substat_priority(short, self.text_font.measure, limit)]
        return lines

    def _drawn_width(self, text, color):
        """Width at the size _paint_summary draws it: template and potential lines are smaller."""
        reduction = 2 if color == TEMPLATE_COLOR else 1 if color == POTENTIAL_COLOR else 0
        if not reduction:
            return self.text_font.measure(text)
        smaller = self.text_font.copy()
        smaller.configure(size=-(abs(self.text_font.cget("size")) - reduction))
        return smaller.measure(text)

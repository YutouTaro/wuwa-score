"""Detailed overlay with merged probability lines and substat priority."""

from wuwa_score.overlay import MAIN_COLOR, TIER_COLOR, ScoreOverlay

from .priority import format_short_probability, wrap_substat_priority

# Short names keep the priority lines narrow. Only the overlay uses them.
PRIORITY_SHORT_NAMES = {"暴击伤害": "暴伤", "共鸣效率": "共效", "共鸣技能": "共技", "共鸣解放": "共解"}


class LocalOverlay(ScoreOverlay):
    """Rewrites the detailed summary box; other modes stay upstream's.

    The window sets ``priority`` before each ``show``.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.priority = ()
        self._drawn_priority = ()
        self._score = None

    def show(self, game, echo=None, score=None, *args, **kwargs):
        self._score = score
        if self.priority != self._drawn_priority:
            # Upstream skips redraws by its own state, which has no priority.
            self.drawn = None
            self._drawn_priority = self.priority
        super().show(game, echo, score, *args, **kwargs)

    def _paint_summary(self, width, height, summary, line_height, padding):
        if self._score is not None and any(text.startswith("理论最高分概率") for text, _ in summary):
            summary = self._detailed_summary(summary, padding)
        super()._paint_summary(width, height, summary, line_height, padding)

    def _detailed_summary(self, summary, padding):
        """Merge each probability into its score line, then append priority lines.

        Upstream lines this does not recognize are kept as they are.
        """
        score = self._score
        lines = []
        for text, color in summary:
            if text.startswith("理论最高分概率"):
                continue
            if text.startswith("理论最高"):
                text = (f"理论最高 {score.potential_score:.2f} "
                        f"{format_short_probability(score.potential_score_probability)}")
            elif text.startswith("≥"):
                text = f"期望 {score.expected_score:.2f} {format_short_probability(score.target_probability)}"
                color = MAIN_COLOR
            lines.append((text, color))
        if self.priority:
            # The box is the widest line plus 4 paddings. Keep it at most 10%
            # wider than the box without the priority lines.
            widest = max(self.text_font.measure(text) for text, _ in lines)
            limit = int(widest * 1.1 + padding * 0.4)
            short = [(PRIORITY_SHORT_NAMES.get(name, name), points) for name, points in self.priority]
            lines += [(line, TIER_COLOR) for line in wrap_substat_priority(short, self.text_font.measure, limit)]
        return lines

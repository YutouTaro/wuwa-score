import unittest
from unittest.mock import patch

from wuwa_local import priority as local_priority
from wuwa_local.priority import format_substat_priority, substat_priority, wrap_substat_priority
from wuwa_score import scoring


class TestSubstatPriority(unittest.TestCase):
    def setUp(self):
        # Each test patches in its own weights under the same template name.
        local_priority._cache.clear()

    def priority(self, sub_props, skill_weight=(0, 0, 0, 0)):
        template = {"score_max": [50, 50, 50], "sub_props": sub_props, "skill_weight": list(skill_weight)}
        with patch("wuwa_score.scoring._selected_template", return_value=template):
            return substat_priority("测试模板")

    def test_ranks_by_top_roll_points_not_per_point_weight(self):
        priority = self.priority({"暴击": 2, "暴击伤害": 1, "攻击%": 1.1, "攻击": 0.1})
        self.assertEqual(["暴击", "暴击伤害", "攻击%", "攻击"], [name for name, _ in priority])
        self.assertEqual("暴击 = 暴击伤害 > 攻击% > 攻击", format_substat_priority(priority))

    def test_skill_weight_scales_skill_damage_substats(self):
        priority = dict(self.priority({"技能伤害加成": 1}, (0, 0.2, 0.65, 0.3)))
        self.assertNotIn("普攻", priority)
        self.assertAlmostEqual(11.6 * 0.2, priority["重击"])
        self.assertAlmostEqual(11.6 * 0.65, priority["共鸣技能"])
        self.assertAlmostEqual(11.6 * 0.3, priority["共鸣解放"])

    def test_zero_weight_substats_are_omitted(self):
        self.assertEqual((), self.priority({"生命": 0, "防御%": 0}))
        self.assertEqual("", format_substat_priority([]))

    def test_bundled_template(self):
        self.assertEqual(
            "暴击 = 暴击伤害 > 攻击% > 共鸣技能 > 攻击 > 共鸣解放 > 共鸣效率",
            format_substat_priority(substat_priority("今汐-通用")),
        )

    def test_wraps_only_before_comparison_signs(self):
        priority = substat_priority("今汐-通用")
        lines = wrap_substat_priority(priority, len, 16)
        self.assertEqual(["暴击 = 暴击伤害 > 攻击%", "> 共鸣技能 > 攻击", "> 共鸣解放 > 共鸣效率"], lines)
        # A name wider than the limit still stays whole on its own line.
        self.assertEqual(["暴击", "= 暴击伤害", "> 攻击%"], wrap_substat_priority(priority[:3], len, 1))
        self.assertEqual([format_substat_priority(priority)],
                         wrap_substat_priority(priority, len, 1000))

    def test_cache_reuses_rankings_until_templates_reload(self):
        first = substat_priority("今汐-通用")
        self.assertIs(first, substat_priority("今汐-通用"))
        with patch("wuwa_score.scoring._selected_template") as selected:
            substat_priority("今汐-通用")
            selected.assert_not_called()
        scoring.reload_templates()
        self.assertIsNot(first, substat_priority("今汐-通用"))
        self.assertEqual(first, substat_priority("今汐-通用"))


if __name__ == "__main__":
    unittest.main()

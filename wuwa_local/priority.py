"""Substat priority ranking per scoring template."""

from wuwa_score import scoring

# Rankings by resolved template name, valid for one loaded catalog only.
# reload_templates() replaces scoring._catalog, which drops the cache.
_cache = {}
_cache_catalog = None


def substat_priority(template_name):
    """Rank substats by the points one top-tier roll adds under this template.

    Per-point weights are not comparable across stats (Crit DMG rolls twice
    as high as Crit Rate), so rank by weight times the top roll value. Every
    substat shares one ``score_max``, so the order does not depend on cost.
    """
    global _cache_catalog
    catalog = scoring._catalog
    if catalog is not _cache_catalog:
        _cache.clear()
        _cache_catalog = catalog
    key = catalog.resolve(template_name)
    cached = _cache.get(key)
    if cached is not None:
        return cached
    template = scoring._selected_template(template_name)
    ranked = [(round(value * scoring._entry_weight(2, name, 4, template), 6), name)
              for name, value in scoring.MAX_SUBSTAT_VALUES.items()]
    # sorted() is stable, so tied stats keep their SUBSTAT_TIERS order.
    priority = tuple((name, points) for points, name in sorted(ranked, key=lambda item: -item[0])
                     if points > 0)
    _cache[key] = priority
    return priority


def _priority_segments(priority):
    """Split into ``["暴击", "= 暴击伤害", "> 攻击%"]``, one unbreakable piece per stat."""
    segments = []
    previous = None
    for name, points in priority:
        if previous is None:
            segments.append(name)
        else:
            segments.append(f"{'=' if points == previous else '>'} {name}")
        previous = points
    return segments


def format_substat_priority(priority):
    """Join ranked substats as ``暴击 = 暴击伤害 > 攻击%``."""
    return " ".join(_priority_segments(priority))


def wrap_substat_priority(priority, measure, max_width):
    """Wrap only before ``>`` or ``=`` so a stat name never splits across lines."""
    lines = []
    for segment in _priority_segments(priority):
        candidate = f"{lines[-1]} {segment}" if lines else segment
        if lines and measure(candidate) <= max_width:
            lines[-1] = candidate
        else:
            lines.append(segment)
    return lines


def format_short_probability(probability):
    """Three significant digits, e.g. ``12.3%`` or ``0.0456%``; no exponent form."""
    if 0 < probability < 0.00001:
        return "<0.001%"
    return f"{probability * 100:.3g}%"

"""The card slider: one finding's rule, re-run by the same engine across a range of one input.

Every slider position is a real engine run (no second copy of the rules in JavaScript), and each place
where the verdict changes is narrowed by bisection, so the page can mark the limit exactly and switch
the stamp the moment the slider crosses it. Range, step count and precision live in config/api.json.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable
from typing import Any

from nyata import config
from nyata.inputs import Values, catalogue
from nyata.schema import Finding

Check = Callable[[Values], list[Finding]]


class SweepError(Exception):
    def __init__(self, key: str):
        super().__init__(key)
        self.key = key


def _settings() -> dict[str, Any]:
    return config.load("api")["sweep"]


def _nice(x: float) -> float:
    """1, 2 or 5 times a power of ten, at least x."""
    p = 10 ** math.floor(math.log10(x))
    return next(m * p for m in (1, 2, 5, 10) if m * p >= x)


def grid(base: float, margin: float | None, cap: float) -> tuple[float, float, float]:
    """(min, max, step) for a slider that sits on `base` and reaches past the rule's limit."""
    s = _settings()
    lo, hi = base * s["span"][0], base * s["span"][1]
    if margin:
        m = min(max(margin, 1 / margin), s["max_margin"]) * s["margin_pad"]
        lo, hi = min(lo, base / m), max(hi, base * m)
    hi = min(hi, cap)
    step = _nice((hi - lo) / s["steps"])
    if base.is_integer() and step < 1:
        step = 1.0
    below = max(0, math.floor((base - lo) / step))
    while below and base - below * step <= 0:
        below -= 1
    above = max(1, math.ceil((hi - base) / step))
    return base - below * step, base + above * step, step


def _round(x: float) -> float:
    return float(f"{x:.{_settings()['significant_digits']}g}")


def _key(f: Finding | None) -> tuple[str, str] | None:
    return (f.status.value, f.message_key) if f else None


def _with(values: Values, comp: str, field: str, x: float) -> Values:
    out = {c: dict(f) for c, f in values.items()}
    out[comp][field] = x
    return out


def run(values: Values, check: Check, rule_id: str, target: str, render: Callable) -> dict[str, Any]:
    """Status of `rule_id` at every step of `target` (e.g. 'panel.pmax_w') plus the exact flip points."""
    comp, _, field = target.partition(".")
    spec = catalogue().get(comp, {}).get(field)
    base = values.get(comp, {}).get(field)
    if spec is None or spec.get("kind") != "number" or not isinstance(base, int | float) or base <= 0:
        raise SweepError("bad_sweep")
    started = time.perf_counter()

    def at(x: float) -> Finding | None:
        return next((f for f in check(_with(values, comp, field, x)) if f.rule_id == rule_id), None)

    here = at(float(base))
    if here is None:
        raise SweepError("bad_sweep")
    cap = config.load("api")["request"]["max_abs_number"]
    lo, hi, step = grid(float(base), here.margin, cap)
    n = round((hi - lo) / step)
    xs = [_round(lo + i * step) for i in range(n + 1)]
    found = [at(x) for x in xs]
    key = [_key(f) for f in found]
    # The math at every grid step, so the card's "Show the math" panel follows the slider exactly.
    points = [
        {"x": x, "substitution": f.substitution, "margin": f.margin} if f is not None else {"x": x}
        for x, f in zip(xs, found, strict=True)
    ]
    segments: list[dict[str, Any]] = []
    flips: list[dict[str, Any]] = []
    for i, x in enumerate(xs):
        if segments and key[i] == key[i - 1]:
            segments[-1]["to"] = _round(x)
            continue
        if segments:
            a, b = xs[i - 1], x
            for _ in range(_settings()["bisect_iterations"]):
                mid = (a + b) / 2
                if _key(at(mid)) == key[i - 1]:
                    a = mid
                else:
                    b = mid
            if key[i - 1] and key[i] and key[i - 1][0] != key[i][0]:
                flips.append({"at": _round(b), "from": key[i - 1][0], "to": key[i][0]})
        f = found[i]
        seg = {"from": _round(x), "to": _round(x), "status": None, "status_label": None, "message": None}
        if f is not None:
            row = render([f])[0]
            seg.update(
                status=f.status.value,
                status_label=row["status_label"],
                message=row["message"],
                substitution=f.substitution,
                bound=row["bound"],
            )
        segments.append(seg)
    return {
        "rule_id": rule_id,
        "input": target,
        "unit": spec.get("unit", ""),
        "value": base,
        "min": _round(lo),
        "max": _round(hi),
        "step": step,
        "segments": segments,
        "points": points,
        "flips": flips,
        "ms": round((time.perf_counter() - started) * 1000, 1),
    }

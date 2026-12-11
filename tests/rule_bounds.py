"""A frozen copy of the limits the rule tests run against.

Rule tests pass these in explicitly, so a sourced limit can move in config/bounds.json without
rewriting the arithmetic tests. test_rules_bench.py runs the live file against the bench sets.
"""

SRC = "https://example.org/source"


def _b(value, unit, kind="limit"):
    return {
        "value": value,
        "unit": unit,
        "kind": kind,
        "source_url": SRC,
        "accessed": "2026-12-11",
        "note": "test",
    }


BOUNDS = {
    "stc_irradiance": _b(1000, "W/m2"),
    "eta_commercial_max": _b(0.25, "fraction", "typical"),
    "eta_certified_max_large": _b(0.294, "fraction"),
    "eta_large_module_min_area": _b(1.4, "m2"),
    "eta_certified_max": _b(0.344, "fraction"),
    "eta_single_junction_limit": _b(0.337, "fraction"),
    "pv_power_tolerance": _b(0.05, "fraction", "tolerance"),
    "ff_max_silicon_module": _b(0.86, "fraction"),
    "ff_typical_min": _b(0.7, "fraction", "typical"),
    "ff_label_is_voc_isc": _b(0.97, "fraction", "tolerance"),
    "lead_acid_wh_per_kg_typical": _b(50, "Wh/kg", "typical"),
    "lead_acid_wh_per_kg_hard": _b(170, "Wh/kg"),
    "lifepo4_wh_per_kg_typical": _b(160, "Wh/kg", "typical"),
    "lifepo4_wh_per_kg_hard": _b(240, "Wh/kg"),
    "nmc_wh_per_kg_typical": _b(260, "Wh/kg", "typical"),
    "nmc_wh_per_kg_hard": _b(360, "Wh/kg"),
    "battery_capacity_tolerance": _b(0.05, "fraction", "tolerance"),
    "lifepo4_nominal_cell_v": _b(3.2, "V"),
    "lifepo4_continuous_c_rate": _b(1.0, "C", "typical"),
    "inverter_efficiency_dc": _b(0.9, "fraction", "assumption"),
    "accessory_socket_max_a": _b(20, "A"),
    "pv_isc_safety_factor": _b(1.25, "factor"),
    "voc_temp_coeff_default": _b(-0.0035, "1/C", "assumption"),
    "mppt_charge_v_factor": _b(1.225, "factor", "typical"),
    "lifepo4_usable_dod": _b(0.9, "fraction", "assumption"),
    "lead_acid_usable_dod": _b(0.5, "fraction", "assumption"),
    "performance_ratio_mppt": _b(0.7, "fraction", "assumption"),
    "performance_ratio_pwm": _b(0.57, "fraction", "assumption"),
    "performance_ratio_unknown": _b(0.6, "fraction", "assumption"),
}


def without(*names):
    return {k: v for k, v in BOUNDS.items() if k not in names}


def plus(**extra):
    out = dict(BOUNDS)
    for name, (value, unit, kind) in extra.items():
        out[name] = _b(value, unit, kind)
    return out


def unsourced(name, how):
    """BOUNDS with one entry's source taken away: the key dropped, emptied, or not an https:// link."""
    out = {k: dict(v) for k, v in BOUNDS.items()}
    if how == "dropped":
        del out[name]["source_url"]
    elif how == "empty":
        out[name]["source_url"] = ""
    elif how == "blank":
        out[name]["source_url"] = "   "
    elif how == "http":
        out[name]["source_url"] = "http://example.org/source"
    elif how == "no-value":
        del out[name]["value"]
    elif how == "bad-value":
        out[name]["value"] = "about 0.3"
    elif how == "no-unit":
        out[name]["unit"] = ""
    else:
        raise ValueError(how)
    return out


UNSOURCED_WAYS = ("dropped", "empty", "blank", "http", "no-value", "bad-value", "no-unit")

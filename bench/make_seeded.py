"""Generate the seeded listings seed-006 onward from the planted-defect specs below.

Each spec is one recreated listing (invented brand, labelled "recreated listing"): its text, the claims a careful
reader would take from it (with the exact quote), and the answer key -- the finding the planted defect must
produce, worked out from the planted numbers, not from running the engine. `make bench` then measures how many
planted findings the engine catches. Run: `uv run python bench/make_seeded.py` (rewrites bench/seeded/seed-0NN.json
for the ids below; seed-001..005 are hand-written and left alone).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent / "seeded"
FIRST_ID = 6
UNITS = {"_w": "W", "_v": "V", "_a": "A", "_ah": "Ah", "_wh": "Wh", "_mm": "mm", "_kg": "kg", "hours": "h"}


def unit(field: str) -> str:
    for tail, u in UNITS.items():
        if field.endswith(tail):
            return u
    return "h/day" if field == "peak_sun_hours" else ""


def c(cid: str, comp: str, field: str, value: float | str, quote: str) -> dict:
    prov = {"kind": "quote", "quote": quote}
    return {
        "id": cid,
        "component": comp,
        "field": field,
        "value": value,
        "unit": unit(field),
        "provenance": prov,
    }


def psh(value: float, place: str) -> dict:
    note = f"{place}: sun hours a buyer would be shown for this listing's stated town (bench assumption, not quoted)"
    prov = {"kind": "assumption", "note": note}
    return {
        "id": "psh",
        "component": "kit",
        "field": "peak_sun_hours",
        "value": value,
        "unit": "h/day",
        "provenance": prov,
    }


def e(rule: str, status: str, working: str, reason: str | None = None) -> dict:
    out = {"rule_id": rule, "status": status, "working": working}
    if reason:
        out["reason"] = reason
    return out


def panel_overrated(lang, brand, p, length, width, vmp, text):
    eta = p / (length * width / 1e6 * 1000)
    claims = [
        c("pmax", "panel", "pmax_w", p, f"{p}W"),
        c("length", "panel", "length_mm", length, f"{length} x {width}"),
        c("width", "panel", "width_mm", width, f"{length} x {width}"),
        c("vmp", "panel", "vmp_v", vmp, f"{vmp}V"),
    ]
    work = (
        f"eta = {p} W / ({length * width / 1e6:.3f} m2 x 1000 W/m2) = {eta:.3f} > 0.337 single-junction limit"
    )
    return lang, brand, text, claims, [e("PV-01", "impossible", work, "above-single-junction")]


def panel_label(lang, brand, p, vmp, imp, voc, isc, text, planted):
    claims = [
        c("pmax", "panel", "pmax_w", p, f"{p}W"),
        c("vmp", "panel", "vmp_v", vmp, f"Vmp {vmp}V"),
        c("imp", "panel", "imp_a", imp, f"Imp {imp}A"),
        c("voc", "panel", "voc_v", voc, f"Voc {voc}V"),
        c("isc", "panel", "isc_a", isc, f"Isc {isc}A"),
    ]
    ff = p / (voc * isc)
    mpp = vmp * imp
    work = f"Vmp x Imp = {mpp:.1f} W vs {p} W; FF = {p} / ({voc} x {isc}) = {ff:.3f}"
    if planted == "honest":
        return lang, brand, text, claims, [e("PV-02", "possible", work + " (0.70..0.86, within 5%)")]
    reason = "voc-isc-label" if planted == "voc-isc" else "vmp-imp-mismatch"
    return lang, brand, text, claims, [e("PV-02", "inconsistent", work, reason)]


def panel_cells(lang, brand, length, width, cells, cl, cw, text):
    claims = [
        c("length", "panel", "length_mm", length, f"{length} x {width}"),
        c("width", "panel", "width_mm", width, f"{length} x {width}"),
        c("cells", "panel", "cells", cells, f"{cells} "),
        c("cell_l", "panel", "cell_length_mm", cl, f"{cl} x {cw}"),
        c("cell_w", "panel", "cell_width_mm", cw, f"{cl} x {cw}"),
    ]
    work = f"{cells} x {cl} x {cw} mm = {cells * cl * cw / 1e6:.3f} m2 > panel {length * width / 1e6:.3f} m2"
    return lang, brand, text, claims, [e("PV-03", "inconsistent", work, "cells-exceed-panel")]


def battery(lang, brand, chem, chem_q, v, ah, wh, kg, text, planted):
    claims = [c("chem", "battery", "chemistry", chem, chem_q), c("v", "battery", "nominal_v", v, f"{v}V")]
    claims.append(c("ah", "battery", "capacity_ah", ah, f"{ah}Ah"))
    if wh:
        claims.append(c("wh", "battery", "energy_wh", wh, f"{wh}Wh"))
    if kg:
        claims.append(c("kg", "battery", "mass_kg", kg, f"{kg}kg"))
    energy = wh or v * ah
    if planted == "wh":
        work = f"{v} V x {ah} Ah = {v * ah} Wh; stated {wh} Wh (gap > 5% for any pack voltage)"
        return lang, brand, text, claims, [e("BT-01", "inconsistent", work, "wh-not-v-times-ah")]
    hard = {"lifepo4": 240, "lead_acid": 170}[chem]
    work = f"{energy} Wh / {kg} kg = {energy / kg:.0f} Wh/kg > {chem} hard ceiling {hard} Wh/kg"
    return lang, brand, text, claims, [e("BT-02", "impossible", work, "above-hard")]


def inverter(lang, brand, head, cont, peak, v, plug_q, text):
    claims = [
        c("headline", "inverter", "headline_w", head, f"{head}W"),
        c("cont", "inverter", "continuous_w", cont, f"{cont}W"),
        c("v", "inverter", "battery_v", v, f"{v}V"),
    ]
    if peak:
        claims.append(c("peak", "inverter", "peak_w", peak, f"{peak}W "))
        work = f"headline {head} W = peak {peak} W; continuous {cont} W"
        return lang, brand, text, claims, [e("IN-01", "inconsistent", work, "peak-as-rated")]
    claims.append(c("plug", "inverter", "connection", "accessory_socket", plug_q))
    work = f"{cont} W / ({v} V x 0.9) = {cont / (v * 0.9):.0f} A > 20 A accessory socket"
    return lang, brand, text, claims, [e("IN-02", "impossible", work, "above-socket")]


def kit(lang, brand, n, pw, chem, chem_q, v, ah, load, load_q, hours, hours_q, sun, place, text):
    claims = [
        c("panels", "kit", "panel_count", n, f"{n} x {pw}W"),
        c("panel_w", "panel", "pmax_w", pw, f"{n} x {pw}W"),
        c("chem", "battery", "chemistry", chem, chem_q),
        c("v", "battery", "nominal_v", v, f"{v}V {ah}Ah"),
        c("ah", "battery", "capacity_ah", ah, f"{v}V {ah}Ah"),
        c("use", "usage", "load", load, load_q),
        c("hours", "usage", "hours", hours, hours_q),
        psh(sun, place),
    ]
    work = (
        f"{load} for {hours} h needs more than the usable battery ({v} V x {ah} Ah x DoD) and the panels give"
    )
    return lang, brand, text, claims, [e("KT-03", "unsupported", work, "shortfall")]


def controller(lang, brand, kind, amps, vmax, n, pw, voc, text):
    claims = [
        c("type", "controller", "type", kind, kind.upper()),
        c("amps", "controller", "rated_current_a", amps, f"{amps}A"),
        c("vmax", "controller", "max_pv_voc_v", vmax, f"{vmax}V"),
        c("panels", "kit", "panel_count", n, f"{n} x {pw}W"),
        c("series", "kit", "series_count", n, f"{n} x {pw}W"),
        c("panel_w", "panel", "pmax_w", pw, f"{n} x {pw}W"),
        c("voc", "panel", "voc_v", voc, f"Voc {voc}V"),
    ]
    work = f"{voc} V x {n} in series = {voc * n:.1f} V at 25 C > controller maximum {vmax} V"
    return lang, brand, text, claims, [e("CC-02", "inconsistent", work, "voc-above-max")]


SPECS = [
    panel_overrated(
        "en",
        "Lumora",
        400,
        1000,
        600,
        18,
        "Lumora 400W Mono Solar Panel, compact 1000 x 600 mm frame. 18V nominal, Vmp 18V. Ideal for camper vans.",
    ),
    panel_overrated(
        "ms",
        "Teraju Solar",
        250,
        800,
        540,
        18,
        "Panel Solar Teraju 250W mono, saiz kecil 800 x 540 mm sahaja! Voltan kerja 18V. Sesuai untuk bot dan dusun.",
    ),
    panel_overrated(
        "id",
        "Surya Kencana",
        600,
        1200,
        700,
        36,
        "Panel Surya Kencana 600W monocrystalline ukuran 1200 x 700 mm. Tegangan kerja 36V. Garansi 10 tahun.",
    ),
    panel_label(
        "en",
        "Pelita Green",
        100,
        18.2,
        5.49,
        21.8,
        5.84,
        "Pelita Green 100W 12V mono panel. Pmax 100W, Vmp 18.2V, Imp 5.49A, Voc 21.8V, Isc 5.84A. Aluminium frame.",
        "honest",
    ),
    panel_label(
        "ms",
        "Arunika",
        150,
        18.5,
        8.11,
        22.3,
        8.6,
        "Panel solar Arunika 150W. Pmax 150W, Vmp 18.5V, Imp 8.11A, Voc 22.3V, Isc 8.6A. Kaca tempered, bingkai aluminium.",
        "honest",
    ),
    panel_label(
        "id",
        "Nusasol",
        50,
        18.0,
        2.78,
        21.6,
        2.95,
        "Nusasol panel surya 50W. Pmax 50W, Vmp 18.0V, Imp 2.78A, Voc 21.6V, Isc 2.95A. Cocok untuk lampu kebun.",
        "honest",
    ),
    panel_label(
        "en",
        "Ombak Energy",
        200,
        18.0,
        9.0,
        22.0,
        11.0,
        "Ombak Energy 200W rigid panel. Pmax 200W, Vmp 18.0V, Imp 9.0A, Voc 22.0V, Isc 11.0A. 25-year output warranty.",
        "vmp-imp",
    ),
    panel_label(
        "ms",
        "Bayu Volt",
        300,
        30.0,
        8.0,
        36.5,
        10.2,
        "Bayu Volt 300W panel mono. Pmax 300W, Vmp 30.0V, Imp 8.0A, Voc 36.5V, Isc 10.2A. Untuk sistem 24V.",
        "vmp-imp",
    ),
    panel_label(
        "id",
        "Merbau Power",
        150,
        18.0,
        6.5,
        22.0,
        8.5,
        "Merbau Power panel 150W. Pmax 150W, Vmp 18.0V, Imp 6.5A, Voc 22.0V, Isc 8.5A. Untuk aki 12V.",
        "vmp-imp",
    ),
    panel_label(
        "en",
        "Kirana",
        160,
        18.6,
        8.6,
        22.4,
        7.14,
        "Kirana 160W mono panel. Pmax 160W, Vmp 18.6V, Imp 8.6A, Voc 22.4V, Isc 7.14A. Junction box IP68.",
        "voc-isc",
    ),
    panel_label(
        "ms",
        "Cahaya Desa",
        100,
        17.8,
        5.62,
        21.5,
        4.65,
        "Cahaya Desa panel 100W. Pmax 100W, Vmp 17.8V, Imp 5.62A, Voc 21.5V, Isc 4.65A. Siap kabel MC4.",
        "voc-isc",
    ),
    panel_label(
        "id",
        "Lintang",
        120,
        18.0,
        6.67,
        22.0,
        5.45,
        "Lintang panel surya 120W. Pmax 120W, Vmp 18.0V, Imp 6.67A, Voc 22.0V, Isc 5.45A. Rangka aluminium.",
        "voc-isc",
    ),
    panel_cells(
        "en",
        "Halcyon Ridge",
        1200,
        540,
        36,
        182,
        182,
        "Halcyon Ridge 200W panel, 1200 x 540 x 30 mm, 36 full-size 182 x 182 mm cells for maximum output.",
    ),
    panel_cells(
        "ms",
        "Seri Mentari",
        700,
        510,
        32,
        166,
        83,
        "Panel Seri Mentari 100W, saiz 700 x 510 mm, 32 sel separuh 166 x 83 mm. Ringan dan mudah dipasang.",
    ),
    panel_cells(
        "id",
        "Rimba Daya",
        1300,
        700,
        72,
        210,
        105,
        "Rimba Daya panel 300W, dimensi 1300 x 700 mm, 72 sel half-cut 210 x 105 mm teknologi terbaru.",
    ),
    battery(
        "en",
        "Voltara",
        "lifepo4",
        "LiFePO4",
        12,
        100,
        2000,
        None,
        "Voltara LiFePO4 battery 12V 100Ah, a full 2000Wh of storage. 4000 cycles, built-in BMS.",
        "wh",
    ),
    battery(
        "ms",
        "Tenaga Jitu",
        "lifepo4",
        "LiFePO4",
        24,
        100,
        5120,
        None,
        "Bateri Tenaga Jitu LiFePO4 24V 100Ah, simpanan 5120Wh. Sesuai untuk rumah kebun.",
        "wh",
    ),
    battery(
        "id",
        "Aki Andalan",
        "lifepo4",
        "LiFePO4",
        12,
        200,
        4800,
        None,
        "Baterai Aki Andalan LiFePO4 12V 200Ah kapasitas 4800Wh. Untuk PLTS rumah dan perahu.",
        "wh",
    ),
    battery(
        "en",
        "FeatherCell",
        "lifepo4",
        "LiFePO4",
        12.8,
        200,
        2560,
        8,
        "FeatherCell LiFePO4 12.8V 200Ah, 2560Wh in a pack that weighs only 8kg. Carry it anywhere.",
        "light",
    ),
    battery(
        "ms",
        "Ringan Kuasa",
        "lifepo4",
        "LiFePO4",
        12.8,
        100,
        1280,
        4.5,
        "Ringan Kuasa bateri LiFePO4 12.8V 100Ah 1280Wh, berat 4.5kg sahaja. Muat dalam beg galas.",
        "light",
    ),
    battery(
        "id",
        "Daya Enteng",
        "lifepo4",
        "LiFePO4",
        12.8,
        280,
        3584,
        12,
        "Baterai Daya Enteng LiFePO4 12.8V 280Ah 3584Wh, bobot hanya 12kg. Cocok untuk van camping.",
        "light",
    ),
    battery(
        "en",
        "IronDeep",
        "lead_acid",
        "AGM",
        12,
        100,
        None,
        6.5,
        "IronDeep AGM deep cycle 12V 100Ah, maintenance free and only 6.5kg. Fits under any seat.",
        "light",
    ),
    battery(
        "ms",
        "Pusaka Gel",
        "lead_acid",
        "gel",
        12,
        200,
        None,
        11,
        "Bateri gel Pusaka 12V 200Ah, berat 11kg sahaja. Tahan lama untuk sistem solar.",
        "light",
    ),
    battery(
        "id",
        "Aki Kering Prima",
        "lead_acid",
        "Aki kering",
        12,
        150,
        None,
        8,
        "Aki kering Prima 12V 150Ah, deep cycle, berat cuma 8kg. Untuk PLTS dan UPS.",
        "light",
    ),
    inverter(
        "en",
        "Stratus",
        5000,
        2500,
        5000,
        24,
        None,
        "Stratus 5000W pure sine inverter 24V. Continuous 2500W, peak 5000W surge. LCD display.",
    ),
    inverter(
        "ms",
        "Arus Mantap",
        4000,
        2000,
        4000,
        12,
        None,
        "Inverter Arus Mantap 4000W gelombang sinus tulen 12V. Kuasa berterusan 2000W, puncak 4000W ketika mula.",
    ),
    inverter(
        "id",
        "Gelombang Jaya",
        6000,
        3000,
        6000,
        48,
        None,
        "Inverter Gelombang Jaya 6000W sinus murni 48V. Daya kontinu 3000W, puncak 6000W saat start.",
    ),
    inverter(
        "en",
        "RoadCharge",
        1000,
        1000,
        None,
        12,
        "cigarette lighter",
        "RoadCharge 1000W car inverter, 12V to 230V. Continuous 1000W. Just plug into the cigarette lighter.",
    ),
    inverter(
        "ms",
        "Kembara",
        800,
        800,
        None,
        12,
        "soket pemetik api",
        "Inverter kereta Kembara 800W, 12V ke 240V. Kuasa 800W berterusan. Cucuk terus ke soket pemetik api kereta.",
    ),
    inverter(
        "id",
        "Mudik",
        600,
        600,
        None,
        12,
        "colokan pemantik rokok",
        "Inverter mobil Mudik 600W, 12V ke 220V, daya 600W terus-menerus. Tinggal tancap ke colokan pemantik rokok.",
    ),
    kit(
        "en",
        "HomeSun Starter",
        2,
        150,
        "lead_acid",
        "lead acid",
        12,
        100,
        "aircond_1hp",
        "1HP air conditioner",
        10,
        "10 hours",
        4.6,
        "Johor Bahru",
        "HomeSun Starter solar set: 2 x 150W panels, 12V 100Ah lead acid battery, 1500W inverter. Runs a 1HP air conditioner for 10 hours a night.",
    ),
    kit(
        "ms",
        "Kampung Terang",
        1,
        200,
        "lifepo4",
        "LiFePO4",
        12,
        50,
        "aircond_1hp",
        "aircond 1HP",
        6,
        "6 jam",
        4.8,
        "Kuala Lumpur",
        "Set solar Kampung Terang: 1 x 200W panel, bateri LiFePO4 12V 50Ah, inverter 1000W. Boleh hidupkan aircond 1HP selama 6 jam.",
    ),
    kit(
        "id",
        "Pompa Lestari",
        1,
        100,
        "lead_acid",
        "aki",
        12,
        40,
        "water_pump_125w",
        "pompa air 125W",
        12,
        "12 jam",
        4.5,
        "Surabaya",
        "Paket PLTS Pompa Lestari: 1 x 100W panel, aki 12V 40Ah, inverter 500W. Kuat jalankan pompa air 125W selama 12 jam.",
    ),
    controller(
        "en",
        "Tidewater",
        "mppt",
        40,
        100,
        3,
        400,
        45.6,
        "Tidewater MPPT 40A charge controller, max PV input 100V. Supplied with 3 x 400W panels wired in series (Voc 45.6V each).",
    ),
    controller(
        "ms",
        "Jalur Suria",
        "pwm",
        30,
        50,
        2,
        300,
        44.8,
        "Pengawal cas PWM Jalur Suria 30A, voltan PV maksimum 50V. Pakej dengan 2 x 300W panel bersiri, Voc 44.8V setiap satu.",
    ),
    controller(
        "id",
        "Sinar Tani",
        "mppt",
        60,
        150,
        4,
        450,
        49.5,
        "Solar charge controller MPPT Sinar Tani 60A, input PV maks 150V. Paket 4 x 450W panel dirangkai seri, Voc 49.5V.",
    ),
]


def build() -> list[dict]:
    out = []
    for n, (lang, brand, text, claims, expected) in enumerate(SPECS, start=FIRST_ID):
        for cl in claims:
            q = cl["provenance"].get("quote")
            if q is not None and q not in text:
                raise SystemExit(f"seed-{n:03d}: quote {q!r} not in text")
        title = text.split(".")[0].split(",")[0].split(":")[0]
        out.append(
            {
                "id": f"seed-{n:03d}",
                "language": lang,
                "brand": brand,
                "title": title,
                "text": text,
                "claims": claims,
                "expected": expected,
                "label": "recreated listing",
            }
        )
    return out


def main() -> int:
    for listing in build():
        (OUT / f"{listing['id']}.json").write_text(
            json.dumps(listing, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    print(f"wrote {len(SPECS)} listings from seed-{FIRST_ID:03d}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

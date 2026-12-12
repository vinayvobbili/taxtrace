"""The Insights screen's charts, shaped from each year's figures (`insights.year_figures`): the page only draws them.

Each chart is worked out here so the charts can't disagree: the Sankey's every box passes on what it takes in, the
waterfall's steps land on line 11, line 15 and the refund or what's owed, and the bracket staircase holds the taxable
income slice by slice. A chart with nothing to show says why, in plain words, and never fills a gap with a guess.
"""

from __future__ import annotations

from datetime import date

from . import brackets

ROUNDING = 5  # dollars: a gap this small between the income and where it went is the forms' rounding, not a figure

NOTES = {
    "depreciation": "Not money spent: the building's wear, deducted each year, so this much rent was never taxed.",
    "deductions": "The first slice of income the IRS never taxes: the standard deduction, and QBI's if any.",
    "itemized": "Itemized deductions: money spent on what Schedule A counts (mortgage interest, state tax, charity).",
    "pretax": "Saved before tax: in the 401(k) and the HSA, it isn't income this year.",
    "rentCash": "The rental's bills: mortgage interest, property tax, insurance, repairs and the rest.",
    "adjustments": "Line 10's adjustments: an IRA or HSA deduction, student loan interest and the like.",
    "taxable": "What's left for the brackets after every deduction (line 15).",
    "takeHome": "What's kept after every tax, before the household's own spending.",
    "fica": "Social Security (up to the year's wage base) and Medicare, on the wages (W-2 boxes 4 and 6).",
    "other": "The rest of line 9's total income, lines not split out here (Social Security, a state refund...).",
    "losses": "Income a loss cancelled: a capital loss, a rental loss, or what a limit took back.",
    "federal": "Form 1040 line 24: the year's federal tax, after credits.",
}


def _add(nodes: list, node_id: str, label: str, col: int, value: int, hue: str = "", end: bool = False,
         note: str = "", derived: str = "") -> None:
    if value > 0:
        nodes.append({"id": node_id, "label": label, "col": col, "value": value, "hue": hue or node_id, "end": end,
                      "note": note or NOTES.get(node_id, ""), "derived": derived})


def pieces(fig: dict) -> dict | None:
    """What came in and where it went before the brackets: the Sankey's first three columns and the waterfall's first
    run. None when the year lacks line 11 or line 15. The two sides balance to the dollar: a gap is "other income"
    (or "losses and limits") when it's bigger than rounding, and the forms' rounding otherwise."""
    lines, rent = fig["lines"], fig["rental"] or {}
    if "agi" not in lines or "taxable" not in lines:
        return None
    pretax = None if fig["k401"] is None else fig["k401"] + (fig["hsa"] or 0)
    wages = lines.get("wages")
    came = {"wages": (wages or 0) + (pretax or 0), "rent": rent.get("rent", 0),
            "interest": lines.get("interest", 0) + lines.get("dividends", 0), "gains": max(0, lines.get("gains", 0))}
    kept = {"pretax": pretax or 0, "rentCash": rent.get("bills", 0), "depreciation": rent.get("depreciation", 0),
            "adjustments": lines.get("adjustments", 0), "deductions": lines["agi"] - lines["taxable"],
            "taxable": lines["taxable"]}
    gap = sum(kept.values()) - sum(came.values())
    came["other"], kept["losses"] = (gap, 0) if gap >= ROUNDING else (0, -gap) if gap <= -ROUNDING else (0, 0)
    if abs(gap) < ROUNDING:  # rounding: it rides on the biggest source
        top = max(came, key=came.get)
        came[top] += gap
    return {"came": came, "kept": kept, "gross": sum(came.values()), "wages_read": wages is not None}


def sankey(fig: dict) -> dict:
    """Where each dollar went: nodes in four columns and the links between them; {"missing": why} when it can't be."""
    p = pieces(fig)
    if p is None:
        return {"missing": f"{fig['year']} has no line 11 or line 15 to start from"}
    came, kept, itemized = p["came"], p["kept"], fig["itemized"]
    nodes: list[dict] = []
    other = NOTES["other"] + ("" if p["wages_read"] else " The wages line wasn't read, so they're in here too.")
    for key, label in (("wages", "Wages"), ("rent", "Rent"), ("interest", "Interest & dividends"),
                       ("gains", "Stock gains"), ("other", "Other income")):
        _add(nodes, key, label, 0, came[key], note=other if key == "other" else "",
             derived="what line 9 holds beyond the lines shown" if key == "other" else "")
    _add(nodes, "gross", "Everything that came in", 1, p["gross"])
    labels = {"pretax": "401(k) and HSA", "rentCash": "Rental bills", "depreciation": "Depreciation",
              "adjustments": "Adjustments", "deductions": "Itemized deductions" if itemized else "Deductions",
              "taxable": "Taxable income", "losses": "Losses and limits"}
    ends = {"pretax", "rentCash", "adjustments", "losses"} | ({"deductions"} if itemized else set())
    for key, label in labels.items():
        _add(nodes, key, label, 2, kept[key], hue="standard" if key == "deductions" else "", end=key in ends,
             note=NOTES["itemized"] if key == "deductions" and itemized else "",
             derived="line 11 less line 15" if key == "deductions" else "")
    links = [[k, "gross", v] for k, v in came.items() if v > 0] + [["gross", k, v] for k, v in kept.items() if v > 0]
    # the taxes come out of the taxable income first, then what flows on untaxed; what's left is take-home
    pool = {k: kept[k] for k in ("taxable", "deductions", "depreciation") if kept[k] > 0 and k not in ends}
    taxes = [("federal", "Federal income tax", fig["lines"].get("total_tax")), ("fica", "Social Security & Medicare",
             fig["fica"]), ("state", "State tax withheld" if fig["state_kind"] == "withheld" else "State income tax",
             fig["state"])]
    taxes = [(k, label, v) for k, label, v in taxes if v]
    if sum(v for *_, v in taxes) > sum(pool.values()):
        return {"missing": f"{fig['year']}'s taxes were more than the income left after its deductions, so the flow "
                           "can't be drawn"}
    for key, label, value in taxes:
        _add(nodes, key, label, 3, value, end=True, derived=fig["derived"].get("state", "") if key == "state" else "")
        for src in pool:
            take = min(value, pool[src])
            if take:
                links.append([src, key, take])
                pool[src] -= take
                value -= take
    home = sum(pool.values())
    _add(nodes, "takeHome", "Take-home", 3, home, end=True)
    links += [[src, "takeHome", v] for src, v in pool.items() if v > 0]
    notes = [m for m in fig["missing"] if m.startswith(("Social Security", "state", "the 401(k)"))]
    return {"nodes": nodes, "links": [{"source": s, "target": t, "value": v} for s, t, v in links],
            "total": p["gross"], "take_home": home, "taxes": sum(v for *_, v in taxes),
            "taxes_counted": [label for _, label, _ in taxes], "notes": notes}


def waterfall(fig: dict) -> dict:
    """Refund or owed: income down to taxable income, then the tax down to the refund (below the line) or what's
    owed; and the same year without its estimated payments, when it had some."""
    p, lines = pieces(fig), fig["lines"]
    if p is None or "total_tax" not in lines:
        return {"missing": f"{fig['year']} lacks line 11, 15 or 24"}
    k = p["kept"]
    income = [{"label": "Everything that came in", "value": p["gross"], "kind": "start"}]
    for key, label in (("pretax", "401(k) and HSA"), ("rentCash", "Rental bills"), ("depreciation", "Depreciation"),
                       ("adjustments", "Adjustments"), ("losses", "Losses and limits")):
        if k[key]:
            income.append({"label": label, "value": -k[key], "kind": "down"})
    income += [{"label": "Adjusted gross income", "value": lines["agi"], "kind": "total", "line": "11"},
               {"label": "Itemized deductions" if fig["itemized"] else "Deductions", "value": -k["deductions"],
                "kind": "down"},
               {"label": "Taxable income", "value": lines["taxable"], "kind": "total", "line": "15"}]
    total, start = lines["total_tax"], lines.get("tax", lines["total_tax"])
    tax = [{"label": "Tax on taxable income", "value": start, "kind": "start", "line": "16"}]
    credits, other = lines.get("credits", 0), lines.get("other_taxes", 0)
    if credits:
        tax.append({"label": "Credits", "value": -credits, "kind": "down"})
    if other:
        tax.append({"label": "Other taxes", "value": other, "kind": "up", "line": "23"})
    if rest := total - start + credits - other:  # lines 17 and 21, which aren't read on their own
        tax.append({"label": "The rest of lines 17 to 23", "value": rest, "kind": "up" if rest > 0 else "down"})
    tax.append({"label": "Federal tax for the year", "value": total, "kind": "total", "line": "24"})
    pays = [(key, label, lines.get(key, 0)) for key, label in (("withheld", "Withheld from pay"),
            ("estimated", "Estimated payments"), ("refundable", "Refundable credits"))]
    if "withheld" not in lines and "payments" in lines:
        pays = [("payments", "Paid in", lines["payments"])]

    def ending(steps: list[dict], skip: str = "") -> tuple[list[dict], int]:
        paid = [(key, label, v) for key, label, v in pays if v and key != skip]
        end = sum(v for *_, v in paid) - total
        return steps + [{"label": label, "value": -v, "kind": "pay", "key": key} for key, label, v in paid] + [
            {"label": "Refund" if end >= 0 else "Still to pay", "value": end, "kind": "refund" if end >= 0 else "owe"}
        ], end

    with_all, end = ending(tax)
    out = {"income": income, "tax": with_all, "end": end, "estimated": lines.get("estimated", 0)}
    if out["estimated"]:
        out["tax_without_estimates"], out["end_without_estimates"] = ending(tax, "estimated")
    return out


def staircase(fig: dict) -> dict:
    """How far the taxable income climbs the year's brackets, the room left at its top rate and its overall rate."""
    year, filing, taxable = fig["year"], fig["filing"], fig["lines"].get("taxable")
    if taxable is None:
        return {"missing": f"{year} has no taxable income (line 15) read or built"}
    if not filing:
        return {"missing": f"{year}'s filing status isn't known: confirm it with `taxtrace foreign --year {year} "
                           "--confirm filing=joint` (or single)"}
    bands = brackets.bands(taxable, year, filing)
    if bands is None:
        return {"missing": f"taxtrace has no {year} brackets for {brackets.NAMES.get(filing, filing)} returns yet"}
    top = [b for b in bands if b["filled"]][-1] if taxable > 0 else bands[0]
    after = bands[bands.index(top) + 1] if bands.index(top) + 1 < len(bands) else None
    on_steps = sum(b["tax"] for b in bands)
    actual = fig["lines"].get("tax")
    return {"year": year, "filing": filing, "filing_from": fig["filing_from"], "taxable": taxable, "bands": bands,
            "top_rate": top["rate"], "next_rate": after["rate"] if after else None,
            "room": (top["to"] - taxable) if top["to"] is not None else 0, "on_steps": on_steps,
            "tax": actual, "overall": (actual if actual is not None else on_steps) / taxable if taxable else 0,
            "preferred": actual is not None and on_steps - actual > ROUNDING * 20}


def _series(figs: list[dict], key: str, label: str, kind: str, value) -> dict:
    return {"key": key, "label": label, "kind": kind, "values": [value(f) for f in figs]}


def race(figs: list[dict]) -> dict:
    """What came in and what was kept from tax, year by year, for the years with a whole return. A year a figure
    isn't known for is None (its W-2s weren't read), never zero."""
    ever_rented = any(f["rental"] for f in figs)

    def rent(f: dict, key: str):
        if f["rental"]:
            return sum(f["rental"][k] for k in key.split("+"))
        return None if ever_rented and f["kind"] == "built" else 0

    standard = not any(f["itemized"] for f in figs)
    series = [
        _series(figs, "wages", "Wages", "income", lambda f: f["lines"].get("wages")),
        _series(figs, "rent", "Rent", "income", lambda f: rent(f, "rent")),
        _series(figs, "interest", "Interest & dividends", "income",
                lambda f: f["lines"].get("interest", 0) + f["lines"].get("dividends", 0)),
        _series(figs, "gains", "Stock gains", "income", lambda f: max(0, f["lines"].get("gains", 0))),
        _series(figs, "standard", "Standard deduction" if standard else "Deductions", "deduction",
                lambda f: f["lines"].get("deductions")),
        _series(figs, "k401", "401(k)", "deduction", lambda f: f["k401"]),
        _series(figs, "hsa", "HSA", "deduction", lambda f: f["hsa"]),
        _series(figs, "mortgage", "Rental mortgage interest", "deduction", lambda f: rent(f, "interest")),
        _series(figs, "depreciation", "Depreciation", "deduction", lambda f: rent(f, "depreciation")),
        _series(figs, "rentalOther", "Rental tax, insurance, repairs", "deduction",
                lambda f: rent(f, "taxes+insurance+repairs+other")),
    ]
    series = [s for s in series if any(v for v in s["values"])]
    years = [f["year"] for f in figs]
    notes = []
    for s in series:
        known = [y for y, v in zip(years, s["values"], strict=True) if v is not None]
        if len(known) < len(years):
            why = " (the years with W-2s read)" if s["key"] in ("k401", "hsa") else ""
            notes.append(f"{s['label']}: only {', '.join(map(str, known))}{why}")
    return {"years": years, "series": series, "notes": notes}


def rentals(all_figs: list[dict]) -> dict:
    """The rentals' scorecard: each year's rent against its costs, what was taxed, and the depreciation taken so far."""
    rows, notes, total = [], [], None
    for f in all_figs:
        r = f["rental"]
        if not r:
            continue
        costs = r["bills"] + r["depreciation"]
        accumulated = r.get("accumulated")
        derived = accumulated is None
        if derived and total is not None:
            accumulated = total + r["depreciation"]
        elif derived:
            accumulated = r["depreciation"]
            notes.append(f"Depreciation so far starts in {f['year']}: no depreciation schedule was read for it, so "
                         "earlier years' isn't counted")
        total = accumulated
        if r.get("open"):
            notes.append(f"{f['year']}'s Schedule E build still has {r['open']} question{'s' if r['open'] > 1 else ''} "
                         f"open, so some costs may be missing (`taxtrace rental --year {f['year']}`)")
        rows.append({"year": f["year"], "rent": r["rent"], "interest": r["interest"], "taxes": r["taxes"],
                     "insurance": r["insurance"], "repairs": r["repairs"], "other": r["other"],
                     "depreciation": r["depreciation"], "cash": r["bills"], "costs": costs, "taxed": r["net"],
                     "kept": r["rent"] - r["bills"], "accumulated": accumulated, "accumulated_derived": derived,
                     "projected": f["projected"], "properties": [p["address"] for p in r["properties"]]})
    if not rows:
        return {"missing": "No Schedule E in any filed return or build: a rental shows here once `taxtrace prior` "
                           "reads a return with one, or `taxtrace rental` builds the year"}
    return {"rows": rows, "notes": notes,
            "properties": sorted({a for row in rows for a in row["properties"] if a})}


def moves(saved: dict, today: date) -> dict:
    """The latest year's tax-saving moves, as `taxtrace moves` saved them, biggest saving first."""
    if not saved["moves"]:
        return {"missing": "No moves worked out yet: run `taxtrace moves --year <year>`"}
    year = max(saved["moves"])
    plan, rows = saved["moves"][year], []
    from .insights import dollars

    for m in plan.get("moves", []):
        amount, saving = dollars(m.get("amount")) or 0, dollars(m.get("saving")) or 0
        rows.append({"key": m.get("key", ""), "name": m.get("name", ""), "action": m.get("action", ""),
                     "by": m.get("by", ""), "amount": amount, "saving": saving, "done": bool(m.get("done")),
                     "rate": round(saving / amount, 4) if amount else 0})
    rows.sort(key=lambda m: -m["saving"])
    open_by = sorted(m["by"] for m in rows if not m["done"] and m["by"])
    days = (date.fromisoformat(open_by[0]) - today).days if open_by else None
    return {"year": year, "moves": rows, "days_left": days} if rows else \
        {"missing": f"{year}'s moves have nothing open to rank"}


def coverage(figures: dict[int, dict], today: date) -> list[dict]:
    """Each year from the first one with anything to this one: what it has, or why it's missing, in plain words."""
    if not figures:
        return []
    out = []
    for year in range(min(figures), max(max(figures), today.year) + 1):
        f = figures.get(year)
        if f is None:
            out.append({"year": year, "status": "none", "words": f"Nothing for {year}: no filed return read and no "
                        "build. Import its return to prior-returns, then run `taxtrace prior`."})
        elif not f["complete"]:
            out.append({"year": year, "status": "partial", "words": "; ".join(dict.fromkeys(
                m for m in f["missing"] if "line" in m)) or "not complete yet"})
        else:
            out.append({"year": year, "status": "projected" if f["projected"] else f["kind"],
                        "file": f["from"].get("return", "") if f["kind"] == "filed" else "",
                        "words": "The filed return, as `taxtrace prior` read it" if f["kind"] == "filed" else
                        "Built from the year's documents" + (", projected to Dec 31" if f["projected"] else "")})
    return out


def screen(figures: dict[int, dict], saved: dict, today: date) -> dict:
    """Everything the Insights screen draws."""
    whole = [figures[y] for y in sorted(figures) if figures[y]["complete"]]
    years = []
    for f in whole:
        s, fall = sankey(f), waterfall(f)
        tiles = {"gross": s.get("total"), "take_home": s.get("take_home"), "taxes": s.get("taxes"),
                 "taxes_counted": s.get("taxes_counted", []), "balance": fall.get("end"),
                 "kept": (s["total"] - f["lines"]["taxable"]) if "total" in s else None}
        years.append({"year": f["year"], "kind": f["kind"], "projected": f["projected"], "filing": f["filing"],
                      "lines": f["lines"], "derived": f["derived"], "from": f["from"], "missing": f["missing"],
                      "itemized": f["itemized"], "sankey": s, "waterfall": fall, "brackets": staircase(f),
                      "tiles": tiles})
    return {"years": years, "shown": years[-1]["year"] if years else None, "race": race(whole) if whole else
            {"missing": "No year has a whole return yet"}, "rental": rentals([figures[y] for y in sorted(figures)]),
            "moves": moves(saved, today), "coverage": coverage(figures, today), "today": today.isoformat()}

"""Build Set 19 World Model links and evaluate completed trials offline."""

import base64
import json
import re


def team(rows, enemy=False):
    units = []
    for line in rows:
        if not isinstance(line, str) or len(line.split()) < 3:
            raise ValueError("Expected: cell unit stars [items...]")
        cell, unit, star, *items = line.split()
        if (
            not re.fullmatch("[1-4][1-7]", cell)
            or star not in ("1", "2", "3", "4")
            or len(items) > 3
        ):
            raise ValueError(line)
        r, c = map(int, cell)
        pos = (4 - r) * 7 + (7 - c if enemy else c - 1)
        if any(u[1] == pos for u in units):
            raise ValueError(line)
        units.append([unit if "19" in unit else unit + "19", pos, int(star), *items])
    if not units:
        raise ValueError("Empty board")
    return units


def board(config, variant):
    """Apply simultaneous cell replacements, then additions, to a copy of the team."""
    if not config["mine"] or not config["enemy"]:
        raise ValueError("Both teams are required")
    if any(len(config.get(k, [])) > 3 for k in ("aug", "enemyAug")):
        raise ValueError("At most three augments per team")
    team(config["mine"])
    original = {line.split()[0]: line for line in config["mine"]}
    changes = variant.get("replace", {})
    if len(original) != len(config["mine"]) or not changes.keys() <= original.keys():
        raise ValueError("Invalid original position")
    original.update(changes)
    ours = team([line for line in original.values() if line] + variant.get("add", []))
    payload = [
        config["stage"],
        [
            [ours, config.get("aug", [])],
            [team(config["enemy"], True), config.get("enemyAug", [])],
        ],
    ]
    encoded = base64.urlsafe_b64encode(
        json.dumps(payload, separators=(",", ":")).encode()
    )
    return "https://predictft.com/world-model/#b=" + encoded.decode().rstrip("=")


def prepare(groups):
    """Flatten round groups into ordered board links, starting with each baseline."""
    if not isinstance(groups, list) or not groups:
        raise ValueError("Supply at least one round")
    plans = []
    for group in groups:
        stage = group["round"]
        if not re.fullmatch(r"[1-9]-[1-9]", stage) or int(stage[0]) != group["stage"]:
            raise ValueError("Round must match board stage")
        if group["actual"] not in ("L", "W", "?"):
            raise ValueError("Invalid actual result")
        if not group["variants"] or board(group, group["variants"][0]) != board(
            group, {}
        ):
            raise ValueError("First variant must be unmodified")
        if any(p["round"] == stage for p in plans):
            raise ValueError("Only one baseline per round")
        for i, v in enumerate(group["variants"]):
            plans.append(
                dict(
                    label=v["label"],
                    note=v["note"],
                    url=board(group, v),
                    round=stage,
                    actual=group["actual"],
                    baseline=i == 0,
                )
            )
    if len({p["url"] for p in plans}) != len(plans):
        raise ValueError("Repeated comparison")
    return plans


def combine(plans, results):
    if isinstance(results, str):
        raise ValueError("Expected one string per board")
    if len(plans) != len(results):
        raise ValueError("One result per board is required")
    trials = []
    for plan, result in zip(plans, results):
        if not isinstance(result, str) or not result.strip():
            raise ValueError("Use '-' for missing results")
        runs = []
        for token in [] if result == "-" else result.split():
            if not re.fullmatch("[WL][1-9][0-9]*", token):
                raise ValueError(token)
            runs.append(["win" if token[0] == "W" else "loss", int(token[1:])])
        if runs:
            wins = sum(r[0] == "win" for r in runs)
            trials.append(dict(plan, wins=wins, losses=len(runs) - wins, runs=runs))
    for trial in trials:
        if "round" not in trial:
            continue
        base = next(
            (t for t in trials if t["round"] == trial["round"] and t["baseline"]), None
        )
        if base is None or trial["actual"] == "?":
            trial["hold"] = "The baseline results or the recorded outcome are missing."
        else:
            wins, losses = base["wins"], base["losses"]
            actual = "win" if base["actual"] == "W" else "loss"
            if (wins if actual == "win" else losses) * 2 <= wins + losses:
                trial["hold"] = (
                    f"The recorded fight was a {actual}. The baseline ({wins}W {losses}L) reproduced that outcome in half or fewer of the trials."
                )
    return trials

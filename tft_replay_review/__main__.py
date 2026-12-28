"""Offline commands for reviewing recorded matches."""

import argparse
import json
import string
from pathlib import Path
from .core import combine, prepare


MARKDOWN_ENTITIES = str.maketrans({c: f"&#{ord(c)};" for c in string.punctuation})


def markdown_text(value):
    return " ".join(value.split()).translate(MARKDOWN_ENTITIES)


def report(plans, results):
    trials = combine(plans, results)
    sections = [
        "# TFT Fight Review",
        "",
        "These trials compare reconstructed boards. They cannot predict your live win rate or average placement.",
    ]
    for base in (p for p in plans if p["baseline"]):
        stage = base["round"]
        rows = [t for t in trials if t["round"] == stage]
        sections.extend(["", f"## {stage}"])
        if not rows:
            sections.append("No trials reached a final outcome.")
            continue
        if rows[0].get("hold"):
            sections.append("Inconclusive. " + rows[0]["hold"])
        control = next((t for t in rows if t["baseline"]), None)
        for p in (p for p in plans if p["round"] == stage):
            trial = next((t for t in rows if t["url"] == p["url"]), None)
            label = markdown_text(p["label"])
            sections.extend(
                ["", f"### [{label}]({p['url']})", markdown_text(p["note"])]
            )
            if not trial:
                sections.append("Untested")
                continue
            wins, losses = trial["wins"], trial["losses"]
            score = f"{wins}W {losses}L"
            if control and not trial["baseline"] and not trial.get("hold"):
                if len(control["runs"]) == len(trial["runs"]):
                    score += f" (win difference vs. baseline {wins - control['wins']:+d})"
                else:
                    score += " (trial counts differ, so the win totals cannot be compared directly)"
            sections.append(score)
        sections.extend(["", "Test other possible opponents separately."])
    return "\n\n".join(s for s in sections if s) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    frames = sub.add_parser(
        "frames", help="Extract local preview, HUD strips or timestamped frames"
    )
    frames.add_argument("video", type=Path)
    frames.add_argument("directory", type=Path)
    frames.add_argument("seconds", type=float, nargs="*")
    for name in ("plan", "compare"):
        cmd = sub.add_parser(name)
        cmd.add_argument("input", type=Path)
        cmd.add_argument("-o", "--output", type=Path)
        if name == "compare":
            cmd.add_argument(
                "results",
                nargs="+",
                help="One string such as 'W20 L18' or '-' per board",
            )
            cmd.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "frames":
            try:
                from .video import sample
            except ImportError:
                parser.error('Install the video extra with pip install ".[video]"')
            sample(args.video, args.directory, args.seconds)
            return
        plans = prepare(json.loads(args.input.read_text(encoding="utf-8-sig")))
        if args.command == "plan":
            result = plans
        elif args.json:
            result = combine(plans, args.results)
        else:
            result = report(plans, args.results)
        text = (
            result
            if isinstance(result, str)
            else json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        )
        if args.output:
            if args.output.resolve() == args.input.resolve():
                parser.error("Do not overwrite the input")
            args.output.write_text(text, encoding="utf-8")
        else:
            print(text, end="")
    except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

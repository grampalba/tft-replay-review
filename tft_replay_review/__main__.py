"""Offline commands for reviewing recorded matches."""

import argparse
import json
from pathlib import Path
from .core import combine, prepare


def report(plans, results):
    trials = combine(plans, results)
    sections = [
        "# TFT 戦闘レビュー",
        "",
        "各戦闘の近似盤面を比較。試行結果は実戦の勝率や平均順位を示しません。",
    ]
    for base in (p for p in plans if p["baseline"]):
        stage = base["round"]
        rows = [t for t in trials if t["round"] == stage]
        sections.extend(["", f"## {stage}"])
        if not rows:
            sections.append("未検証。決着した試行がありません。")
            continue
        if rows[0].get("hold"):
            sections.append("判断保留　" + rows[0]["hold"])
        control = next((t for t in rows if t["baseline"]), None)
        for p in (p for p in plans if p["round"] == stage):
            trial = next((t for t in rows if t["url"] == p["url"]), None)
            label = p["label"]
            sections.extend(["", f"### [{label}]({p['url']})", p["note"]])
            if not trial:
                sections.append("未検証")
                continue
            wins, losses = trial["wins"], trial["losses"]
            score = f"{wins}勝 {losses}敗"
            if control and not trial["baseline"] and not trial.get("hold"):
                if len(control["runs"]) == len(trial["runs"]):
                    score += f"（元配置との差 {wins - control['wins']:+d}勝）"
                else:
                    score += "（試行数が異なるため差の評価は保留）"
            sections.append(score)
        sections.extend(["", "他の対戦候補への効果は別途確認してください。"])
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

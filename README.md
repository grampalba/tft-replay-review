# TFT Replay Review

**English** · [日本語](README.ja.md)

Review a recorded Teamfight Tactics match and compare the plays you could have made at a specific moment. This repository includes an agent skill and a Python CLI for Set 19.

**Development project. Riot product registration is unverified.** Riot Games does not endorse this project. It does not represent the views of Riot Games or its affiliates. All names and assets belong to their respective owners.

## What you can do

- Extract a video overview, HUD samples showing stage, level, and gold, and frames at exact timestamps.
- Build PredicTFT World Model links from boards you enter manually or verify with the skill.
- Compare completed trials. The report flags inconclusive results when the original board fails to reproduce the recorded outcome in a majority of trials.

The CLI keeps recordings and results local. You identify units and run fights manually. Shared links contain board data, and frames may reveal player names. Save outputs in a private directory.

## Getting started

Run the commands from the repository root with Python 3.10 or later. Board comparisons use only the Python standard library. To use an AI agent, load [SKILL.md](SKILL.md).

### 1. Find the decision in your recording

```sh
python -m pip install ".[video]"
python -m tft_replay_review frames replay.mp4 output
python -m tft_replay_review frames replay.mp4 output 285 286.5
```

The first extraction produces `preview.jpg` and, for recordings at least 18 seconds long, `hud.jpg`. The HUD crop assumes a standard 16:9 layout. Read down each column, starting at 15 seconds and advancing in 25-second steps. Use a separate output directory for each recording.

### 2. Reconstruct the fight

Edit a copy of the [fictional example](examples/boards.json). Enter both teams from your perspective. Position `11` is the leftmost frontline hex and `47` is the rightmost backline hex. The CLI mirrors the enemy board for you.

Each unit string contains the hex, English unit ID, star level, and up to three item IDs, such as `41 Jinx 2 InfinityEdge`. Check IDs for special units against a link from the board editor.

- Set `stage` to an integer and `round` to the round label. Use `W`, `L`, or `?` for the recorded outcome in `actual`.
- Enter units in `mine` and `enemy`, and augment IDs in `aug` and `enemyAug`.
- Start `variants` with the original board. Key each `replace` entry by its original hex. Swaps apply simultaneously. Use an empty string to remove a unit and `add` to field a new one.

```sh
python -m tft_replay_review plan examples/boards.json -o plan.json
```

Open each URL in `plan.json` and verify the board in [World Model](https://predictft.com/world-model/). The unofficial link format may break if the site changes. See the [fight comparison guide](references/predictft.md) and [decision review guide](references/analysis.md).

### 3. Compare completed trials

Pass one quoted group per board in input order. Each result combines `W` or `L` with the elapsed seconds. Use `-` for an untested board. In JSON output, each entry in `runs` pairs `win` or `loss` with the elapsed seconds.

```sh
python -m tft_replay_review compare examples/boards.json "L18 L21 W20" "W19 L20 W23" "-" -o review.md
python -m tft_replay_review compare examples/boards.json "L18 L21 W20" "W19 L20 W23" "-" --json -o results.json
python -m unittest discover -s tests
```

In this fictional example, the baseline wins one of three trials and the backline swap wins two of three. The benched unit remains untested. These results cannot tell you how the swap would affect other matchups or your average placement.

## Optional MetaTFT builds

```sh
python -m pip install ".[metatft]"
python -m playwright install chromium
python -m tft_replay_review.metatft sync Jax Qiyana --patch 19.2b
python -m tft_replay_review.metatft show 19.2b Jax --kind artifact
python -m tft_replay_review.metatft show 19.2b Jax --kind radiant
```

The sync command reads the public [MetaTFT builds](https://www.metatft.com/units) for the requested champions in display order and saves them to `metatft.sqlite` in the working directory. Replace `19.2b` with the displayed patch. The `--patch` option checks that the page matches your request. You can look up older patches only if you saved them earlier. Syncing again replaces builds for the same champion, patch, and filters.

| Item kind | Builds returned by `show --kind` |
| --- | --- |
| `normal` | All three items are standard items |
| `artifact` | At least one Artifact |
| `radiant` | At least one Radiant item |

A build with both special item types counts toward both limits. The default is up to four builds per category. Adjust it with `sync --limit`. The `show` command works offline.

## Scope and distribution

- Use this project for post-game study only. Live coaching, real-time opponent tracking, and gameplay automation are outside its scope.
- Review Riot's [TFT policy](https://developer.riotgames.com/docs/tft) and [general policies](https://developer.riotgames.com/policies/general). Player-facing products require registration even without API use. Check registration, review, and attribution requirements before release.
- [TFT Academy](https://tftacademy.com/policies/terms-of-use) and [MetaTFT](https://www.metatft.com/tos) are optional references. This repository excludes third-party data, images, SQLite databases, and external skills.

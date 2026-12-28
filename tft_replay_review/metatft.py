"""Read the public MetaTFT Builds table for selected units. No private endpoints."""

import argparse
import json
import re
import sqlite3
import time
from contextlib import closing
from enum import Enum
from pathlib import Path
from urllib.parse import urlsplit

SITE = "https://www.metatft.com"


class ItemKind(str, Enum):
    NORMAL = "normal"
    ARTIFACT = "artifact"
    RADIANT = "radiant"


def classify(icon, frames):
    """Icon overlays are images too. They must never occupy an item slot."""
    key = Path(urlsplit(icon).path).stem.lower()
    marks = {Path(urlsplit(x).path).stem.lower() for x in frames}
    kinds = set()
    if "t_item_frame_artifact" in marks or "_artifact_" in key:
        kinds.add(ItemKind.ARTIFACT)
    if "t_item_frame_radiant" in marks or key.endswith("radiant"):
        kinds.add(ItemKind.RADIANT)
    if marks - {"t_item_frame_artifact", "t_item_frame_radiant"} or len(kinds) > 1:
        raise ValueError(f"Unrecognized item frame for {key}: {marks}")
    return key, next(iter(kinds), ItemKind.NORMAL)


def parse_row(row):
    if len(row["slots"]) != 3:
        raise ValueError("Expected three item slots")
    items = []
    for slot in row["slots"]:
        icons = [x for x in slot if x["alt"]]
        if len(icons) != 1:
            raise ValueError("Expected one named item icon per slot")
        icon = icons[0]
        key, kind = classify(icon["src"], [x["src"] for x in slot if not x["alt"]])
        if not key:
            raise ValueError("Missing item identifier")
        items.append((key, icon["alt"], kind.value))
    _, tier, avg, delta, win, freq = row["cells"]
    count, share = freq.split()
    if not win.endswith("%") or not share.endswith("%"):
        raise ValueError("Missing percentage")
    return dict(
        position=row["position"],
        items=items,
        tier=tier,
        avg=float(avg),
        delta=float(delta.replace("−", "-")),
        win=float(win[:-1]),
        games=int(count.replace(",", "")),
        share=float(share[:-1]),
    )


def select_rows(rows, limit):
    """Keep up to limit builds per category, preserving original order and mixed builds."""
    totals = {k.value: 0 for k in ItemKind}
    selected = []
    for row in rows:
        kinds = {item[2] for item in row["items"]} - {"normal"} or {"normal"}
        if all(totals[k] < limit for k in kinds):
            selected.append(row)
            for k in kinds:
                totals[k] += 1
        if min(totals.values()) >= limit:
            break
    return selected


def schema(db):
    db.execute("PRAGMA foreign_keys=ON")
    tables = {
        r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    if tables and tables != {"patches", "items", "builds"}:
        raise ValueError("Use a dedicated MetaTFT database")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS patches(patch TEXT PRIMARY KEY NOT NULL);
    CREATE TABLE IF NOT EXISTS items(
        patch TEXT NOT NULL REFERENCES patches, item TEXT NOT NULL, name TEXT NOT NULL,
        kind TEXT NOT NULL CHECK(kind IN ('normal', 'artifact', 'radiant')), PRIMARY KEY(patch,item));
    CREATE TABLE IF NOT EXISTS builds(
        patch TEXT NOT NULL REFERENCES patches, unit TEXT NOT NULL, champion TEXT NOT NULL,
        filters TEXT NOT NULL, position INTEGER NOT NULL CHECK(position>0),
        item1 TEXT NOT NULL, item2 TEXT NOT NULL, item3 TEXT NOT NULL,
        tier TEXT NOT NULL, avg_place REAL NOT NULL CHECK(avg_place BETWEEN 1 AND 8),
        place_change REAL NOT NULL, win_pct REAL NOT NULL CHECK(win_pct BETWEEN 0 AND 100),
        games INTEGER NOT NULL CHECK(games>0), play_pct REAL NOT NULL CHECK(play_pct BETWEEN 0 AND 100),
        PRIMARY KEY(patch,unit,filters,position),
        FOREIGN KEY(patch,item1) REFERENCES items,
        FOREIGN KEY(patch,item2) REFERENCES items,
        FOREIGN KEY(patch,item3) REFERENCES items);
    CREATE VIEW IF NOT EXISTS equipment AS
    SELECT b.patch,b.unit,b.champion,b.filters,b.position,
           x.name item1,x.kind kind1,y.name item2,y.kind kind2,z.name item3,z.kind kind3,
           b.tier,b.avg_place,b.place_change,b.win_pct,b.games,b.play_pct
    FROM builds b JOIN items x ON x.patch=b.patch AND x.item=b.item1
    JOIN items y ON y.patch=b.patch AND y.item=b.item2
    JOIN items z ON z.patch=b.patch AND z.item=b.item3;
    """)


def save(db, patch, unit, champion, filters, rows):
    if not rows:
        raise ValueError("Empty scrape; keeping previous rows")
    with db:
        db.execute("INSERT OR IGNORE INTO patches VALUES(?)", (patch,))
        db.execute(
            "DELETE FROM builds WHERE patch=? AND unit=? AND filters=?",
            (patch, unit, filters),
        )
        for r in rows:
            for key, name, kind in r["items"]:
                old = db.execute(
                    "SELECT kind FROM items WHERE patch=? AND item=?", (patch, key)
                ).fetchone()
                if old and old[0] != kind:
                    raise ValueError(f"Conflicting item kind for {key}")
                db.execute(
                    """INSERT INTO items VALUES (?,?,?,?)
                    ON CONFLICT(patch,item) DO UPDATE SET name=excluded.name""",
                    (patch, key, name, kind),
                )
            db.execute(
                "INSERT INTO builds VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    patch,
                    unit,
                    champion,
                    filters,
                    r["position"],
                    *(i[0] for i in r["items"]),
                    r["tier"],
                    r["avg"],
                    r["delta"],
                    r["win"],
                    r["games"],
                    r["share"],
                ),
            )


def lookup(db, patch, unit, kind=None):
    db.row_factory = sqlite3.Row
    sql = """SELECT * FROM equipment WHERE patch=? AND (unit=? COLLATE NOCASE OR champion=? COLLATE NOCASE)"""
    args = [patch, unit, unit]
    if kind == "normal":
        sql += " AND kind1='normal' AND kind2='normal' AND kind3='normal'"
    elif kind:
        sql += " AND ? IN (kind1,kind2,kind3)"
        args.append(ItemKind(kind).value)
    return [dict(r) for r in db.execute(sql + " ORDER BY unit,filters,position", args)]


def resolve(links, query):
    matches = {
        (path.split("/")[-1], name)
        for path, name in links
        if re.fullmatch(r"/units/[A-Za-z0-9_]+", path)
        and query.casefold() in (name.casefold(), path.split("/")[-1].casefold())
    }
    if len(matches) != 1:
        raise ValueError(
            f"{query}: expected a unique champion; matching IDs: {sorted(matches)}"
        )
    return matches.pop()


READ_ROWS = """rows => rows.map((r,i)=>({
  position:i+1, cells:Array.from(r.cells,c=>c.innerText.trim()),
  slots:Array.from(r.querySelectorAll('.BuildImg'),slot=>
    Array.from(slot.querySelectorAll('img'),im=>({alt:im.alt,src:im.src})))
})).filter(r=>r.slots.length)"""


def visit(page, path):
    response = page.goto(SITE + path, wait_until="domcontentloaded")
    if not response or not response.ok or page.url.split("?")[0] != SITE + path:
        raise ValueError(f"Page unavailable: {path}")


def scrape(page, unit, limit, expected=None):
    visit(page, "/units/" + unit)
    table = (
        page.locator("table").filter(has=page.get_by_text("Build", exact=True)).first
    )
    table.wait_for()
    header = [s.strip() for s in table.locator("thead th").all_inner_texts()]
    if header != [
        "Build",
        "Tier",
        "Avg Place",
        "Place Change",
        "Win Rate",
        "Frequency",
    ]:
        raise ValueError(f"Unexpected table: {header}")
    rows = table.locator("tbody tr")
    rows.first.locator(".BuildImg").first.wait_for(state="attached")
    patch_pattern = re.compile(r"^\d+\.\d+[a-z]?$")
    controls = page.locator(".FilterElement")
    controls.filter(has_text=patch_pattern).first.wait_for()
    filters = controls.all_inner_texts()
    patches = [s for s in filters if patch_pattern.fullmatch(s)]
    if len(patches) != 1 or (expected and patches[0] != expected):
        raise ValueError(f"Check patch: got {patches}, expected {expected}")
    selected = select_rows(read_builds(rows), limit)
    return patches[0], " / ".join(x for x in filters if x != patches[0]), selected


def read_builds(rows):
    seen = {}
    rank = 1
    for i in range(0, rows.count(), 8):
        target = rows.nth(i)
        target.evaluate("el=>el.scrollIntoView({block:'center'})")
        target.locator(".BuildImg").first.wait_for(state="attached")
        for entry in rows.evaluate_all(READ_ROWS):
            if entry["position"] >= rank:
                seen[entry["position"]] = entry
        while rank in seen:
            yield parse_row(seen.pop(rank))
            rank += 1
    if rank != rows.count() + 1:
        raise ValueError("Could not read consecutive table rows")


def sync(args):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw, closing(sqlite3.connect(args.db)) as db:
        schema(db)
        browser = pw.chromium.launch(chromium_sandbox=True)
        page = browser.new_page(locale="en-US", viewport={"width": 1500, "height": 960})
        page.set_default_timeout(20000)
        visit(page, "/units")
        anchors = page.locator('a[href^="/units/"]')
        anchors.first.wait_for(state="attached")
        links = anchors.evaluate_all("es=>es.map(e=>[e.pathname,e.innerText.trim()])")
        targets = list(dict.fromkeys(resolve(links, q) for q in args.units))
        expected = args.patch
        for unit, name in targets:
            time.sleep(2)
            patch, filters, rows = scrape(page, unit, args.limit, expected)
            expected = patch
            save(db, patch, unit, name, filters, rows)
            print(patch, unit, filters, len(rows), "builds", flush=True)
        browser.close()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--db", type=Path, default=Path("metatft.sqlite"))
    sub = cli.add_subparsers(dest="command", required=True)
    fetch = sub.add_parser("sync")
    fetch.add_argument("units", nargs="+")
    fetch.add_argument("--limit", type=int, choices=range(1, 21), default=4)
    fetch.add_argument("--patch")
    query = sub.add_parser("show")
    query.add_argument("patch")
    query.add_argument("unit")
    query.add_argument("--kind", choices=[k.value for k in ItemKind])
    args = cli.parse_args()
    if args.command == "sync":
        sync(args)
    else:
        with closing(
            sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)
        ) as db:
            print(
                json.dumps(
                    lookup(db, args.patch, args.unit, args.kind),
                    ensure_ascii=False,
                    indent=2,
                )
            )


if __name__ == "__main__":
    main()

"""Summarize voluntary feedback locally. Never print notes or participant IDs."""
import argparse
import csv
from collections import defaultdict
from pathlib import Path
from statistics import mean
import re

FIELDS = Path(__file__).with_name("template.csv").read_text().strip().split(",")
ISSUES = ("setup", "launch", "connection", "strategy", "trade", "adaptation", "interface", "other")
EXPERIENCE = ("0-5", "6-30", "31-100", "101+")
RATINGS = ("credibility", "negotiation", "adaptation")


def read_games(paths):
    seen = set()
    for index, path in enumerate(paths, 1):
        with open(path, encoding="utf-8-sig", newline="") as stream:
            rows = csv.DictReader(stream, strict=True)
            if rows.fieldnames not in (FIELDS, FIELDS[:-1]):
                raise ValueError(f"file {index}: expected template.csv header")
            for row in rows:
                def require(condition, field):
                    if not condition:
                        raise ValueError(f"file {index} line {rows.line_num}: check {field}")

                require(None not in row and None not in row.values(), "column count")
                row = {k: v.strip() for k, v in row.items()}
                row["assisted"] = row.get("assisted", "").lower() or "unknown"
                require(row["assisted"] in ("yes", "no", "unknown"), "assisted")
                for field in ("tester_id", "game_id"):
                    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,47}", row[field]), field)
                # Only controlled labels may reach printed reports.
                require(re.fullmatch(r"v_[1-9][0-9]{0,3}", row["version"]), "version")
                require(row["experience"] in ("", *EXPERIENCE), "experience")
                row["issue_type"] = row["issue_type"].lower()
                require(row["issue_type"] in ("", *ISSUES), "issue_type")
                key = row["tester_id"], row["game_id"]
                require(key not in seen, "duplicate tester/game")
                seen.add(key)
                for field in ("completed", "offline", "human_win"):
                    row[field] = row[field].lower()
                    missing = field == "human_win" and row["completed"] == "no"
                    allowed = ("yes", "no", "") if field == "human_win" else ("yes", "no")
                    require(row[field] in (("",) if missing else allowed), field)
                for field in RATINGS:
                    require(row[field] in ("", "1", "2", "3", "4", "5"), field)
                move = row["issue_move"]
                require(not move or re.fullmatch("[1-9][0-9]*", move), "issue_move")
                del row["notes"], row["game_id"]
                yield row


def summarize(games, first=False, include_partial=False):
    groups = defaultdict(list)
    included = set()
    for game in games:
        group = groups[game["version"]]
        key = game["version"], game["tester_id"]
        if first and key in included:
            continue
        included.add(key)
        group.append(game)
    if not groups:
        return "No attempts recorded."
    output = [
        ("First attempt per tester and version" if first else "All attempts")
        + (" | ratings include unfinished attempts" if include_partial else " | completed ratings only")
    ]
    for version, rows in sorted(groups.items()):
        completed = [r for r in rows if r["completed"] == "yes"]
        offline = [r for r in rows if r["offline"] == "yes"]
        output.append(f"{version} | {len(set(r['tester_id'] for r in rows))} testers | "
                      f"{len(completed)}/{len(rows)} attempts completed | "
                      f"{sum(r['completed']=='yes' for r in offline)}/{len(offline)} offline completed")
        for status, label in (("no", "Unassisted"), ("yes", "Assisted"), ("unknown", "Assistance unknown")):
            pool = [r for r in completed if r["assisted"] == status]
            wins = defaultdict(list)
            for row in pool:
                if row["human_win"]:
                    wins[row["tester_id"]].append(row["human_win"] == "yes")
            known = sum(map(len, wins.values()))
            score = f"{mean(map(mean, wins.values())):.1%}" if wins else "no data"
            output.append(f"  {label} | Red wins {sum(map(sum, wins.values()))} / {known} known outcomes"
                          f" | {score} ({len(wins)} testers, {len(pool) - known} missing)")
        for issue in ISSUES:
            affected = [r for r in rows if r["issue_type"] == issue]
            if affected:
                output.append(f"  {issue}  {len(affected)} attempts from "
                              f"{len(set(r['tester_id'] for r in affected))} testers")
        pool = rows if include_partial else completed
        for field in RATINGS:
            values = defaultdict(list)
            for row in pool:
                if row[field]:
                    values[row["tester_id"]].append(int(row[field]))
            score = f"{mean(map(mean, values.values())):.2f}/5" if values else "no data"
            missing = sum(not r[field] for r in pool)
            output.append(f"  {field}  {score} ({len(values)} testers, {missing} missing)")
            counts = [sum(r[field] == value for r in pool) for value in "12345"]
            output.append(f"    Responses from 1 to 5  {counts}")
    return "\n".join(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+")
    parser.add_argument("--first", action="store_true", help="First attempt per tester and version")
    parser.add_argument("--include-partial", action="store_true", help="Include unfinished ratings")
    args = parser.parse_args()
    try:
        print(summarize(read_games(args.files), args.first, args.include_partial))
    except OSError:
        parser.error("Cannot read an input file. Check the path and permissions.")
    except (UnicodeError, csv.Error):
        parser.error("Invalid CSV. Check UTF-8 encoding, quoting and field lengths.")
    except ValueError as error:
        parser.error(str(error))

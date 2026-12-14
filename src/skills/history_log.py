"""Read and write the history log of understanding checks.

Standard library only. Usage:

    python3 history_log.py history [--limit N] [--log PATH]
        Print the N most recent answered entries as a JSON list, oldest first.
        Each entry has only the fields the server needs.

    python3 history_log.py log [--log PATH]
        Read one entry as JSON from standard input, check it and add it to the log.
        The optional fields selected_by (single, random or lowest) and p_selected
        (0 to 1) are the values the server returned. They default to single and 1.0.

The log is a JSON Lines file with one entry per line. Its path is --log, or the
HISTORY_LOG environment variable, or ~/.tutor/log.jsonl.
"""

import argparse
import datetime
import json
import os
import pathlib
import sys

DEFAULT_LIMIT = 5  # keep equal to HISTORY_SIZE in src/config.py
LETTERS = ["a", "b", "c", "d"]
SELECTED_BY = ("single", "random", "lowest")
SERVER_FIELDS = (
    "concept",
    "question",
    "options",
    "key",
    "status",
    "answer",
    "confidence",
    "ts",
)


def log_path(argument):
    """The log file: the argument, else HISTORY_LOG, else ~/.tutor/log.jsonl."""
    chosen = argument or os.environ.get("HISTORY_LOG") or "~/.tutor/log.jsonl"
    return pathlib.Path(chosen).expanduser()


def read_entries(path):
    """All entries of the log. Blank lines are ignored and bad lines are skipped."""
    entries = []
    if not path.exists():
        return entries
    for number, line in enumerate(path.read_text().splitlines(), start=1):
        if not line.strip():
            continue
        try:
            entries.append(json.loads(line))
        except ValueError:
            print(f"skipping line {number}: not valid JSON", file=sys.stderr)
    return entries


def recent_answered(entries, limit):
    """The newest answered entries, oldest first, cut down to the fields the server uses."""
    answered = [e for e in entries if e.get("status") == "answered" and e.get("ts")]
    answered.sort(key=lambda e: e["ts"])  # ISO 8601 UTC times sort in time order
    newest = answered[-limit:] if limit > 0 else []
    return [{field: e.get(field) for field in SERVER_FIELDS} for e in newest]


def check_entry(entry):
    """Return what is wrong with an entry, or None when it is fine."""
    if not isinstance(entry, dict):
        return "the entry must be a JSON object"
    if entry.get("status") not in ("answered", "skipped"):
        return "status must be answered or skipped"
    for field in ("concept", "question", "options", "key"):
        if not entry.get(field):
            return "missing " + field
    options = entry["options"]
    if not isinstance(options, dict) or sorted(options) != LETTERS:
        return "options must have the keys a, b, c, d"
    if entry["key"] not in options:
        return "key must be a, b, c or d"
    if entry.get("kind") not in ("concept", "code"):
        return "kind must be concept or code"
    if entry["status"] == "answered":
        if entry.get("answer") not in options:
            return "answer must be a, b, c or d"
        if entry.get("confidence") not in (1, 2, 3, 4, 5):
            return "confidence must be 1 to 5"
    if entry.get("selected_by", "single") not in SELECTED_BY:
        return "selected_by must be single, random or lowest"
    chance = entry.get("p_selected", 1.0)
    if isinstance(chance, bool) or not isinstance(chance, (int, float)):
        return "p_selected must be a number from 0 to 1"
    if not 0 <= chance <= 1:
        return "p_selected must be a number from 0 to 1"
    return None


def add_entry(path, entry):
    """Check an entry and append it to the log. Returns the line that was written."""
    problem = check_entry(entry)
    if problem:
        raise ValueError(problem)
    path.parent.mkdir(parents=True, exist_ok=True)
    count = len(path.read_text().splitlines()) if path.exists() else 0
    answered = entry["status"] == "answered"
    now = datetime.datetime.now(datetime.UTC)
    record = {
        "id": f"c{count + 1}",
        "ts": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "concept": entry["concept"].strip().lower(),
        "question": entry["question"].strip(),
        "options": entry["options"],
        "key": entry["key"],
        "kind": entry["kind"],
        "status": entry["status"],
        "answer": entry["answer"] if answered else None,
        "confidence": entry["confidence"] if answered else None,
        "looked_up": bool(entry.get("looked_up", False)),
        "correct": entry["answer"] == entry["key"] if answered else None,
        "selected_by": entry.get("selected_by", "single"),
        "p_selected": entry.get("p_selected", 1.0),
    }
    with path.open("a") as log:
        log.write(json.dumps(record) + "\n")
    return record


def main(argv=None):
    """Run one command. Returns the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["history", "log"])
    parser.add_argument("--log", help="path of the log file")
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    args = parser.parse_args(argv)
    path = log_path(args.log)

    if args.command == "history":
        print(json.dumps(recent_answered(read_entries(path), args.limit), indent=1))
        return 0
    try:
        record = add_entry(path, json.load(sys.stdin))
    except ValueError as error:
        print(json.dumps({"error": str(error)}))
        return 1
    print(json.dumps({"id": record["id"], "correct": record["correct"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())

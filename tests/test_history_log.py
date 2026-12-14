import io
import json
import re
import runpy
import subprocess
import sys
from pathlib import Path

import pytest

from src.config import HISTORY_SIZE
from src.schemas import LogEntry
from src.skills import history_log

SCRIPT = Path("src/skills/history_log.py")
OPTIONS = {"a": "first", "b": "second", "c": "third", "d": "fourth"}


def new_entry(**changes):
    entry = {
        "status": "answered",
        "concept": "  Retry Backoff ",
        "kind": "concept",
        "question": " Why wait? ",
        "options": OPTIONS,
        "key": "b",
        "answer": "c",
        "confidence": 4,
    }
    return entry | changes


def logged(day, status="answered", **extra):
    return {
        "id": f"c{day}",
        "ts": f"2026-01-{day:02d}T12:00:00Z",
        "participant": "p1",
        "concept": "t",
        "question": f"q{day}",
        "options": OPTIONS,
        "key": "b",
        "status": status,
        "answer": "c" if status == "answered" else None,
        "confidence": 3 if status == "answered" else None,
    } | extra


def write_log(path, entries):
    path.write_text("".join(json.dumps(e) + "\n" for e in entries))


def test_default_limit_matches_the_servers_history_size():
    assert history_log.DEFAULT_LIMIT == HISTORY_SIZE


def test_recent_answered_keeps_the_newest_in_time_order():
    entries = [logged(d) for d in (6, 2, 9, 4, 1)] + [logged(10, status="skipped")]
    recent = history_log.recent_answered(entries, 3)
    assert [e["question"] for e in recent] == ["q4", "q6", "q9"]


def test_recent_answered_with_limit_zero_returns_nothing():
    assert history_log.recent_answered([logged(1)], 0) == []


def test_entries_without_a_time_are_left_out():
    undated = logged(1)
    del undated["ts"]
    assert history_log.recent_answered([undated, logged(2)], 5)[0]["question"] == "q2"


def test_history_prints_only_the_fields_the_server_uses(tmp_path, capsys):
    log = tmp_path / "log.jsonl"
    write_log(log, [logged(1), logged(2), logged(3, status="skipped")])

    assert history_log.main(["history", "--log", str(log)]) == 0

    printed = json.loads(capsys.readouterr().out)
    assert [e["question"] for e in printed] == ["q1", "q2"]
    assert set(printed[0]) == set(history_log.SERVER_FIELDS)


def test_history_of_a_missing_log_is_empty_and_creates_nothing(tmp_path, capsys):
    log = tmp_path / "none" / "log.jsonl"
    assert history_log.main(["history", "--log", str(log)]) == 0
    assert json.loads(capsys.readouterr().out) == []
    assert not log.parent.exists()


def test_bad_and_blank_lines_are_skipped(tmp_path, capsys):
    log = tmp_path / "log.jsonl"
    log.write_text(
        json.dumps(logged(1)) + "\n\nnot json\n" + json.dumps(logged(2)) + "\n"
    )

    history_log.main(["history", "--log", str(log)])

    captured = capsys.readouterr()
    assert len(json.loads(captured.out)) == 2
    assert "skipping line 3" in captured.err


def test_log_path_prefers_the_argument_then_the_environment_then_the_home_folder(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("HISTORY_LOG", raising=False)
    assert history_log.log_path(None) == tmp_path / ".tutor" / "log.jsonl"
    monkeypatch.setenv("HISTORY_LOG", str(tmp_path / "env.jsonl"))
    assert history_log.log_path(None) == tmp_path / "env.jsonl"
    assert history_log.log_path(str(tmp_path / "arg.jsonl")) == tmp_path / "arg.jsonl"


def test_add_entry_fills_in_the_fields_the_logger_owns(tmp_path):
    log = tmp_path / "new_folder" / "log.jsonl"  # the folder does not exist yet

    first = history_log.add_entry(log, new_entry())
    second = history_log.add_entry(
        log, new_entry(status="skipped", answer=None, confidence=None)
    )

    assert (first["id"], second["id"]) == ("c1", "c2")
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", first["ts"])
    assert first["concept"] == "retry backoff"  # trimmed and lower case
    assert first["question"] == "Why wait?"
    assert first["correct"] is False  # answered c, key is b
    assert first["looked_up"] is False
    assert (second["answer"], second["confidence"], second["correct"]) == (None,) * 3
    assert len(log.read_text().splitlines()) == 2


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"status": "maybe"}, "status must be"),
        ({"concept": ""}, "missing concept"),
        ({"options": {"a": "x", "b": "y"}}, "options must have"),
        ({"key": "e"}, "key must be"),
        ({"kind": "other"}, "kind must be"),
        ({"answer": "z"}, "answer must be"),
        ({"confidence": 9}, "confidence must be"),
        ({"selected_by": "best"}, "selected_by must be"),
        ({"p_selected": 1.5}, "p_selected must be"),
        ({"p_selected": -0.1}, "p_selected must be"),
        ({"p_selected": "0.5"}, "p_selected must be"),
        ({"p_selected": True}, "p_selected must be"),
        ({"p_selected": float("nan")}, "p_selected must be"),
    ],
)
def test_check_entry_names_the_problem(changes, message):
    assert message in history_log.check_entry(new_entry(**changes))


def test_the_values_the_server_returned_are_logged(tmp_path):
    log = tmp_path / "log.jsonl"

    record = history_log.add_entry(
        log, new_entry(selected_by="lowest", p_selected=0.37)
    )

    assert (record["selected_by"], record["p_selected"]) == ("lowest", 0.37)
    written = json.loads(log.read_text())
    assert (written["selected_by"], written["p_selected"]) == ("lowest", 0.37)


def test_entries_picked_without_the_server_log_single_and_one(tmp_path):
    record = history_log.add_entry(tmp_path / "log.jsonl", new_entry())
    assert (record["selected_by"], record["p_selected"]) == ("single", 1.0)


def test_check_entry_accepts_a_good_entry_and_rejects_a_non_object():
    assert history_log.check_entry(new_entry()) is None
    assert "JSON object" in history_log.check_entry(["not", "an", "object"])


def test_log_command_adds_the_entry_and_prints_its_id(tmp_path, monkeypatch, capsys):
    log = tmp_path / "log.jsonl"
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(new_entry(answer="b"))))

    assert history_log.main(["log", "--log", str(log)]) == 0

    assert json.loads(capsys.readouterr().out) == {"id": "c1", "correct": True}


@pytest.mark.parametrize(
    ("stdin", "message"),
    [("{broken", "Expecting"), (json.dumps(new_entry(key="e")), "key must be")],
)
def test_log_command_reports_a_bad_entry_and_writes_nothing(
    tmp_path, monkeypatch, capsys, stdin, message
):
    log = tmp_path / "log.jsonl"
    monkeypatch.setattr(sys, "stdin", io.StringIO(stdin))

    assert history_log.main(["log", "--log", str(log)]) == 1

    assert message in json.loads(capsys.readouterr().out)["error"]
    assert not log.exists()


def test_what_the_script_writes_and_prints_is_what_the_server_accepts(
    tmp_path, monkeypatch, capsys
):
    log = tmp_path / "log.jsonl"
    for answer in ("b", "c"):
        monkeypatch.setattr(
            sys, "stdin", io.StringIO(json.dumps(new_entry(answer=answer)))
        )
        history_log.main(["log", "--log", str(log)])
    capsys.readouterr()

    history_log.main(["history", "--log", str(log)])
    printed = json.loads(capsys.readouterr().out)

    records = [LogEntry.model_validate(e).to_record() for e in printed]
    assert [r.correct for r in records] == [True, False]
    for line in log.read_text().splitlines():  # the log lines are valid entries too
        LogEntry.model_validate_json(line)


def test_the_script_runs_on_its_own_with_plain_python(tmp_path):
    log = tmp_path / "log.jsonl"
    base = [sys.executable, str(SCRIPT)]

    added = subprocess.run(
        [*base, "log", "--log", str(log)],
        input=json.dumps(new_entry(answer="b")),
        capture_output=True,
        text=True,
        check=True,
    )
    shown = subprocess.run(
        [*base, "history", "--log", str(log)],
        capture_output=True,
        text=True,
        check=True,
    )

    assert json.loads(added.stdout) == {"id": "c1", "correct": True}
    assert [e["question"] for e in json.loads(shown.stdout)] == ["Why wait?"]


def test_running_the_file_as_a_script_exits_with_the_command_status(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(
        sys, "argv", ["history_log.py", "history", "--log", str(tmp_path / "x")]
    )
    with pytest.raises(SystemExit) as stopped:
        runpy.run_path(str(SCRIPT), run_name="__main__")
    assert stopped.value.code == 0

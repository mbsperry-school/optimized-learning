import pytest
from pydantic import ValidationError

from src.schemas import Candidate, LogEntry

OPTIONS = {"a": "first", "b": "second", "c": "third", "d": "fourth"}


def candidate_fields(**changes):
    return {
        "concept": "retry backoff",
        "question": "Why?",
        "options": OPTIONS,
        "key": "b",
    } | changes


def entry_fields(**changes):
    return (
        candidate_fields(
            status="answered", answer="c", confidence=4, ts="2026-01-31T12:00:00Z"
        )
        | changes
    )


def test_candidate_becomes_a_question_with_option_texts():
    question = Candidate(**candidate_fields()).to_question()
    assert question.topic == "retry backoff"
    assert question.question.stem == "Why?"
    assert question.question.key == "second"
    assert question.question.distractors == ["first", "third", "fourth"]


def test_candidate_needs_the_options_a_to_d():
    with pytest.raises(ValidationError, match="keys a, b, c and d"):
        Candidate(**candidate_fields(options={"a": "x", "b": "y", "c": "z"}))


def test_candidate_key_must_be_one_of_the_options():
    with pytest.raises(ValidationError, match="key must be one of"):
        Candidate(**candidate_fields(key="e"))


def test_wrong_answer_becomes_an_incorrect_record():
    record = LogEntry(**entry_fields(answer="c")).to_record()
    assert record.response == "third"  # the text of the chosen option
    assert record.correct is False
    assert record.confidence == 4
    assert record.skipped is False
    assert record.date.isoformat() == "2026-01-31T12:00:00+00:00"
    assert record.topic == "retry backoff"


def test_right_answer_becomes_a_correct_record():
    assert LogEntry(**entry_fields(answer="b")).to_record().correct is True


def test_fields_the_model_does_not_use_are_ignored():
    entry = LogEntry(**entry_fields(id="c7", participant="p1", looked_up=True))
    assert entry.status == "answered"


def test_an_answered_entry_needs_an_answer_and_a_confidence():
    with pytest.raises(ValidationError, match="needs the answer"):
        LogEntry(**entry_fields(answer=None))
    with pytest.raises(ValidationError, match="needs a confidence"):
        LogEntry(**entry_fields(confidence=None))


def test_a_skipped_entry_needs_no_answer_but_is_not_a_record():
    entry = LogEntry(**entry_fields(status="skipped", answer=None, confidence=None))
    with pytest.raises(ValueError, match="only an answered entry"):
        entry.to_record()

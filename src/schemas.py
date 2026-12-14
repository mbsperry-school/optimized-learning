"""Data models for questions, answer history and the tool input."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class MCQ(BaseModel):
    """A multiple-choice question: the stem, the correct key and the wrong options."""

    stem: str
    key: str
    distractors: list[str]


class Question(BaseModel):
    """A multiple-choice question with the topic it belongs to."""

    question: MCQ
    topic: str


class HistoryRecord(Question):
    """A question the user has seen, with their response, confidence (1 to 5),
    whether it was correct, whether it was skipped, and when."""

    response: str = None
    confidence: int | None = Field(None, ge=1, le=5)
    correct: bool = None
    skipped: bool
    date: datetime


class Inputs(BaseModel):
    """What the prompt builder takes: the questions to choose from and the history."""

    candidate_questions: list[Question]
    history: list[HistoryRecord]


class Candidate(BaseModel):
    """A question written like a history log entry, without the answer fields.

    ``options`` maps the letters a to d to the option text, and ``key`` is the
    letter of the correct option.
    """

    concept: str
    question: str
    options: dict[str, str]
    key: str

    @model_validator(mode="after")
    def check_options(self):
        """Require the letters a to d, and a key that is one of them."""
        if sorted(self.options) != ["a", "b", "c", "d"]:
            raise ValueError("options must have the keys a, b, c and d")
        if self.key not in self.options:
            raise ValueError("key must be one of a, b, c or d")
        return self

    def to_question(self) -> Question:
        """Turn the letters into the correct option's text and the wrong options' text."""
        return Question(
            question=MCQ(
                stem=self.question,
                key=self.options[self.key],
                distractors=[
                    t for letter, t in self.options.items() if letter != self.key
                ],
            ),
            topic=self.concept,
        )


class LogEntry(Candidate):
    """One entry of the history log, as the logging tool writes it.

    Other fields of the entry are ignored.
    """

    status: Literal["answered", "skipped"]
    answer: str | None = None
    confidence: int | None = Field(None, ge=1, le=5)
    ts: datetime

    @model_validator(mode="after")
    def check_answer(self):
        """Require an answer and a confidence on an answered entry."""
        if self.status == "answered":
            if self.answer not in self.options:
                raise ValueError("an answered entry needs the answer a, b, c or d")
            if self.confidence is None:
                raise ValueError("an answered entry needs a confidence from 1 to 5")
        return self

    def to_record(self) -> HistoryRecord:
        """Turn an answered entry into a history record."""
        if self.status != "answered":
            raise ValueError("only an answered entry becomes a history record")
        return HistoryRecord(
            question=self.to_question().question,
            topic=self.concept,
            response=self.options[self.answer],
            confidence=self.confidence,
            correct=self.answer == self.key,
            skipped=False,
            date=self.ts,
        )

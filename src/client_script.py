"""Client of the MCP server: build the tool input from a history file and call the tool."""

from dotenv import load_dotenv

load_dotenv()

import asyncio
import json
import os

from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport

from src.prompts import combine_options
from src.schemas import HistoryRecord, LogEntry, Question

MCP_URL = "https://madisonbsperry--optimized-learning-web.us-east.modal.run/mcp"
TOOL_NAME = "select_hardest_question"


def transform_for_api(history_path: str) -> list[HistoryRecord]:
    """Read a history file (one JSON object per line) into history records.

    Rows whose status is not ``"answered"`` are dropped. The options other
    than the key become the distractors.

    Args:
        history_path: Path of the JSONL history file.

    Returns:
        One ``HistoryRecord`` per answered row.
    """
    with open(history_path, "r") as h:
        entries = [LogEntry.model_validate_json(line) for line in h]
    return [entry.to_record() for entry in entries if entry.status == "answered"]


def to_candidate(question: Question) -> dict:
    """Write a question like a log entry, the way the tool takes candidates.

    The wrong options come first and the correct one last, as in the prompts.

    Raises:
        ValueError: The question does not have exactly 3 distractors.
    """
    texts = combine_options(question)
    if len(texts) != 4:
        raise ValueError("a question needs exactly 3 distractors")
    return {
        "concept": question.topic,
        "question": question.question.stem,
        "options": dict(zip("abcd", texts)),
        "key": "d",
    }


def call_api(questions: list[Question], history_path: str) -> int:
    """Ask the MCP server which candidate question to show next.

    The entries of the history file are sent as they are. The server keeps
    the most recent answered ones. The ``MODAL_ID`` and ``MODAL_SECRET``
    environment variables are sent as the proxy auth headers.

    Args:
        questions: The candidate questions.
        history_path: Path of the user's history file.

    Returns:
        The position of the chosen question in ``questions``.
    """

    with open(history_path, "r") as h:
        history = [json.loads(line) for line in h]
    arguments = {
        "candidates": [to_candidate(question) for question in questions],
        "history": history,
    }

    headers = {
        "Modal-Key": os.environ["MODAL_ID"],
        "Modal-Secret": os.environ["MODAL_SECRET"],
    }

    async def call_tool():
        transport = StreamableHttpTransport(url=MCP_URL, headers=headers)
        async with Client(transport, timeout=300) as client:
            return await client.call_tool(TOOL_NAME, arguments)

    result = asyncio.run(call_tool())
    return result.data["index"]

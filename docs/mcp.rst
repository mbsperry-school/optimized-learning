MCP server
==========

The Modal function ``web`` serves an MCP server over streamable HTTP at the
path ``/mcp`` of its URL. Modal proxy auth is on, so every request needs the
``Modal-Key`` and ``Modal-Secret`` headers. The server is stateless: each
request carries everything it needs, so Modal can send it to any container.

How a request flows
-------------------

::

    client
      -> Modal                      (checks the proxy auth headers)
      -> web app                    (speaks HTTP)
      -> MCP server                 (finds the tool by name)
      -> select_hardest_question    (builds prompts, asks the vLLM server)

The tool
--------

``select_hardest_question`` takes two arguments:

``candidates``
    The questions to choose from. Each one is written like a log entry
    without the answer fields (:class:`src.schemas.Candidate`): ``concept``,
    ``question``, ``options`` (the letters a to d) and ``key`` (the letter of
    the correct option).

``history``
    The entries of the user's history log, exactly as the logging tool wrote
    them (:class:`src.schemas.LogEntry`). The helper script prints the 5 most
    recent answered ones. The server also drops skipped entries and keeps the
    ``HISTORY_SIZE`` most recent answered ones, the same number the training
    prompts use, in case a client sends more.

It builds one prompt for each candidate, asks the vLLM server for the Yes and
No log probabilities, scores each candidate and picks the lowest. It returns a
dict:

``index``
    The position of the chosen question in ``candidates``.

``selected_by``
    Always ``"lowest"``.

``p_selected``
    The predicted chance that the learner answers the chosen question
    correctly.

Instructions and resources
--------------------------

The server sends instructions to every client when it connects. They are built
from two files in ``src/skills/``:

``question_writing.md``
    The skill for writing one multiple-choice check question.

``choose_and_log.md``
    Write three candidate questions, get the history, send both to
    ``select_hardest_question``, ask the chosen one, and log the check.

Some clients show only the first line of the instructions. That line is a
summary that points to the resource ``tutor://guide``, which holds the full
text.

The server runs on Modal, so it cannot read or write the user's history log.
A helper script does that on the user's machine. The server serves it as the
resource ``tutor://history_log.py``, and the guide tells the agent to save it
once as ``~/.tutor/history_log.py``. It needs only ``python3``:

``python3 history_log.py history``
    Prints the 5 most recent answered entries of the log as JSON, with only
    the fields the server needs. The agent passes them as ``history``, so it
    never copies the whole log into a call.

``python3 history_log.py log``
    Reads one entry as JSON on standard input, checks it, adds ``id``, ``ts``
    and ``correct``, and appends it to the log. It creates the log if it is
    missing. The agent adds the ``selected_by`` and ``p_selected`` values that
    the tool returned for the chosen question, so the log records how likely
    the model thought a correct answer was. Without them the script logs
    ``single`` and ``1.0``. The server ignores both fields when it reads the
    history.

The log path is ``--log``, or the ``HISTORY_LOG`` environment variable, or
``~/.tutor/log.jsonl``. The script's default limit must equal ``HISTORY_SIZE``
(a test checks it).

The agent runs a script that came from the server, so the guide tells it to
say what the script does before it saves it.

Calling it from Python
----------------------

:func:`src.client_script.call_api` does this with the ``fastmcp`` client::

    transport = StreamableHttpTransport(url=MCP_URL, headers=headers)
    async with Client(transport, timeout=300) as client:
        result = await client.call_tool(TOOL_NAME, arguments)
    index = result.data["index"]

The first call after a quiet period is slow, because the GPU server has to
start. See ``SCALEDOWN_WINDOW`` and ``STARTUP_TIMEOUT`` in
:mod:`src.config`.

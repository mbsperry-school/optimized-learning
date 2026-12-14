# Check what the user understood

When you finish a piece of work (not mid-task), check what the user understood. Skip the check if the user seems rushed or the work was trivial.

## Set up the helper (once)

This server has a helper script that reads and writes the history log, so you never copy the log by hand. Read the resource `tutor://history_log.py`. Tell the user you are saving it as `~/.tutor/history_log.py` and what it does, then save it there. It needs only `python3`.

If you cannot read resources or run commands, use the fallback in steps 2 and 3.

## 1. Write three candidates

Use the skill above to write three candidate questions. Each one tests a different idea behind the work, and each one follows every rule of the skill.

## 2. Let the server choose

Get the history by running:

```
python3 ~/.tutor/history_log.py history
```

It prints a JSON list with the 5 most recent answered entries. If there is no log yet, it prints `[]`.

Call the tool `select_hardest_question` with two arguments.

`candidates`: your three candidates, each written like a log entry (step 3) without the answer fields:

```json
{
  "concept": "the concept label",
  "question": "the question text",
  "options": {"a": "...", "b": "...", "c": "...", "d": "..."},
  "key": "b"
}
```

`history`: the list the command printed, unchanged.

The tool replies with `index`, the position of the chosen candidate. Ask that candidate. Do not ask or log the other two.

Fallback without the script: send the 5 most recent answered entries of your own history log as `history`, never the whole log.

## 3. Log the check

After the user answers or skips, pass one entry as JSON on standard input to:

```
python3 ~/.tutor/history_log.py log
```

It checks the entry, fills in `id`, `ts` and `correct`, and appends it to the log. It creates the log if it does not exist. It prints the new `id`, or an error that names the problem.

Fields of the entry:

- `status`: `"answered"` or `"skipped"`
- `concept`: the concept label
- `kind`: `"concept"` or `"code"`
- `question`: the question text
- `options`: `{"a": "...", "b": "...", "c": "...", "d": "..."}`
- `key`: the letter of the correct option
- `answer`: the letter the user chose (answered only)
- `confidence`: 1 to 5 (answered only)
- `looked_up`: `true` if the user looked it up (optional)
- `selected_by`: the `selected_by` value the tool returned for the chosen question (`"lowest"`)
- `p_selected`: the `p_selected` value the tool returned for the chosen question

If you did not use the tool, leave out `selected_by` and `p_selected`. The script then logs `"single"` and `1.0`.

Fallback without the script: use your own logging tool, or append the entry with these fields, plus `ts` as an ISO 8601 UTC time, as one JSON object on one line to your history log. Only the script is sure to keep `selected_by` and `p_selected`.

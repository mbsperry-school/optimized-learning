---
name: understanding-check-writer
description: How to write a standalone concept-level multiple-choice check question for the developer's understanding tracker. Read this before writing any [CHECK] question.
---

# Writing an understanding check

Write one multiple-choice question that tests a concept behind the work just done, not the code itself.

## Requirements
- Standalone: answerable by someone who has never seen this session's code. Do not mention the code, files, functions, variables, or "this project".
- Concept-level: test why or when something works, not syntax or API trivia.
- One defensible correct answer. Check that no distractor is also arguably right.
- Four options (a-d). Pick the letter of the correct answer from the clock: run `date +%S` once and use seconds mod 4 (0=a, 1=b, 2=c, 3=d).
- Distractors are realistic misconceptions a competent developer might hold, not obviously silly options.
- Similar length, tone, and specificity across options. The correct answer must not be longer or more hedged than the others.
- The stem must not contain hints that give away the answer.
- No frequency claims. Don't write "most likely," "most often," or "best" unless a tool or source confirms it.
- Test the concept behind the error. Ask about the idea and not about decoding the message.
- Concept label: 2-4 words, lowercase, specific (e.g. "retry backoff", not "networking").
- Distractors must each be true in some real situation. The stem must include the detail that rules each one out.

## Kind (required in the log)
Pass `kind` to `log_check` with every check. Use `concept` if anyone could answer it from public knowledge. Use `code` if answering needs a local or non-public function, class, branch or design that the person must see in the code. Code checks are excluded from spaced review.

## Keep it easy
- The developer has rejected checks as too complex. One idea, setup of at most 3 plain sentences, no numbers to compute, short options. Start at Remember or Understand level.

## Never ask about
- A decision, name, threshold, design choice or requirement the developer stated, chose or approved in this session. They already know it, and answering only proves they remember the conversation.
- A fact the developer typed or approved in a plan.
- A restatement of how the work was specified. Ask about a behavior they did not specify: a non-obvious consequence, an edge case, or a failure mode they could not state from memory of the session.
- If the only question available is one of the above, skip the check.

## Self-check before showing it
1. Could someone pick the right answer from wording alone? If yes, rewrite.
2. Does the stem reference this session's code? If yes, rewrite.
3. Could someone answer it by recalling the conversation, or because they specified it themselves, without reasoning? If yes, change the topic, or skip.
4. Is the key unambiguous? If not, fix the options.
5. Is the correct answer at the clock-chosen letter, after all rewrites? Check this last.

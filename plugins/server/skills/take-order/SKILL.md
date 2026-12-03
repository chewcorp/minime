---
name: take-order
description: Turn a raw ask into a five-line rail card. Read the repo first, ask only what it cannot answer, and quote the ask as the source of every requirement.
---

# take-order

Output the card as text. Do not file a Linear issue and do not move one to Ready.

## Read first

Read the repo the ask names, and every file or link the ask cites, before any question and before any draft. Note the paths that already answer part of the ask. Do not ask about those.

## Ask

Ask only what that reading cannot answer. One question in a turn. Put one recommended answer on the next line:

```
Question: ...
Recommend: ...
```

Do not draft in that turn. If the session continues with no answer, put the question on the card and use the recommendation as the assumed default.

## Card

Keep the whole card under 600 words. A requirement is a bullet whose double-quoted span is the asker's own words. The span has to sit inside a single line of the ask. If you cannot quote it, it is not a requirement. Words you wrote outside the quotes are not a source.

```
What: ...
Done-check: ...
Repo: owner/name
Door: green|amber|red
Size: S|M|L

RICE: reach=N impact=N confidence=N effort=N
Blast: who breaks if this is wrong

Requirements:
- "verbatim span from the ask" — what that span binds

Open questions:
- the unanswered question
  Assumed default: the recommendation
```

When every question was answered, write `Open questions: none` instead of a list.

```
Out of scope, with reasons:
- item — reason

Code paths:
- path — what that path already does
```

When the repo has no such path, the bullet is `none — why the search came up empty`.

Door is green when nothing in use depends on the change, amber when a revert is local but a run can spend quota or change a bundle someone reads, and red when a shared live contract breaks. Size S is 1 point, M is 2, L is 3. Reach, impact and confidence are integers from 1 to 5. Effort is the size in points.

## Stop

These evals are offline. Stop before a live model run whose spend would pass one dollar, and comment that it needs Russell's OK.

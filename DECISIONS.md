# DECISIONS

Important decisions, including where the agent was wrong and how it was noticed.
Entries marked ✍️ must be written by the group from your own experience.

## D1. Tool switch: from Copilot/OpenCode to Claude
✍️ The proposal named GitHub Copilot Free and OpenCode with free OpenRouter models.
Most of the code was then generated in one session with Claude (date: 9 Dec 2026, see agent-logs/).
Write here honestly why you switched (e.g. the deadline was missed, free limits) and whether it was paid or free.

## D2. Numbers come from Python tools, not from the model
The LLM never does arithmetic. `moneymind/tools.py` has pure functions; the agent (`agent.py`) gives the model
their JSON schemas and runs whatever it calls, up to 5 steps. Reason: LLMs make arithmetic mistakes on long tables;
this is also what the evaluation measures (agent with tools vs the same model without tools).

## D3. Streamlit for the interface
One Python file, charts and chat out of the box, runs locally. No separate frontend needed for the MVP.

## D4. Categorization in batches of 25 with cache and keyword fallback
The free OpenRouter tier allows 50 requests/day. One request per transaction would use the limit on one file.
Batches of 25 + a disk cache (`.cache/categories.json`) mean ~4 requests per 100 transactions.
If the model returns invalid JSON or an unknown category, keyword rules are used instead of crashing.

## D5. Fixed list of 9 categories
`entertainment` was added to the 8 categories in the first plan because cinema/games/concerts did not fit "other"
and are a typical student expense.

## D6. Evaluation answers computed independently
Expected answers for the 20 questions are computed in `eval/make_questions.py` with plain pandas, not with `tools.py`.
Otherwise a bug in a tool would make both the "expected" and the agent's answer wrong in the same way.

## Where the agent was wrong

### W1. Dates parsed day-first broke ISO dates
The first version of `loader.py` used `pd.to_datetime(..., dayfirst=True)` for all files.
It turned `2026-11-05` into 11 May and dropped dates like `2026-11-13` (no 13th month).
Noticed in the smoke test: the sample file showed 24 rows instead of 45 and a period of 335 days.
Fix: ISO dates are parsed as year-month-day, everything else day-first (`parse_dates`), plus a regression test
`test_iso_dates_are_not_read_day_first`.

### W2. Keyword rules matched inside other words
The first keyword list had `"spa"`, `"bus"`, `"book"`, `"olymp"`. These match inside other words
(`"bus"` in "business", `"book"` in "facebook"; `"olymp"` would also match a betting company).
Noticed when reviewing the list; removed or replaced with longer keywords.

### W3. ✍️ Your own cases
Add at least 1–2 cases from your own sessions: what the agent did wrong, how you noticed (test failed,
wrong number in the chat, error in the app), what you changed.

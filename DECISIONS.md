# DECISIONS

## D1. Tool switch: from Copilot/OpenCode to Claude
The proposal named GitHub Copilot Free (agent mode) and OpenCode with free OpenRouter models. We did not start the implementation in time: at the checkpoint (16 Nov) and at the code freeze (6 Dec) the repository still had only the initial commit, so we missed both deadlines. On 9 Dec 2026 we had to build the whole MVP in one day. With the free OpenRouter limit (50 requests/day) shared by three people this was not realistic, so we switched to Claude (claude.ai, paid Pro plan). In one session Claude wrote the plan, the code, the tests and the evaluation script; we uploaded the files to GitHub, each member her own part, and checked them (see agent-logs/). The OpenRouter models are still used inside the product (categorization and the chat agent).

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

### W3. A link copied with a colon created a wrong folder name
When the agent gave us the upload link for agent-logs, the link in its message was directly followed by a colon. When we copied it, the colon became part of the URL and GitHub showed the target folder as agent-logs:. We noticed it in the path at the top of the upload page before committing, cancelled, and opened the link again without the colon. After that the agent gave links in separate code blocks so they could be copied exactly.

### W4. Files were uploaded to the wrong folder
The six files of the moneymind package were first uploaded to the repository root instead of moneymind/, and .env.example lost its leading dot when it was downloaded. The app could not import moneymind. We noticed it when the repository was checked file by file, and moved the files by renaming them on GitHub (agent.py → moneymind/agent.py). This was our mistake in following the instructions, not the agent's.


### W5. The default free model stopped being free
The agent set `openai/gpt-oss-20b:free` as the default model without being able to check the list of free models.
When we ran the app on 11 Dec, OpenRouter answered "404 - This model is unavailable for free".
We noticed it in the chat on the first question and switched to `nvidia/nemotron-3.5-super-vl:free`
(a free model with tool support) via `MONEYMIND_MODEL` in `.env`.

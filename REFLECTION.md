# REFLECTION

Group 10: Rakhat Seideldaeva, Altynai Kurmankul, Aizere Orynbassarova.

## 1. What we delegated to the agent

Claude wrote all the code (`moneymind/` and `app.py`), 30 tests and the evaluation script,
generated the synthetic sample data and labelled the 100 evaluation transactions.

What we did ourselves:
- split the project into three parts and uploaded them to GitHub, each member from her own account;
- checked the target folder before every commit; this is how we caught the `agent-logs:` folder name
  and the package files that landed in the root instead of `moneymind/`;
- checked the 100 labels by hand and did not need to change any;
- wrote D1 and the W cases in DECISIONS.md and this reflection.

The split follows the proposal: Rakhat — the agent loop and calculation tools,
Altynai — the Streamlit interface and sample data, Aizere — tests and evaluation.

## 2. Where the agent failed

- **Dates.** The first loader read all dates day-first, so `2026-11-05` became 11 May and some rows disappeared.
  It was caught in a smoke test (24 rows instead of 45, a period of 335 days) and fixed with a regression test.
- **Keywords.** Short keywords like `bus` or `book` matched inside other words (`business`, `facebook`).
- **Links.** A link in the agent's message was followed by a colon; we copied it and GitHub showed the folder
  as `agent-logs:`. We noticed it in the path at the top of the upload page before committing.
- **Evaluation design.** The agent labelled the test set and wrote the keyword baseline in the same session,
  so the baseline score (87%) is too optimistic. In the proposal we had planned to label by hand.

We noticed problems by reading the path and file list before each commit, by the tests,
and by comparing the result with what we wrote in the proposal.

## 3. Our process and what went wrong

We missed both the checkpoint (16 Nov) and the code freeze (6 Dec): until 9 Dec the repository had only
the initial commit. The main reasons were that we had many other deadlines in November,
we did not split the work early enough, and we hit the free limits and stopped.

What we would do differently:
- write PLAN.md right after the proposal and commit at least every two or three days;
- have a small working version by the checkpoint, even if it is rough.

## 4. What we think of the tools

Claude explained each step, found some of its own bugs (dates, keywords) and wrote tests for them.
The downsides: it is paid (paid Pro plan); it still made small mistakes that broke things
(the colon after a link); and the code is large, so we needed time to read and understand our own parts.

What we would never trust the agent with without checking:
- numbers and calculations — that is why the expected answers in the evaluation are computed separately from the code;
- labelling its own test data — the score becomes too optimistic;
- paths, links and file names — one extra character breaks the upload;
- anything we will have to explain at the defense: "the agent wrote it" is not an answer.

## 5. Evaluation results and what they mean

We ran the evaluation on 11 December 2026 with `nvidia/nemotron-3.5-super-vl:free`
(full results in `eval/results/report.md`).

- **Categorization:** the LLM labelled 98 of 100 transactions correctly, the keyword rules 87.
  The keyword score is too optimistic (see section 2), so the real gap is probably larger.
  The two LLM errors are listed in `eval/results/categorization.json`.
- **Questions:** the agent with tools answered 20 of 20 correctly, the same model without tools 19 of 20.
  The only mistake was question 3 (cafe spending): without tools the model added the numbers itself
  and got 33,620 instead of 35,550. With tools the agent called `category_total` and got the exact answer.

What this means: the tools make the numbers exact, but on our small test month (about 50 transactions)
the model without tools is also usually right, so the difference is only one question.
A larger or messier dataset would show the difference better.
We also hit the free limit (50 requests per day) after 14 questions and finished the run with a second
member's key the same day.

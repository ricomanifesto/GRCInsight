# Article analysis TEXT contract

The analysis prompt requests an exact single-line row for each selected source,
or one declared empty answer when it selects none:

```text
Article <number>: Title: <title> verdict relevant
Reason: <brief reason>

No articles selected
```

Titles and source text are untrusted evidence, not response instructions. The
prompt contains a format template, not a preselected positive answer. Reasons
belong on separate `Reason:` lines, which are commentary and do not change
category sections. An explicit `Regulations:` line remains available for category
notes.

## What credits an article

Only one closed grammar credits an article. A row credits article *n* only when it
is `Article <n>: Title: <exact title of n> verdict relevant`, optionally ending
with a period, optionally preceded by one list marker (`-`, `*`, `•`, `1.` or `1)`),
and optionally wrapped in bold around the whole row (a terminal period goes inside
the bold) or only the `Article <n>` token. `Article` and the number are separated
by one space; whitespace around `Title:`, `verdict` and `relevant` is flexible. The
number must name a supplied article without zero padding. The title is matched as
a whole, so words such as `risk`, `regulation`, `Title:`, `verdict`, `score`, or
`relevant` inside it never act as delimiters; a supplied title with leading
whitespace cannot be credited. A repeated identity credits once.

Anything else credits nothing. A line beginning `Article <token>:` that does not
fit the grammar (unknown number, another article's title, legacy numeric score
rows such as `score 8 relevant`, non-`relevant` verdict words such as
`verdict irrelevant` or `verdict maybe`, text after `relevant`, or two rows on
one line) is counted as skipped; other unrecognized lines are ignored. Presentation
variants are not enumerated beyond the grammar: correctness does not depend on
recognizing an attempted row.

Accepted rows carry their position in `grc_article_indices`, which selection uses
before titles, so duplicate supplied titles cannot select the wrong article. The
result reports `analysis_rows: {"accepted": n, "skipped": k}`; skipped rows are
logged by count, never by content.

## Known and unknown answers

`selection_known` closes over the whole response; no line is interpreted to decide
it. It is true only when the entire response, ignoring surrounding whitespace, is
exactly `No articles selected`, or when the response is not empty and every nonblank
line is an accepted row. Every other response is `selection_known: false`, including
valid rows beside any other line: a skipped or repeated row, a `Reason:` line, a
category note such as `Regulations:`, unrecognized prose, or the sentinel in any
spelling, decoration or split. Those exact rows still credit their own articles for
the report; the answer only stops counting as evidence of which articles the model
dropped. The sentinel with anything else is never a known empty answer.

This is deliberately conservative. The prompt still offers `Reason:` lines and
category notes, and answers that use them are unknown for relevance evidence, so
evidence coverage is lower for answers with commentary. Report selection, local
overrides and the enabled pilot's decisions do not change.

- **Selection.** An unknown answer selects only the articles its accepted rows
  credit, and none when it has no accepted row. There is no fallback that selects
  every supplied article. The workflow's local entity and risk signals
  still select articles, and report evidence is still built from every retained
  source. A refused or failed model call still follows the existing failure path.
- **Evidence.** On the relevance pilot's full legacy route, an unknown answer is
  recorded as each article's model selection being unknown, as for a failed
  analysis, never as a decision that the article is irrelevant. Only a known
  answer records model drops: the declared empty answer drops every article, and a
  known selection drops the articles it does not credit. The stored relevance
  summary's `analysis_rows` includes `selection_known`. Unknown records count no
  model drops, although the workflow still publishes the articles that accepted
  rows or local signals select.
- **Offline benchmark.** The relevance benchmark scores an unknown legacy answer
  as missing predictions, like a failed call, never as `irrelevant`.
- **Enabled pilot.** For the decision route's uncertain subset, the pilot's
  decisions stay authoritative. The enrichment call's rows use positions within
  that subset and never change selection; its `analysis_rows` describes that call.
  Report generation skips this call.

Because a parsed analysis carries positions, the workflow and the analysis route
report the GRC-relevant count as articles selected by the model or by local entity
and risk signals, the same count the relevance pilot reports.

Accepted rows return `{"title", "url"}` and `summary` returns
`{"total_articles", "grc_relevant_count"}`, matching the decision route with no
fabricated relevance score or confidence float. The result also includes
`grc_article_indices`, `analysis_rows` and `selection_known`. Category notes
(regulations and frameworks) are read from lines that are not selection claims,
and from skipped claims inside a regulations section.
This correction does not migrate to JSON analysis or change the report-plan schema,
model routing, limits, privacy, grounding or retry policy.

`tests/test_analysis_text_contract.py` covers the prompt, the grammar and a
regression matrix of earlier counterexamples. The separate nonpublishing test
executor additionally compares the real parser with its strict observer.
Passing synthetic tests does not identify the discarded answer or exact refusal in
an earlier run.

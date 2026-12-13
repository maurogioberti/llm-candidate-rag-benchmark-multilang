# Reference series

Per-question data for two quality series over the same ten HR questions, both APIs and both vector stores. Both series use a 0–10 scale, but they measure different things and are not directly comparable.

| Series | Store | .NET wins | Python wins | Ties | .NET average | Python average |
|---|---|---|---|---|---|---|
| Historical evaluation v2 | `native` | 1 | 3 | 6 | 5.50 | 6.30 |
| Historical evaluation v2 | `qdrant` | 1 | 1 | 8 | 5.50 | 5.50 |
| December 14 pilot | `native` | 0 | 2 | 8 | 6.00 | 7.50 |
| December 14 pilot | `qdrant` | 0 | 0 | 10 | 7.50 | 7.50 |

Delta, Qdrant minus native: v2 .NET 0.00, Python -0.80; pilot .NET +1.50, Python 0.00. The delta is descriptive and does not isolate a causal effect of the vector store.

## Historical evaluation v2

- **Data:** [`historical-v2.csv`](historical-v2.csv), recomputed from the two archived `evaluation_results.json` files of the results-v2 package (Git blobs `2243a50` native, `dd53d2e` qdrant).
- **Scorer:** an LLM judge compared the prose of the two answers to each question and scored each one.
- **Provenance limits:** the archive date identifies the package, not the moment of execution. For `fintech-experience` an intermediate judge prompt shows an HTTP 500 for .NET, while the final JSON holds an abstention scored 5–5, so the file can be reproduced but not certified as untouched output of one run. The native Markdown summary of that package disagrees with its JSON, and the README of that version describes different judges for the two stores.

## December 14 pilot

- **Data:** [`december-14-pilot.csv`](december-14-pilot.csv), one row per request: 10 questions × 2 APIs × 2 call orders for `native`, `qdrant` and an `aligned` native control (10 ties, 7.50 / 7.50).
- **Scorer:** each served response is scored on its own against a reference fixed before the runs: 10 for an eligible candidate, 10 × F1 for lists, 10 for a correct abstention. The two orders are averaged per question before wins are counted.
- **Native gap:** on `english-fluency` native .NET returned HTTP 502 in both orders because both structured-answer attempts produced invalid JSON; its prompt was truncated by Ollama, a plausible but unproven cause. These responses score 0. On `remote-work` it selected an instruction document without a candidate ID. With the shared, frozen Qdrant index both APIs returned identical retrieved texts and answers.
- **Methodological limits:** the native block was closed under a rule frozen after the first 502 and before the remaining requests ran; counting only the 18 valid responses, native .NET averages 6.67. The native stacks differ in representation and chunking at the same time. Ten questions and one run per order are a small sample.

## Reproducibility

The charts are reproducible from this folder: `python benchmarks/reference/generate_charts.py [output_dir]`. The full experiment is not reproducible from this repository: the experimental API profiles it used are not published, and the answers, retrieval traces and Qdrant snapshot contain CV text.

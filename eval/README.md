# Real-model evaluation

`cases.jsonl` holds 200 synthetic messages: 134 from Romanian (Spanish, English, Catalan) and
66 into Romanian. `run_eval.py` runs them through the app's own pipeline (detect, `correct()`,
`compose()`) against a real Ollama server on `127.0.0.1:11434`.

```
python eval/run_eval.py                       # every installed model of the app
python eval/run_eval.py qwen3:4b --limit 10   # quick try
python eval/run_eval.py --category negation --category deadlines
python eval/run_eval.py --judge               # add meaning scores from a local judge model
python eval/run_eval.py --validate            # check the cases only, no Ollama
```

Use a Python that has the app's dependencies. On the Windows PC that is
`%LOCALAPPDATA%\LinguaLocal4\runtime50\Scripts\python.exe`. Close LinguaLocal first, so that
both do not switch models at the same time. A full run is hundreds of model calls and takes
hours on a CPU. Finished cases are saved after each one, so Ctrl+C keeps them.

## Rules the runner follows

- Only `127.0.0.1:11434` is contacted. Nothing is downloaded, and Ollama "cloud" models are refused.
- If a model of another program is loaded, the run stops. It is never unloaded.
- One model is loaded at a time, always with its registry `num_ctx` (4096). At the end, only the models the
  run loaded are unloaded.
- The correction step runs for Romanian sources. The app also corrects received messages;
  `--correct-all` does that too.
- `--judge` is **off by default**. It loads a separate local model (default: the largest
  installed Qwen3, choose another with `--judge-model`) after all translations, and scores
  meaning 0 (wrong), 1 (partial) or 2 (correct). Rejected cases have no output and are not scored.
  A small model judging itself is not reliable; the report says when the judge is the evaluated model.

Models outside the app's registry can be evaluated too. Another size or quantization of a
registry model uses the same switches (`/no_think` and `think=False` for Qwen3 only). For any other
model, only `think=False` is sent.

## Case format

One JSON object per line: `source`, `source_lang`, `target`, `tone`, `must_contain`,
`must_not_contain`, `reference`, `category`.

Every item of `must_contain` must appear, and no item of `must_not_contain` may. An item
matches whole words, ignoring case; `|` separates alternatives (`by Friday|before Friday`), and
a leading or trailing `*` accepts a longer word (`confirm*`). Anchors check a few facts, not the
whole meaning: a passing case can still be a poor translation, and a failing one can be a valid
wording that the anchors did not expect. Read the "Needs review" table.

`--validate` checks that each reference matches its anchors and passes the app's deterministic
checks. Some correct references do not pass: these are listed with the reason in `KNOWN_LIMITS`
in `run_eval.py`, and marked in the results.

## Results

`results/<date>-<model>.json` has one record per case: output, corrected source, `checks`
(`pass`, `verify`, `rejected`, `error`), anchor results, model calls, rejected candidates, seconds,
load/read/write time per step, and the largest model size reported by `/api/ps` (Ollama's
allocation, not the process memory). The `.md` file next to it has the summary table. Runs with
`--category` or `--limit` are named `-partial`.

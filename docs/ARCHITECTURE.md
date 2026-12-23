# Architecture

LinguaLocal is a small PySide6 (Qt) desktop app that talks to a local Ollama server over its
HTTP API. Three modules live in `src/`:

| Module | Responsibility |
|---|---|
| `llwindow.py` | The window, settings, saved texts (SQLite), background workers, preloading |
| `llengine.py` | Ollama connection, model switching, prompts, retries, validation, routing, benchmark |
| `llchecks.py` | Deterministic comparisons between the source and the output: numbers, currencies, links |

`launcher/` holds `LinguaLocal.exe`: a small Win32 program in C (with icon, version
information and an `asInvoker` manifest) that looks for `runtime50\Scripts\pythonw.exe` next to
itself, then in `%LOCALAPPDATA%\LinguaLocal4`, starts it with `-I -m llwindow` and exits. It is
cross-compiled with MinGW-w64 for the release ZIP.

The installer (`Install.cmd` → `install.py`) creates the runtime in
`%LOCALAPPDATA%\LinguaLocal4\runtime50` and runs `llengine.prepare()` to download and test the models.
Step 5 (`install_shortcuts.py`) copies LinguaLocal.exe as bytes (so the downloaded-file mark is not
carried over), creates the shortcuts with the app's AppUserModelID so a pinned button groups with
the running window, and opens the app through the Desktop shortcut. If the app does not start
within 30 seconds, the shortcuts are recreated to start `pythonw.exe -I -m llwindow` directly.
A source checkout without a built launcher gets pip's generated launcher instead.

## Request flow

```
UI thread                    worker thread                          Ollama (127.0.0.1:11434)
─────────                    ─────────────                          ────────────────────────
start(kind) ── job id ──▶   bind(cancel, progress)
                             connect()  (start "ollama serve" if needed)
                             choose(model, target) ── routing file
                             source_language()  step 1 (Lingua)
                             correct()  step 2 ── own LRU (100) ── check_correction()
                             cached(...) ── in-memory LRU (50)
                               compose()
                                 instructions()  fixed system prompt
                                 hints()         per-message notes
                                 api('chat') ──── exclusive() ─────▶ unload other app model, /api/ps, stream
                                 verify() ──── llchecks
                                 retry once with the error as a note
◀── Qt signal (job id) ───  emit result / warnings / progress
```

Every UI update carries the job id. Results from a stopped or replaced job are ignored.

## Model registry

`REGISTRY` in `llengine.py` lists the models the app may load. The first entry is the default
and the first item in the window's list. To add a model, add an entry.

| Field | Meaning |
|---|---|
| `name`, `tag` | Name shown in the window, and Ollama's tag |
| `num_ctx` | Context size for every load and request of this model (4096) |
| `think_mode` | Value of Ollama's `think` field. `None` = the field is not sent |
| `prompt_suffix` | Text added to every system prompt |
| `json_support` | Whether a JSON schema is sent in `format`. Without it, plain text is accepted |
| `disk_gib` | Free disk space required before setup downloads it |

| Model | `think_mode` | `prompt_suffix` |
|---|---|---|
| Qwen3 4B (default), Qwen3 8B, Qwen3 14B | `False` | `/no_think` |
| Gemma 4 12B | `False` | none |

`/no_think` is specific to Qwen3 and is never sent to Gemma. `chat_body()` is the
only place that applies these fields, so every request and the primed prompt agree.

`installed()` asks Ollama which models exist. `usable()` is the registry without the missing
ones: only those appear in the window, are routed to, and are tested. The list is refreshed at
start-up, before each request and in Diagnostics. `provision()` downloads
every missing registry model in order with `pull()`, which streams `/api/pull` and prints the progress. A failed download is a warning if any registry model is installed.

`delete()` removes a registry model with `DELETE /api/delete`, after unloading it. It refuses the last
one and anything outside the registry. Deleted tags are kept in `removed-models.json`, so setup does
not download them again, unless no model is left.

## Benchmark

`llbench.py` runs the 40 messages of `llcases.py` through `correct()` and `compose()` for each installed
model. The messages are a fixed subset of `eval/cases.jsonl`, and `eval/run_eval.py` uses the same anchor
matching. Each finished model is saved at once in `benchmark50.json`. A `ModelError` or a timeout is
recorded as "cannot run" and the next model is tested.

`raw()` raises `ModelError` when Ollama answers but cannot load or run a model. In the language
tests this, or a timeout, fails only that model. A foreign model, a lost connection or a cancel
stops the tests.

## Model handling

- **One model at a time.** `exclusive()` serializes generation inside the process (a lock) and
  across LinguaLocal processes (a byte-range lock on `model.lock` on Windows). Before a request,
  any other registry model is unloaded and `/api/ps` is checked. A model outside the registry
  belongs to another client: it stops the request instead of being unloaded.
- **Same context everywhere.** Loads, primes and requests of a model all use its registry `num_ctx` (4096). A different
  value would make Ollama reload the model. The longest allowed input (2,200 + 600 + 600
  characters) uses about 1,700 tokens, which leaves room for the 2,048-token output cap.
- **Keep-alive.** Normal requests keep the model loaded for 30 minutes. Tests and the benchmark unload it.
- **Exit.** `shutdown()` unloads the registry models and stops an Ollama server only if this
  session started it and no other model is loaded.
- **A model per step (off by default).** `model-routes50.json` accepts an optional, hand-written key
  `"steps": {"correction": "<tag>", "translation": "<tag>"}`. Both must be installed registry
  models. A translation model is used only for the languages it passed. The language test keeps the
  key. Because only one model is loaded at a time, two different models cause two reloads per
  message, which is slow on a CPU-only PC.

## Correction step

`correct(model, text, lang)` asks the model to proofread the original in its own language,
with a JSON schema `{"corrected": "..."}` and its own fixed system prompt per language.
`check_correction()` accepts the result only if:

- links, e-mail addresses, numbers and weekdays are unchanged;
- the core negators (*nu*, *no*, *not*) are unchanged and the text is still negative or still
  positive (negative concord such as *nu e nicio problemă* is allowed);
- the number of question marks is unchanged;
- the text is still in the same language;
- the normalized text is at least 60% similar to the original (`difflib`).

A rejected correction is retried once: the user message (not the fixed prompt) carries the
reason and the rejected proposal. If both are rejected, the original is used and the warning
includes the last proposal. For Romanian, the fixed prompt includes four examples of phone-typing
errors (glued and split words, swapped letters, missing diacritics, *nam* → *n-am*). Glued
negations (*nam*, *nau*, *nai*…) count as negations. Corrections are cached in memory by
(model, text, language). *Same language* targets skip the step, because the rewrite is already a correction.
The setup tests (`validate()`) call `compose()` directly, so they measure translation only.

Note on caching: with one server slot (`OLLAMA_NUM_PARALLEL=1`), the proofreading and
translation prompts replace each other in Ollama's prompt cache, so each step reads its
instructions again. The status bar timing shows this cost.

## Prompt design and caching

`instructions(target, tone, notes, kind)` builds the system prompt from the settings alone.
Everything that depends on the message (required weekdays, greeting hints, the error from a
failed attempt) goes into the user message through `hints()`. Two requests with the same
language and tone therefore share an identical prefix, which Ollama's runner keeps in its KV
cache. On CPU, where reading the prompt is a large part of the wait, this avoids processing
the instructions again.

Output is constrained with a JSON schema (`{"final_spanish": "..."}`), if the model
supports it. For Qwen3, `think=False` and `/no_think` stop it from emitting reasoning. Temperature is 0 with a fixed seed on the
first attempt and 0.25 on the retry.

## Preloading

`Window.enable_warmup()` is called only by the running app (never by setup or tests):

1. **Load**: `warm(model, swap)` loads the model needed for the current target language.
   At start-up and on focus, nothing is ever unloaded (`swap=False`). After the user changes
   model or language, another registry model may be replaced (`swap=True`). Another client's
   model is never touched.
2. **Prime**: `prime(model, target, tone, notes)` sends the fixed prompt with
   `num_predict=1`, so the prompt cache is ready before the first request.

Both steps have their own cancel event. A real request always aborts priming. It aborts a
load only if that load is for a different model. Closing the window aborts both.

## Cancellation

`bind(cancel, progress)` attaches a per-job `threading.Event` to the worker thread. Streaming
connections and model loads are registered with their socket. `abort(event)` shuts those
sockets down, which makes Ollama stop generating. Waiting for the generation lock polls the
event, so a queued job can also be stopped.

## Validation

`verify()` runs, in order:

1. Commentary and `<think>` detection.
2. `llchecks.check_links`: links and e-mail addresses must match exactly (hard error).
3. `llchecks.fact_warnings`: numbers and currencies, tolerant of locale formats (1.500,50 =
   1,500.50), 24 h/12 h times, numbers written as words (2 = *dos*) and numeric dates written
   with a month name. A mismatch is a warning: the request is retried and, if the warning
   remains, the result is shown with VERIFY.
4. *Same language*: the language must not change, and neither may the weekdays.
5. Meaning: a negative source must stay negative (lexicons per language), statement vs
   question (polite requests excepted), added emojis, output much longer than the source.
6. Weekdays (including recurring forms such as *vinerea* and *Fridays*), Catalan morning and
   negation, English "by" vs "on", Spanish "para el", and deadlines turned into "until".
7. Output language with the Lingua detector, restricted to Spanish, English, Catalan and
   Romanian. Texts of 3 words or fewer that remain ambiguous pass with a warning.
8. Spanish punctuation, greeting and register rules.

`compose()` keeps the best candidate across the two attempts: the one with the fewest warnings.

## Files in `%LOCALAPPDATA%\LinguaLocal4`

| File | Content |
|---|---|
| `settings.json` | Preferences (written atomically) |
| `library.sqlite` | Favorites and history |
| `model-routes50.json` | Models that passed, per target language, and the optional `steps` |
| `benchmark50.json` | The last full benchmark of each model |
| `removed-models.json` | Models deleted in the app |
| `translation-checks-5.0.txt` | The last test report |
| `LinguaLocal.exe`, `LinguaLocal.ico` | The launcher and its icon (the shortcuts point here) |
| `engine.txt` | Path to `ollama.exe` |
| `previous-model-limit.txt` | The `OLLAMA_MAX_LOADED_MODELS` value before the first setup |
| `desktop45.lock`, `model.lock` | Single-instance and generation locks (shared with 4.x, so versions do not run at the same time) |
| `complete50.txt`, `install-error50.txt`, `validation-error50.txt`, `started50.txt` | Setup status |

A damaged settings or routing file is treated as empty. A damaged database is renamed and recreated.

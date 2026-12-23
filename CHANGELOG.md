# Changelog

## 5.3.1 — 2026-12-23

- Setup shows the progress of each model download: percent, GB, speed and time left. Before, it
  printed "failed to get console mode for stderr" and looked stuck.
- The version and a link to the project on GitHub are next to the app name. The version is also in
  the window title, in *Diagnostics → Check installation* and at the start of setup.

## 5.3.0 — 2026-12-23

- Two larger models, for PCs with 24 GB of RAM: **Qwen3 14B** and **Gemma 4 12B**. Ollama uses
  a supported GPU automatically.
- Setup downloads all four models (about 25 GB). Qwen3 4B is still the default.
- **Full benchmark** in Diagnostics: 40 fixed messages per model, with a correctness score per
  language and the response time in seconds, side by side in a table.
- **Delete selected model** in Diagnostics removes a model from the disk after confirmation. Setup
  does not download it again.
- New checks for reversed meaning: a negation added to an affirmative message ("Ne vedem vineri" →
  "No veurem…") and "reach Friday". Both were accepted from Qwen3 4B on a real PC.
- EuroLLM 9B, the default in an early 5.3.0 build, was removed: it failed the Spanish tests.
- The model list shows only installed models. A missing model no longer blocks setup, the
  language tests or the performance test.
- Setup and *Test languages* continue when one model cannot be downloaded or does not fit in
  memory, if another model is installed. The message for a blocked language names models to install.
- The selected model is remembered between launches.
- Models are described in one registry (`REGISTRY` in `llengine.py`): context size, thinking
  mode, prompt suffix and JSON support. `/no_think` is sent only to Qwen3.
- Optional, off by default: a different model for correcting and for translating, through
  `steps` in `model-routes50.json`. It reloads models for every message, which is slow on a CPU.
- New `eval/`: 200 test messages and a runner for real models. New `docs/MODEL_RESEARCH.md`.
- The release ZIP includes `eval/`, without results.

To update, run `Install.cmd` again. If you installed the early build, free 6.5 GB with
`ollama rm hf.co/mradermacher/EuroLLM-9B-Instruct-2512-GGUF:Q5_K_M`.

## 5.2.1 — 2026-12-23

Reported on a new PC: setup stopped at the translation tests with "Another Ollama model is
loaded", without saying which model.

- Setup names the other model and asks whether to unload it (default: no). Only that model is
  unloaded, and only with your consent. Programs that use it load it again when needed.
- The app's error message names the model and shows the `ollama stop` command.

## 5.2.0 — 2026-12-23

- New **LinguaLocal.exe** launcher in `%LOCALAPPDATA%\LinguaLocal4`, with the app icon and
  version information. The Desktop and Start menu shortcuts point to it, and it can be pinned.
  It starts the private runtime in isolated mode and exits. A copy placed elsewhere still finds the installation.
- Setup tests the launcher by opening the app through it. If it does not open (for example
  because security software blocks the unsigned program), the shortcuts fall back to starting Python directly.
- Shortcuts carry the app's AppUserModelID, so a pinned button and the running window share one taskbar entry.

## 5.1.1 — 2026-12-23

Reported: *Buna david azi dimineata nu am putut iesi din garaj asa c ao sa merg pamien pala la
brutarie ca sa iau paine* was not corrected. Qwen3 4B changed the negation while correcting, the
guard rightly rejected that, and the uncorrected text was translated.

- A rejected correction is retried once, with the reason and the rejected proposal.
- If it is still rejected, the warning shows what the model proposed (hover over the status bar).
- The Romanian proofreading prompt explains phone-typing errors and includes four examples.
- *nam*, *nau*, *nai*… typed without a hyphen count as negations, so *nam* → *n-am* is accepted.
- More precise rejection reasons (e.g. "the message has 1 negation, the correction has 0").

## 5.1.0 — 2026-12-23

Reported case: *buna dimineataa, azi nu venim la cafea ca e prea frig afara si inauntru e prea
cald.* was translated as *Hola, dimineta, ¿vienes a la cafetería…? … 😊*. The negation was lost,
questions and an emoji were invented, and the checks accepted it.

### Accuracy
- New three-step pipeline: detect the language, correct the original in that language, then
  translate. The corrected text is shown. A correction that changes negation, question form,
  numbers, weekdays, links or language, or that rewrites too much, is discarded. Applies to the
  Translate tab, received messages and Romanian reply drafts. Can be turned off in Preferences.
- A negative statement that becomes positive is rejected and retried.
- Warnings for a statement turned into a question (polite requests excepted), added emojis and
  output much longer than the original.
- Fixed a hint inherited from 4.5: every text starting with *Bună* asked for *Hola*, so
  *Bună dimineața* became *Hola, dimineta*. Greetings now map to *Buenos días*, *Good morning*,
  *Bon dia*, etc. The Catalan "al matí" rule no longer applies to the greeting.
- The instructions forbid adding greetings, questions, emojis or sentences.

### Diagnostics
- The status bar shows the number of model calls and the time spent loading, reading and writing.


## 5.0.0 — 2026-12-23

First production release. Based on test results from a Windows 11 PC running on the CPU only.

### Accuracy
- A deadline translated as "until" is rejected and retried: *Trimite-mi documentele până vineri*
  must not become *hasta el viernes* / *until Friday* / *fins divendres*. "Until" is still
  accepted when nothing has to be delivered (*Stau la Madrid până vineri*).
- The instructions ask the model to keep objects explicit (*los documentos*, not *-lo*).
- The setup test for informal Spanish now also requires the documents to be mentioned.

### Performance
- The system prompt no longer depends on the message, so Ollama reuses its processed form
  between requests with the same language and tone. Message-specific hints moved to the user message.
- After preloading, the fixed prompt is also pre-processed (one token, discarded). Changing
  the tone prepares the new prompt. A real request always takes priority.
- The performance test reports the load time separately, with reading and writing speeds,
  and says "CPU only" when no GPU is used.

### Fixes
- Progress ("N characters received") was never shown in 4.7 because a local variable hid
  the progress callback.
- The "Incoming & reply" tab showed as "Incoming  reply" (Qt treated & as a mnemonic).
- Setup no longer prints pip upgrade notices.

### Packaging
- Version 5.0.0, runtime folder `runtime50`, shortcut named **LinguaLocal**.
- The installer builds from `src/` when no wheel is present, so a plain checkout can be installed.
- English documentation: README, user guide, architecture, development.
- Checks reorganized into `tests/` with a single runner.

## 4.7 RC
- Background preloading of the model for the selected language. In-memory reuse of identical
  requests. One model per incoming/reply conversation. Context reduced from 6,144 to 4,096 tokens.
  Elapsed time in the status bar.

## 4.6 RC
- Checks for links, e-mail addresses, numbers and currencies, with the VERIFY warning.
- Fewer false rejections (*vinerea*, *ultimele luni*, *cel târziu vineri*, short replies).
- Unsure auto-detection asks for the language. Stop really cancels generation.
- Damaged settings, routing or database files no longer block start-up.

## 4.5 RC
- Initial version provided for review.

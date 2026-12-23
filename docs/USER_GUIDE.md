# User guide

## Starting the app

Setup installs `LinguaLocal.exe` in `%LOCALAPPDATA%\LinguaLocal4` and creates **LinguaLocal**
shortcuts on the Desktop and in the Start menu that point to it. To pin it, right-click the
running app on the taskbar and choose *Pin to taskbar*, or right-click the Start menu entry.

LinguaLocal.exe only starts the app with its private Python runtime and then exits. A copy
placed elsewhere (for example on another drive) still finds the installation. It is not
digitally signed, so some security software may ask about it the first time.

## Translate

1. Choose **Translate to** and a **Tone** (top right).
2. Paste or type the text in *Original text* (up to 2,200 characters).
3. Click **Translate**, or press Ctrl+Enter. Choose **Same language** to correct and rewrite
   text without translating it. The button then reads **Rewrite**.

### How a translation is made

With **Correct spelling and grammar of the original** enabled (the default):

1. **Detect** the language of the original.
2. **Correct** the original in that language: spelling, missing diacritics, punctuation and
   grammar. The correction must keep the meaning. Negations, questions, numbers, weekdays and
   links are compared with the original. A correction that changes any of them, or rewrites
   the text too much, is rejected and the model tries once more, told what it changed. If the
   second correction is also rejected, the original is translated as it is and the result is
   marked VERIFY. Hover over the status bar to see what the model proposed.
3. **Translate** the corrected text.

The corrected text appears under the original, in *Corrected original • what was translated*.
If it is not what you meant, edit your original and translate again. The correction is
remembered, so translating the same text into another language or tone skips step 2.

The extra step makes a translation slower, roughly by the time of one short model call.
On a CPU-only PC you can turn it off in Preferences for text you have typed carefully.

The result is editable. **Copy result** copies it and **Save favorite** stores it.
The label next to the language shows which model will be used (see [Model routing](#model-routing)).

### Tones

| Tone | Use it for |
|---|---|
| Natural | Casual, idiomatic wording between friends |
| Polite | Courteous wording that softens requests |
| Formal | Formal address (*usted* in Spanish, *vostè* in Catalan), no slang |
| Professional | Concise work correspondence |
| Friendly / WhatsApp | A short, warm message to a friend |
| Rephrase | Reworded text that keeps every fact |
| Direct | Brief wording without filler |
| Firm but polite | Clearly stating a boundary |
| Diplomatic | Tactful, non-confrontational wording |
| Empathetic | A warm tone that invents no circumstances |
| Preserve original | Matching the original register closely |

## Incoming & reply

1. Paste the message you received (Spanish, English or Catalan, up to 2,200 characters).
   Leave **Original language** on *Auto-detect* or choose it yourself.
2. Click **Translate to Romanian** to read it.
3. In *Your reply in Romanian*, write what you want to say (up to 600 characters). Leave it
   empty to get a short neutral suggestion.
4. Click **Draft reply**. The reply is written in the sender's language and tone, and the
   original message is used as context.
5. Optional: click **Check in Romanian** to translate your reply back and confirm it says
   what you meant.

With correction enabled, the received message is corrected in its own language before it is
translated, and your Romanian draft is corrected before the reply is written.

You can click **Draft reply** directly: the message is translated first. If auto-detection is
unsure (for example with very short text, or a message in French or German), you are
asked to choose the language yourself.

No message is ever sent automatically.

## Checks and warnings

Before a result is shown, the app checks it locally:

| Check | When it fails |
|---|---|
| Output language | The result is rejected and retried |
| A negative statement became positive (*nu venim* → *¿vienes?*) | The result is rejected and retried |
| A statement became a question, or the reverse (polite requests may become questions) | Warning |
| An emoji or much more text than the original was added | Warning |
| Weekdays, "morning" in Catalan, negation | The result is rejected and retried |
| Deadline turned into "until" (*hasta el viernes* for *până vineri* with a send/deliver verb) | The result is rejected and retried |
| Links and e-mail addresses changed, lost or invented | The result is rejected and retried |
| Spanish formal address, paired ¿ ¡ punctuation | The result is rejected and retried |
| Numbers, amounts, times or currencies differ | The result is retried once, then shown with a **VERIFY** warning |
| Model commentary or reasoning in the output | The result is rejected and retried |

If two attempts fail, you get an error instead of a wrong result. A result with a **VERIFY**
warning is never copied automatically and never added to the history. The checks are
heuristic: they do not prove that a translation is right.

## Models

| Model | Installed by setup | Notes |
|---|---|---|
| Qwen3 4B | Yes | The default. The smallest and fastest. Works on PCs with 8 GB of RAM |
| Qwen3 8B | Yes | A second opinion. For 16 GB of RAM |
| Qwen3 14B | Yes | Larger, about 9.3 GB download. For 24 GB of RAM |
| Gemma 4 12B | Yes | Larger, about 8 GB download. For 24 GB of RAM |

Setup downloads all four, about 25 GB. A model that cannot be downloaded, or for which there is
not enough disk space, is skipped with a warning; run `Install.cmd` again to retry. Setup shows the progress, and an
interrupted download continues where it stopped.

**Deleting a model:** in **Diagnostics**, select it in the table and click **Delete selected
model**. Run the [full benchmark](#full-benchmark) first to see which ones are worth keeping. The
last model cannot be deleted. Setup does not download a deleted model again. To get it back, run
`ollama pull <tag>` in a terminal (`qwen3:4b`, `qwen3:8b`, `qwen3:14b` or `gemma4:12b`), then
**Diagnostics → Test languages**.

The **Model** list shows only installed models.

The first launch selects Qwen3 4B. After that, the model you choose is remembered. If it is
missing, the first installed model is used until it is back.

**Graphics card:** Ollama detects a supported GPU, dedicated or integrated, and uses it
automatically. A model that does not fit in video memory is split between the GPU and the CPU.
Without a supported GPU the model runs on the CPU, where the two larger models are slow.
*Diagnostics* shows how much of the loaded model is on the GPU.

A model that cannot run on your PC fails its tests, and the others are still tested and used.

## Model routing

During setup and in **Diagnostics → Test languages**, each installed model translates six fixed
messages. The results are recorded per model and target language in
`%LOCALAPPDATA%\LinguaLocal4\model-routes50.json`.

- If the model you selected passed for a language, it is used.
- If it failed and another model passed, that model is used for the language.
- If all failed, that target language is blocked. The others remain available.

Romanian and *Same language* are not part of the test matrix. On the Translate tab they use
the selected model. On the Incoming & reply tab, the Romanian translation and check use the
model enabled for the sender's language, so a conversation never switches model.
With Qwen3 4B selected, Catalan may use another model, because 4B fails the Catalan test on some PCs. This is expected.

Advanced: the same file accepts a different model for correcting and for translating, for example
`"steps": {"correction": "qwen3:4b"}` next to the languages. This is off by default. Only one
model is loaded at a time, so each message then waits for two model loads, which is slow without a GPU.

## Saved texts

**Favorites** shows everything you saved with *Save favorite*. **History** shows the last 20
results, if *Keep the last 20 results* is enabled in Preferences. Turning history off
deletes it. Select an item to preview it, then **Copy** it or **Open in editor** to reuse it.

## Preferences

Click **Apply preferences** to save.

| Setting | Default | Effect |
|---|---|---|
| Dark theme | Off | Dark colors |
| Copy completed translations and replies automatically | Off | Copies verified results (never those marked VERIFY) |
| Keep the last 20 results on this PC | Off | Stores history unencrypted |
| Minimize to the system tray | Off | Hides the window in the tray when minimized |
| Global Ctrl+Alt+Space | Off | Opens the window from any application |
| Load the model in advance | On | See [Performance](#performance) |
| Correct spelling and grammar of the original before translating | On | See [How a translation is made](#how-a-translation-is-made) |
| Personal dictionary & style | Empty | Up to 600 characters of instructions, e.g. "Keep product names unchanged" |

## Performance

On a PC without a supported GPU, *Run performance test* typically shows about 9 tokens/s
for Qwen3 4B and 5 tokens/s for Qwen3 8B, with "CPU only (no GPU used)". Qwen3 14B and
Gemma 4 12B are larger, so expect about 3 tokens/s on a CPU (estimated, not measured). Each request
has two parts:

1. **Reading** the instructions and your message. LinguaLocal keeps the instructions
   identical between requests with the same language and tone, so Ollama reuses its
   processed form and mainly reads your message.
2. **Writing** the answer, token by token. This speed depends on the model and hardware.

With **Load the model in advance** enabled, the needed model is loaded and the instructions
are pre-processed in the background: at start-up, when you change model, language or tone,
and when you return to the window. A request you start always takes priority over this
background work. The trade-off is that Ollama starts as soon as LinguaLocal opens and keeps
one model in memory (about 3 GB for Qwen3 4B, 5.5 GB for Qwen3 8B, an estimated 8–11 GB for Qwen3 14B and Gemma 4 12B) for 30 minutes after the last use.

After each request the status bar shows where the time went, for example
`Done in 21.4 s • 2 model calls • load 0.0 s, reading 6.1 s, writing 13.9 s`. More than one
model call means the original was corrected first, or an attempt was rejected and retried.

Other ways to make it faster:

- Turn off *Correct spelling and grammar of the original* for carefully written text.
- Install and select Qwen3 4B (see [Models](#models)). It is roughly twice as fast as Qwen3 8B on CPU.
- Split long messages. Generation time grows with the length of the answer.
- An identical request (same text, language, tone and model) is answered instantly from memory.
- GPU use is decided by Ollama. A supported NVIDIA or AMD GPU with enough memory gives
  the largest speed-up.

## Diagnostics

| Button | What it does |
|---|---|
| Test languages | Re-runs the six setup tests on every installed model and updates the routing |
| Check installation | Shows the LinguaLocal and Ollama versions, which models are installed, the enabled models per language, and what is loaded |
| Full benchmark | Scores every installed model for correctness and speed (see [below](#full-benchmark)) |
| Delete selected model | Deletes the model selected in the table from the disk, after you confirm. Other programs that use it in Ollama lose it too |
| Run performance test | Loads each installed model cold, then times the same Spanish translation: load time, time to first text, total time, reading and writing speed, and GPU use |

The test report is `%LOCALAPPDATA%\LinguaLocal4\translation-checks-5.0.txt`. It covers only the
fixed test messages, and the tone checks are heuristic. Review it for meaning and register.

### Full benchmark

Every installed model translates the same 40 fixed messages, 10 into each of Spanish, English,
Catalan and Romanian, exactly as the app does it: correct, translate, check, retry once. Your own
texts are not used. The table then shows, per model:

| Column | Meaning |
|---|---|
| Correct | Points in percent. 1 point: every expected fact is present and nothing is doubtful. Half a point: the app would show a VERIFY warning. 0: no translation, a missing fact, or a known mistake |
| Spanish … Romanian | The same score per language |
| Seconds / message | The typical (median) time for one message, without loading the model |
| Slowest, Load | The slowest message, and the time to load the model |

The log lists every message that lost points, with the translation, and ends with a conclusion. It
says a model *can be deleted* only if another one is at least as correct in every language and at
least as fast, or if the model could not run.

- Without a GPU it can take an hour or more. **Stop** keeps the models that are finished.
- The score checks facts (names, numbers, negation, days, typical mistakes), not style. A
  difference of less than 10 points may be chance, so also read the translations in the log.
- Results are saved in `%LOCALAPPDATA%\LinguaLocal4\benchmark50.json`.

## Memory and closing

- Only one model is loaded at a time. Setup sets `OLLAMA_MAX_LOADED_MODELS=1` for your Windows user.
  This also affects other Ollama clients in your account. Restart Windows once if Ollama was already running.
- When switching models, LinguaLocal unloads its previous model first. It never unloads
  models it does not use.
- **X**, Alt+F4 and tray **Quit** unload LinguaLocal's models and close the app. Minimize keeps the session.
  This can affect another client using the same model.
- An Ollama server started by LinguaLocal is stopped on exit. An Ollama server that was already
  running stays running.
- A forced termination, a crash or shutting Windows down can skip this clean-up. Model files are deleted only with **Delete selected model**.

## Troubleshooting

| Problem | What to do |
|---|---|
| "Already running" | Look in the system tray, or wait a few seconds for the previous window to finish closing |
| "Another LinguaLocal process is using Ollama" | Wait for the other window or the setup tests to finish |
| "Another Ollama model is loaded: <name>" | Close the program that uses that model, or run `ollama stop <name>`. During setup you are asked whether to unload it |
| "No translation model is installed" | Run `Install.cmd` again. It downloads the models |
| A model is missing from the **Model** list | It is not installed. See [Models](#models) |
| A language shows "Blocked • see Diagnostics" | Run *Diagnostics → Test languages*. Every installed model failed the tests for it. You can also install another one (see [Models](#models)) |
| "model requires more system memory" | Close other programs, or install and choose Qwen3 4B (see [Models](#models)) |
| "Ollama not found" | Run `Install.cmd` again |
| Setup failed | Read `install-error50.txt` and `validation-error50.txt` in `%LOCALAPPDATA%\LinguaLocal4`, then run `Install.cmd` again. Only `complete50.txt` confirms a completed setup |
| "The saved texts file was damaged" | A damaged `library.sqlite` was renamed to `library.sqlite.damaged-<date>` and a new one created |
| The shortcut or LinguaLocal.exe does not open | Run `Install.cmd` again. Setup tests LinguaLocal.exe, and if it cannot open the app (for example because security software blocks an unsigned program), the shortcuts start Python directly. You can also press Win+R and run `"%LOCALAPPDATA%\LinguaLocal4\runtime50\Scripts\pythonw.exe" -I -m llwindow` |
| "LinguaLocal is not installed correctly" | LinguaLocal.exe cannot find `runtime50`. Run `Install.cmd` again |

## Uninstall

1. Close LinguaLocal and delete the **LinguaLocal** shortcuts from the Desktop and from
   `shell:Programs` (Win+R). Older versions used shortcuts named "LinguaLocal 4.x RC".
2. Delete `%LOCALAPPDATA%\LinguaLocal4\runtime50`, `LinguaLocal.exe` and `LinguaLocal.ico`. Older versions are in `runtime45`, `runtime46` and `runtime47`.
3. To also remove your settings and saved texts, delete the whole `%LOCALAPPDATA%\LinguaLocal4` folder.
4. Optional: restore the previous `OLLAMA_MAX_LOADED_MODELS` value recorded in
   `previous-model-limit.txt` in Windows Environment Variables (delete the variable if it says
   "(not set)"), then sign out.

Python, Ollama and the models are shared with other programs, so they are left in place.
Remove them separately if you no longer need them (`ollama list` shows them; for example `ollama rm qwen3:4b`).

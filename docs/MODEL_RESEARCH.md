# Model research: alternatives to Qwen3 4B / 8B

Research date: 2026-12-23. Scope: Romanian ⇄ Spanish / English / Catalan, CPU only, 16 GB RAM,
Ollama, JSON-schema output, one model loaded at a time, `num_ctx=4096`.

> **Decision (5.3.0):** EuroLLM 9B Instruct 2512 (Q5_K_M) was tried as the default and dropped. In the setup
> tests on the target PC it failed Spanish: it added a question to a statement and returned Romanian text
> instead of a translation. Qwen3 4B stays the default. For PCs with 24 GB of RAM, Qwen3 14B and Gemma 4 12B
> were added as optional models; neither has been tested on real messages yet. TranslateGemma was not added:
> it needs a fixed translation-only prompt, so it cannot follow tones, replies or the correction step.
> The text below is the research as written before these decisions, for 16 GB of RAM.

**No default changes follow from this document.** Nothing here was run on the target PC. Only the
evaluation set can decide whether a candidate beats Qwen3.

## How to read the numbers

- **Size** is the download size from the Ollama registry or Hugging Face on the research date (GB = 10⁹ bytes).
- **RAM** is an estimate: file size plus about 0.5–1.5 GB for a 4096-token context and the runner. It was not measured.
- **Speed** is a rough estimate scaled from the project's Qwen3 figures (4B ≈ 9 tok/s, 8B ≈ 5 tok/s) by file size.
  It was not measured, and architecture can change it noticeably.
- **RO / CA** says whether the publisher names Romanian and Catalan. A claim is not a quality result.
- **JSON:** Ollama applies the `format` schema in the runner, so GGUF models can use it regardless of
  training (see [JSON output and thinking](#json-output-and-thinking) for the exceptions). Valid JSON
  does not mean the model translates well inside it. None of the candidates was tested with the app's schema.

## Shortlist (4)

| # | Model | Tag | Size | Est. RAM | Est. speed | Licence | Correction step |
|---|---|---|---|---|---|---|---|
| 1 | EuroLLM 9B Instruct 2512, Q4_K_M and Q5_K_M | `hf.co/mradermacher/EuroLLM-9B-Instruct-2512-GGUF:Q5_K_M` | 5.6 / 6.5 GB | 6–8 GB | 3.5–4.5 tok/s | Apache 2.0 | Yes |
| 2 | Gemma 4 E4B (QAT) | `gemma4:e4b-it-qat` | 6.15 GB | 7–8 GB | 4–5 tok/s | Apache 2.0 | Yes |
| 3 | TranslateGemma 4B | `translategemma:4b` | 3.30 GB | 4–5 GB | 6–7 tok/s | Gemma Terms | No |
| 4 | SalamandraTA 7B v3 | `hf.co/BSC-LT/salamandraTA-7B-instruct-GGUF:Q4_K_M` | 4.85 GB | 5.5–6.5 GB | about 5 tok/s | GPL-3.0 | No |

1. **EuroLLM 9B 2512**: the best documented fit. It names both Romanian and Catalan, is a normal chat model
   (so it can proofread and translate), has no thinking mode and is Apache 2.0. The technical report for the
   earlier EuroLLM-9B-IT shows it ahead of the other models it compared on Romanian and Catalan translation
   (table below). Those figures are not for the 2512 release and the comparison does not include Qwen3.
2. **Gemma 4 E4B**: the newest small general model with a permissive licence, in roughly the Qwen3 8B slot.
   The model card claims 140+ languages but does not itemise Romanian or Catalan, so this is the least
   documented language claim on the shortlist.
3. **TranslateGemma 4B**: the candidate for the fast slot. It lists `ro` and `ca`, and its report gives
   per-language results showing a clear gain over Gemma 3 4B. Translation only.
4. **SalamandraTA 7B v3**: built by BSC for translation among European languages with a focus on the
   languages of Spain, so it is the one to test for Catalan and Spanish. Translation only.

Suggested evaluation order: 1, 2, 3, 4. Models 1 and 2 fit the current two-step pipeline with small
changes. Models 3 and 4 need their own prompt adapter and are only worth that work if their raw
translations are clearly better.

**Runners-up**

- **Qwen3.5 4B** (`qwen3.5:4b-q4_K_M`): the cheapest upgrade to try, since prompts and behaviour are closest to
  today's. Add it to the evaluation if runs are cheap.
- **Tiny Aya Global** (`hf.co/CohereLabs/tiny-aya-global-GGUF:Q4_K_M`): very small and fast, names RO and CA,
  but its licence is non-commercial.

## Integration notes (apply to any new model)

These come from reading `src/llengine.py` **before 5.3.0**. The model registry in 5.3.0 replaced `MODELS`
and made `/no_think`, `think`, `num_ctx` and `format` settings of each model
(see [Architecture](ARCHITECTURE.md#model-registry)).

- `MODELS` is a hard-coded pair of Qwen3 tags, and several functions treat "not in `MODELS`" as a foreign model.
- `/no_think` is appended to both system prompts. It is Qwen3 syntax and would be plain text to other models.
  It should be added per model.
- `validate()` disables Spanish for a model whose formal and natural outputs are identical. A translation-only
  model that ignores tone would probably fail this test even if its translations are good.
- The correction step asks for a same-language proofread. TranslateGemma and SalamandraTA are not trained
  for that. Because only one model may be loaded, using them would mean skipping correction or swapping
  models between the two steps (slow on CPU).
- The app's `format` schema and `think=False` need a recent Ollama. Require **0.31.2 or later**
  (latest at research time: 0.40.25).
- Imports from `hf.co/...` use the chat template stored in the GGUF. Check the rendered prompt before trusting results.

### JSON output and thinking

- Gemma 4: `think=false` silently disabled `format` until Ollama 0.21.1
  ([ollama#15260](https://github.com/ollama/ollama/issues/15260), closed).
- Qwen3.5: the same class of bug, reported fixed in 0.31.2
  ([ollama#14645](https://github.com/ollama/ollama/issues/14645), closed). One comment there says Qwen3
  itself was affected from 0.30.0. That was not verified, but it matters to the current app.
- MLX builds ignore `format` ([ollama#17183](https://github.com/ollama/ollama/issues/17183)). MLX is for
  macOS, so it should not affect Windows.
- Qwen3.5 4B can return only thinking text in long conversations
  ([ollama#18916](https://github.com/ollama/ollama/issues/18916), open). The app sends single-turn requests.

The evaluation should record, per model, the share of replies that parse and match the schema.

## Published translation results

No source found gives Romanian ⇄ Spanish or Romanian ⇄ Catalan results for these models. Everything below
is to or from English.

**EuroLLM technical report, COMET-22 on WMT24++ (higher is better)**, [arXiv 2506.04079](https://arxiv.org/pdf/2506.04079), Tables 39 and 49.
EuroLLM here is the earlier 9B-IT, and Salamandra is the 7B chat model, **not** SalamandraTA.

| Model | en→ro | ro→en | en→ca | ca→en |
|---|---|---|---|---|
| EuroLLM-9B-IT | 85.67 | 84.96 | 81.21 | 83.62 |
| Gemma-2-9B-IT | 81.76 | 83.74 | 78.84 | 82.67 |
| Aya-Expanse-8B | 84.85 | 84.67 | 74.28 | 81.64 |
| Salamandra-7B-IT | 82.43 | 84.25 | 80.5 | 83.6 |
| Llama-3.1-8B-IT | 80.29 | 82.18 | 77.82 | 80.76 |
| Qwen-2.5-7B-IT | 68.53 | 81.65 | 67.38 | 81.03 |

The pattern worth testing for Qwen3: Qwen 2.5 was far weaker writing Romanian and Catalan than reading them.

**TranslateGemma technical report, MetricX on WMT24++ (lower is better)**, [arXiv 2601.09012](https://arxiv.org/pdf/2601.09012), Table 4.

| Direction | TranslateGemma 4B | Gemma 3 4B | TranslateGemma 12B | Gemma 3 12B |
|---|---|---|---|---|
| en→ro | 4.18 | 5.70 | 3.25 | 4.39 |
| en→ca | 5.20 | 6.97 | 3.58 | 4.89 |

The two tables use different metrics and cannot be compared with each other.

**WMT25 / WMT26:** no per-language Romanian figures for small models were extracted, and no official WMT26
general-task ranking was located.

## Candidates

### EuroLLM 9B Instruct 2512
- **Version:** 9B, December 2025 release (`2512`).
- **Size:** Q4_K_M 5.58, Q5_K_M 6.52, Q6_K 7.51, Q8_0 9.73 GB.
- **RAM:** about 6–7 GB (Q4), 7–8 GB (Q5), 10–11 GB (Q8).
- **Licence:** Apache 2.0.
- **RO / CA:** both listed (35 languages).
- **JSON:** via Ollama `format`; no known issue.
- **Thinking:** none.
- **Ollama:** no official library entry. Either `hf.co/mradermacher/EuroLLM-9B-Instruct-2512-GGUF:Q5_K_M`
  (or `:Q4_K_M`, `:Q8_0`), or the community package
  `langedrag/eurollm-9b-instruct-2512:9b-q4_K_M` (Q4_K_M, 5.58 GB) / `langedrag/eurollm-9b-instruct-2512` (Q8_0).
  The community package documents its conversion, including a removed leading BOS token that the default
  llama.cpp conversion adds. Whether the `mradermacher` files have that problem was not checked.
- **Caveat:** that packager measured Q4_K_M well below Q8_0 (Belebele 66% vs 74%, seven languages, not
  including Romanian or Catalan). Evaluate more than one quantization.
- **22B:** `langedrag/eurollm-22b-instruct-2512` is 13.7 GB at Q4_K_M, too large for this PC.
- **Sources:** [model card](https://huggingface.co/utter-project/EuroLLM-9B-Instruct-2512),
  [GGUF](https://huggingface.co/mradermacher/EuroLLM-9B-Instruct-2512-GGUF),
  [community Ollama package and tests](https://github.com/langedrag/eurollm-ollama),
  [technical report](https://arxiv.org/pdf/2506.04079).

### Gemma 4 (E2B, E4B, 12B)
- **Size:** E2B 4.59; E4B 6.58 (Q4_K_M), 6.15 (QAT); 12B 8.02 (Q4_K_M), 7.15 (QAT) GB.
- **RAM:** about 5–6 GB (E2B), 7–8 GB (E4B), 8–10 GB (12B).
- **Licence:** Apache 2.0.
- **RO / CA:** not itemised in the card (140+ pretraining languages).
- **JSON:** yes, Ollama 0.21.1 or later with `think=false`.
- **Thinking:** enabled by a `<|think|>` token; send `think=false`.
- **Ollama:** `gemma4:e2b`, `gemma4:e4b`, `gemma4:e4b-it-qat`, `gemma4:12b`, `gemma4:12b-it-qat`.
- **Note:** 12B fits but would run at an estimated 3–3.5 tok/s. Try it only if E4B looks promising.
  26B and 31B do not fit.
- **Sources:** [Ollama](https://ollama.com/library/gemma4), [12B card](https://huggingface.co/google/gemma-4-12B-it),
  [model card](https://ai.google.dev/gemma/docs/core/model_card_4).

### TranslateGemma (4B, 12B)
- **Size:** 4B 3.30 (Q4_K_M), 4.95 (Q8_0); 12B 8.11 GB (Q4_K_M).
- **RAM:** about 4–5 GB (4B Q4), 9–10 GB (12B).
- **Licence:** Gemma Terms of Use (use restrictions apply; local use allowed).
- **RO / CA:** both listed, with `ro-RO` / `ca-ES` codes.
- **JSON:** `format` applies, but the model expects a fixed translation prompt and was trained to answer
  with the translation only. Quality inside JSON is untested.
- **Thinking:** none.
- **Prompt:** one user message in the documented form, naming both languages and their codes, with two blank
  lines before the text. The Ollama template merges a system message into a user turn, so the app's system
  prompt cannot be used as is.
- **Ollama:** `translategemma:4b`, `translategemma:4b-it-q8_0`, `translategemma:12b`.
- **Sources:** [Ollama](https://ollama.com/library/translategemma), [report](https://arxiv.org/pdf/2601.09012).

### SalamandraTA 7B Instruct v3
- **Size:** 4.85 GB (Q4_K_M, the only official quantization).
- **RAM:** about 5.5–6.5 GB.
- **Licence:** **GPL-3.0** for v3 (the base model is Apache 2.0). Running it locally is fine. Redistributing the
  weights with the app would bring GPL obligations.
- **RO / CA:** both listed (40 languages + 3 varieties).
- **JSON:** `format` applies; the card says the model has no chat or instruction-following training outside its
  translation tasks, so quality inside JSON is untested.
- **Thinking:** none.
- **Prompt:** ChatML with an empty system turn, for example
  `Translate the following text from Romanian into Catalan.\nRomanian: … \nCatalan: ` (keep the trailing space).
  It also has a register (formal / informal) template, which could serve the tone setting.
- **Ollama:** `hf.co/BSC-LT/salamandraTA-7B-instruct-GGUF:Q4_K_M` (manifest resolves; not run).
- **Caveat:** the publisher reports a 1–2 BLEU loss for Q4_K_M against full precision. The 2B models are older.
- **Sources:** [card](https://huggingface.co/BSC-LT/salamandraTA-7b-instruct),
  [GGUF](https://huggingface.co/BSC-LT/salamandraTA-7B-instruct-GGUF).

### Qwen3.5 (4B, 9B)
- **Size:** 4B 3.32 (Q4_K_M), 5.16 (Q8_0); 9B 6.55 GB (Q4_K_M).
- **RAM:** about 4–5 GB (4B), 7.5–8 GB (9B).
- **Licence:** Apache 2.0.
- **RO / CA:** 201 languages claimed; the card does not itemise them.
- **JSON:** yes, Ollama 0.31.2 or later.
- **Thinking:** send `think=false`; `/no_think` should not be assumed to work.
- **Ollama:** `qwen3.5:4b-q4_K_M`, `qwen3.5:9b-q4_K_M`.
- **Sources:** [Ollama](https://ollama.com/library/qwen3.5), [4B card](https://huggingface.co/Qwen/Qwen3.5-4B).

Newer Qwen generations offer nothing that fits: Qwen3.6 and Qwen4 open weights start at 35B
(`qwen4:35b-a3b`). Smaller Qwen4 models were announced but not found released. **Qwen2.5 7B**
(`qwen2.5:7b`, 4.68 GB, Apache 2.0) is older than the current models and is not worth testing.

### Aya family (Cohere)
| Model | Size | Licence | RO | CA | Verdict |
|---|---|---|---|---|---|
| Tiny Aya Global (3.35B) | 2.14 (Q4_K_M), 3.57 (Q8_0) GB; 3–5 GB RAM | CC-BY-NC 4.0 | yes | yes | Runner-up (licence) |
| Aya Expanse 8B (`aya-expanse:8b`) | 5.06 GB; about 6–7 GB RAM | CC-BY-NC 4.0 + use policy | yes | **no** | Excluded |

No thinking mode in either. JSON via `format`, untested. Tiny Aya is not in the Ollama library; import from
`hf.co/CohereLabs/tiny-aya-global-GGUF`.
Sources: [Tiny Aya](https://huggingface.co/CohereLabs/tiny-aya-global),
[GGUF](https://huggingface.co/CohereLabs/tiny-aya-global-GGUF),
[Aya Expanse](https://ollama.com/library/aya-expanse:8b).

### Excluded

| Model (version) | Tag | Size | Est. RAM | Licence | RO / CA claim | JSON / thinking | Why excluded |
|---|---|---|---|---|---|---|---|
| Gemma 3 4B / 12B | `gemma3:4b`, `gemma3:12b` | 3.35 / 8.16 GB | 4–5 / 9–10 GB | Gemma Terms | not itemised (140+) | `format`; no thinking | Superseded by Gemma 4 and TranslateGemma |
| Gemma 3n E4B | `gemma3n:e4b` | 9.77 GB (registry total) | not estimated | Gemma Terms | not checked | `format`; no thinking | Superseded |
| Ministral 3 3B / 8B (2512) | `ministral-3:3b`, `ministral-3:8b` | 2.95 / 6.02 GB | 4 / 7 GB | Apache 2.0 | neither named ("dozens of languages") | `format`; no thinking by default | No RO/CA claim |
| Mistral Nemo 12B | `mistral-nemo:12b` | 7.07 GB | 8–9 GB | Apache 2.0 | not verified | `format`; no thinking | Old, slow, no verified claim |
| Mistral 5 Nano | `mistral-5-nano` | 95B | does not fit | modified MIT | ~50 languages | n/a | Too large |
| Llama 3.1 8B / 3.2 3B | `llama3.1:8b`, `llama3.2:3b` | 4.92 / 2.02 GB | 6 / 3 GB | Llama community | neither official | `format`; no thinking | No RO/CA claim |
| TowerInstruct 7B v0.2 | GGUF import | not checked | not estimated | CC-BY-NC 4.0 | neither | n/a | No RO/CA |
| Tower-Plus 9B | `hf.co/mradermacher/Tower-Plus-9B-GGUF` | 5.76 GB (Q4_K_M) | 6–7 GB | CC-BY-NC-SA 4.0 | RO yes, **CA no** | `format`; no thinking | No Catalan |
| HY-MT1.5 7B (Tencent) | GGUF import | not checked | not estimated | Tencent community licence | neither listed | n/a | **Licence does not apply in the EU**; no RO/CA |
| Granite 4.1 8B | `granite4.1:8b` | 5.35 GB | 6–7 GB | Apache 2.0 | not verified | `format`; no thinking | No verified claim |
| RoLlama 3.1 8B | GGUF import | not checked | not estimated | CC-BY-NC 4.0 | RO only | n/a | No Catalan |
| SalamandraTA 2B | `hf.co/BSC-LT/salamandraTA-2B-instruct-GGUF` | not checked | not estimated | Apache 2.0 | both | `format`; no thinking | Older than the 7B v3; possible later speed option |
| ALIA 40B | n/a | 40B | does not fit | Apache 2.0 | both | n/a | Too large |

## Quantization

| Level | Use |
|---|---|
| Q4_K_M | Default. Best speed; measurable quality loss on EuroLLM and SalamandraTA. |
| Q5_K_M | About 17% larger than Q4_K_M and correspondingly slower. Worth testing for EuroLLM. |
| Q8_0 | About 1.5–1.75× the size of Q4_K_M. On a CPU the speed cost is large. Use it for models of 4B or less, or as a quality reference. |
| QAT Q4_0 | Gemma 4's quantization-aware builds; smaller than Q4_K_M. Prefer them, but compare once. |

## Not verified

- No model was downloaded or run. RAM and speed are estimates.
- Romanian and Catalan quality for Gemma 4 and Qwen3.5.
- Behaviour of TranslateGemma and SalamandraTA under a JSON schema.
- The Ollama templates of the `hf.co` imports.
- Licence texts were identified from registry and repository metadata, not reviewed legally.

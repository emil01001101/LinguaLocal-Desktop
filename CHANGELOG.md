# Changelog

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

# LinguaLocal Desktop

A private translation and reply assistant for Windows 11. Everything runs on your own PC
through [Ollama](https://ollama.com) with four models: Qwen3 4B (the default), Qwen3 8B,
Qwen3 14B and Gemma 4 12B. A benchmark shows which work best on your PC, and you can delete the rest. Your messages never leave the computer.

It is built for one everyday job: understanding messages in Spanish, English or Catalan
and answering them well, starting from Romanian.

- **Translate**: translate or rewrite text in Spanish (Spain), English (UK/US), Catalan,
  Romanian, or the same language, in one of 11 tones (Natural, Polite, Formal, Professional…).
- **Incoming & reply**: paste a received message, read it in Romanian, write what you want
  to say in Romanian, and get a ready-to-send reply in the sender's language. You can also
  check the reply by translating it back into Romanian.
- **Three-step pipeline**: (1) the language of the original is detected, (2) the original is
  corrected in its own language (spelling, diacritics, grammar) without changing its meaning,
  (3) only then is it translated. Informal or misspelled text such as *buna dimineataa, azi nu
  venim la cafea ca e prea frig* is translated from its corrected form, which you can see.
- **Checks before display**: every result passes deterministic checks for language,
  negation, statement vs question, weekdays, deadlines, numbers, currencies, links,
  e-mail addresses, added emojis and invented content. A doubtful result is
  retried once. If it is still doubtful, it is shown with a **VERIFY** warning and is never
  copied automatically.
- **Benchmark**: scores every model for correctness and response time on your PC, with a
  button to delete the ones you do not need.
- **Saved texts**: favorites, plus an optional history of the last 20 results.

> Small language models make mistakes. The checks catch common ones (a changed amount, a
> wrong weekday, a lost link) but not every change of meaning. Read results before sending.

## Requirements

| | |
|---|---|
| OS | Windows 11 x64 |
| Memory | 8 GB RAM for Qwen3 4B (the default), 16 GB for Qwen3 8B, 24 GB recommended for Qwen3 14B and Gemma 4 12B |
| Disk | About 40 GB free on C: for a new installation (Python, Ollama and all four models, about 25 GB of downloads) |
| Network | Needed only during setup (Python package index, Ollama registry, WinGet) |
| GPU | Optional, detected and used automatically by Ollama. Without one, everything runs on the CPU (see [Performance](docs/USER_GUIDE.md#performance)) |

## Install

1. Download the latest `LinguaLocal-Desktop-<version>.zip` from
   [Releases](https://github.com/emil01001101/LinguaLocal-Desktop/releases), or clone this
   repository.
2. Extract it into a new local folder and close any older LinguaLocal window.
3. Run `Install.cmd` as your normal user (not as administrator).

Setup installs Python 3.12 and Ollama with WinGet if they are missing, creates a private
Python environment, downloads the missing models, tests every installed model on six fixed
translations, and creates a **LinguaLocal** shortcut on the Desktop and in the Start menu.
Rerun `Install.cmd` at any time to repair the installation.

After setup, the app is started by **`LinguaLocal.exe`** in `%LOCALAPPDATA%\LinguaLocal4`.
The shortcuts point to it, and you can pin it to the taskbar or Start menu.

The installation is not digitally signed. Review the files before running them.

## Use

Open **LinguaLocal** from the Desktop or Start menu, or run `%LOCALAPPDATA%\LinguaLocal4\LinguaLocal.exe`.

| Shortcut | Action |
|---|---|
| Ctrl+Enter | Translate / Draft reply on the current tab |
| Esc | Stop the current generation |
| Alt+Shift+S / E / C / R | Translate into Spanish / British English / Catalan / Romanian |
| Ctrl+Alt+Space | Open the window from anywhere (optional, enable in Preferences) |

See the [User guide](docs/USER_GUIDE.md) for each screen, the model routing, preferences,
diagnostics, troubleshooting and uninstallation.

## Privacy

- Translation runs only on `127.0.0.1:11434`. The app makes no other network requests.
- No clipboard monitoring: text is copied and pasted only when you click.
- History is off by default. Settings and saved texts are stored **unencrypted** in
  `%LOCALAPPDATA%\LinguaLocal4`.
- Repeated identical requests are answered from an in-memory cache that is never written to disk.

## Documentation

- [User guide](docs/USER_GUIDE.md)
- [Architecture](docs/ARCHITECTURE.md): how requests, model handling and checks work
- [Development](docs/DEVELOPMENT.md): running the tests and building a release
- [Changelog](CHANGELOG.md)

## License

Open source under the [MIT License](LICENSE). Copyright (c) 2026 Emil M.

The Qwen3 and Gemma 4 models and Ollama are separate projects with their own licenses.

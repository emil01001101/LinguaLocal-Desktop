# Development

## Layout

```
Install.cmd, install.py     Windows setup
requirements.txt            Hash-pinned runtime dependencies (Windows wheels)
src/                        Application (llwindow, llengine, llchecks) and pyproject.toml
tests/                      Checks that run against a simulated Ollama server
eval/                       Test messages and runner for real models (results/ is not committed)
launcher/                   LinguaLocal.exe source (C), resources, icon, build script
install_shortcuts.py        Setup step 5: launcher, shortcuts and launch test
tools/build_release.py      Builds the release ZIP
tools/make_icon.py          Redraws launcher/lingualocal.ico
docs/                       Documentation
```

## Running the checks

Most checks turn the correction step off to test one feature at a time. `check_pipeline.py`
tests it with it on.

The checks need no models, GPU or Windows. They start an HTTP server that imitates the
Ollama API and drive the real window off-screen.

```
python -m venv .venv
.venv/bin/pip install PySide6-Essentials==6.8.3 lingua-language-detector==2.1.1
.venv/bin/python tests/run_all.py
```

Those are the versions in the release (Python 3.12). On Python 3.14, install
`"PySide6-Essentials>=6.10" "lingua-language-detector>=2.1"` instead.

On Windows, use `.venv\Scripts\python.exe`. Output lines that start with `FAIL <model> / ...`
are expected: some checks feed deliberately wrong translations to the test routine.

| File | Covers |
|---|---|
| `check_models.py` | The model registry: switches per model, foreign and missing models, setup downloads, the optional model per step |
| `check_pipeline.py` | Detect → correct → translate, the correction guard, negation and question checks, greetings |
| `check_release.py` | Deadline vs "until", the fixed prompt, progress reporting, labels |
| `check_accuracy.py` | Numbers, currencies, links, false rejections, damaged files, Stop, unsure language detection |
| `check_performance.py` | Preloading, prompt priming, result reuse, one model per conversation, abortable loads, the context budget |
| `check_core.py` | Weekday matrix, the setup test routine and routing, model switching, closing and unloading |
| `check_bench.py` | The benchmark and its scores, deleting models, added negation |
| `check_eval.py` | The evaluation cases and `eval/run_eval.py` (see [eval/README.md](../eval/README.md) for real-model runs) |

`check_performance.py` accepts a source folder as an argument, so you can compare versions:
`python tests/check_performance.py path/to/other/src`.

What the checks cannot tell you: translation quality and speed with the real models, and
Windows-specific behavior (shortcuts, registry, global hotkey, `msvcrt` locks). Verify those on
a Windows PC with *Diagnostics → Test languages* and *Full benchmark*.

## Building a release

1. Update `version` in `src/pyproject.toml`, the window title in `src/llwindow.py`, and `CHANGELOG.md`.
   If the on-disk format changes, also update the versioned file names (`runtime50`,
   `model-routes50.json`, `*50.txt`) in `install.py`, `src/llengine.py` and `src/llwindow.py`.
2. Run `python tests/run_all.py`.
3. Run `python tools/build_release.py`. The ZIP is written to `dist/`. It needs the
   MinGW-w64 cross compiler (`apt install gcc-mingw-w64-x86-64`) to build LinguaLocal.exe.
   On Windows, build it with MSYS2's MinGW-w64 toolchain using the same commands as `launcher/build.sh`.
4. Attach the ZIP to a GitHub release.

`install.py` installs the wheel from the ZIP if present. Otherwise (a plain checkout), it
builds the app from `src/`, which downloads `setuptools` from the Python package index.

## Dependencies

`requirements.txt` pins exact versions with SHA-256 hashes of the Windows x64 / CPython 3.12
wheels. To upgrade one, download the new wheel for that platform and update the hash, e.g.

```
pip download --only-binary=:all: --platform win_amd64 --python-version 3.12 PySide6-Essentials==<ver>
pip hash <file>.whl
```

Keep `src/pyproject.toml` dependencies in sync.

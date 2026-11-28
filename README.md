# SmartRenameAI Lite - first modular split

This is a modular refactor of the uploaded v3.2 dry-run prototype. It preserves the
main workflow: extract content, summarize it with Ollama, generate a filename,
clean the suggestion, and preview the result.

## Modules

- `config.py` - shared settings, supported extensions, and prompts.
- `engines/ollama_client.py` - one shared Ollama HTTP client.
- `engines/text_engine.py` - text, code, PDF, DOCX, and PPTX extraction.
- `engines/image_engine.py` - image preparation and optional OCR.
- `intelligence/analyzer.py` - content-to-summary stage.
- `intelligence/filename_generator.py` - summary-to-filename stage.
- `intelligence/validator.py` - deterministic cleanup and preview collision handling.
- `main.py` - command-line orchestration and dry-run output.

## Setup (Windows PowerShell)

```powershell
cd F:\SmartRenameAI-Lite
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
ollama pull qwen2.5vl:3b
```

If PowerShell blocks activation, run this once in the current terminal:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

## Run

```powershell
python main.py "F:\path\to\your\test_docs"
```

Optional OCR:

```powershell
python main.py "F:\path\to\your\test_docs" --ocr
```

The program is still **dry-run only**. It does not rename, move, quarantine,
trash, or delete files. The duplicate-name check only prevents colliding
suggestions within the current preview batch; persistent SHA-256 duplicate
detection and SQLite tracking are not implemented yet.

## Important

The original prototype supported separate code and vision model overrides.
Those options remain available for compatibility, but the default model for
both is now `qwen2.5vl:3b`, matching the Lite design direction.

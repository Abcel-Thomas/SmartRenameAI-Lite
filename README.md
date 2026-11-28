# SmartRenameAI Lite

A modular, local-first file analysis and filename suggestion prototype powered by Ollama.

## Current modules

- config.py - shared settings, supported extensions, and prompts.
- engines/ollama_client.py - shared Ollama HTTP client.
- engines/text_engine.py - text, code, PDF, DOCX, and PPTX extraction.
- engines/image_engine.py - image preparation and optional OCR.
- intelligence/ - content analysis, filename generation, and validation.
- file_manager/scanner.py - read-only recursive file discovery.
- file_manager/hasher.py - streaming SHA-256 calculation.
- file_manager/inventory.py - connects scanning and hashing to SQLite; records exact duplicate relationships.
- database/ - SQLite metadata, duplicate, and approval-gated operation persistence.
- tests/ - automated tests for the database, scanner, hasher, and inventory service.
- main.py - existing AI naming command-line workflow (still dry-run).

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

## Run the AI naming preview

```powershell
python main.py "F:\path\to\your\test_docs"
```

Optional OCR:

```powershell
python main.py "F:\path\to\your\test_docs" --ocr
```

## Run tests

```powershell
python -m unittest discover -s tests -v
```

## File inventory status

The scanner, streaming SHA-256 hasher, SQLite inventory service, and exact-duplicate relationship recording are implemented as Python modules. The inventory service is not yet wired into the main.py command-line workflow.

Example use from Python:

```python
from database import DatabaseManager
from file_manager import InventoryService

db = DatabaseManager(r"F:\SmartRenameAIData\inventory.db")
result = InventoryService(db).index_folder(r"F:\Documents")

print("Files indexed:", result.files_indexed)
print("New duplicate pairs:", len(result.duplicate_pairs))
print("Warnings:", result.errors)
```

Keep the database in the application's data directory, not inside the folder being indexed. Inventory only reads files and writes metadata to SQLite. It does not rename, move, trash, or delete files. All future filesystem operations must require explicit user approval and be recorded in the operation log.

The current AI naming workflow remains **dry-run only**. No file is renamed or moved.

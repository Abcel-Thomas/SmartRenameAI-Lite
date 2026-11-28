"""SmartRenameAI Lite - dry-run filename suggestion prototype."""

import argparse
import json
import sys
import time
import urllib.error
from pathlib import Path

from config import DEFAULT_MODEL, EXAMPLE_NAMES, IMAGE_EXTS, MAX_WORDS
from engines.image_engine import ocr_image
from engines.text_engine import extract_text
from intelligence.analyzer import get_last_raw_response, get_summary
from intelligence.filename_generator import get_name, shorten_name
from intelligence.validator import clean_name, unique_filename


def parse_arguments():
    parser = argparse.ArgumentParser(description="Suggest meaningful filenames using local Ollama.")
    parser.add_argument("folder", type=Path, nargs="?", default=Path("test_docs"))
    parser.add_argument("--model", default=DEFAULT_MODEL, help="model for documents and naming")
    parser.add_argument("--code-model", default=None, help="optional model for source-code analysis")
    parser.add_argument("--vision-model", default=DEFAULT_MODEL, help="model for images; pass '' to disable")
    parser.add_argument("--one-step", action="store_true", help="skip the summary step")
    parser.add_argument("--ocr", action="store_true", help="try Tesseract OCR before vision analysis")
    parser.add_argument("--labels", type=Path, help="optional JSON file containing expected filename keywords")
    return parser.parse_args()


def collect_files(folder: Path) -> list[Path]:
    return sorted(
        (
            path for path in folder.iterdir()
            if path.is_file()
            and not path.name.startswith(("~$", "."))
            and path.name.lower() not in {"thumbs.db", "desktop.ini"}
        ),
        key=lambda path: (path.suffix.lower() in IMAGE_EXTS, path.name.lower()),
    )


def process_file(path: Path, args) -> tuple[str, float, str]:
    extension = path.suffix.lower()
    is_image = extension in IMAGE_EXTS
    source = ""

    if is_image:
        if not args.vision_model and not args.ocr:
            return "", 0.0, "image; vision and OCR are both disabled"
    else:
        try:
            source = extract_text(path).strip()
        except Exception as error:
            return "", 0.0, f"could not read ({error.__class__.__name__})"
        if len(source) < 20:
            return "", 0.0, "no extractable text or unsupported file type"

    started = time.time()
    try:
        summary, guard = "", source
        name_model = args.model

        if is_image:
            if args.ocr:
                ocr_text = ocr_image(path)
                if len(ocr_text) >= 20:
                    summary = get_summary(args.model, "OCR text from image:\n" + ocr_text[:3000])
                    guard = ocr_text

            if not summary.strip() and args.vision_model:
                summary = get_summary(args.vision_model, "", path)
                if not summary.strip():
                    time.sleep(3)
                    summary = get_summary(args.vision_model, "", path)
                guard = summary
                name_model = args.vision_model

        elif args.one_step:
            summary = source
        else:
            model = (args.code_model or args.model) if extension in {
                ".py", ".js", ".ts", ".java", ".c", ".cpp", ".sql"
            } else args.model
            summary = get_summary(model, source)

        raw_name = ""
        suggestion = ""
        if len(summary.strip()) >= 10:
            raw_name = get_name(name_model, summary)
            suggestion = clean_name(raw_name, guard, extension, cap=False)

            if len(suggestion.split("_")) > MAX_WORDS:
                shortened = clean_name(
                    shorten_name(name_model, suggestion), guard, extension, cap=True
                )
                suggestion = shortened or clean_name(raw_name, guard, extension, cap=True)

        return suggestion, time.time() - started, summary

    except urllib.error.HTTPError as error:
        detail = error.read().decode(errors="ignore")
        raise RuntimeError(f"Ollama returned HTTP {error.code}: {detail}") from error
    except Exception as error:
        raise RuntimeError(f"Ollama call failed: {error}. Is Ollama running?") from error


def main():
    args = parse_arguments()

    if not args.folder.is_dir():
        args.folder.mkdir(parents=True, exist_ok=True)
        sys.exit(f"Created empty folder '{args.folder.resolve()}'. Add files and run again.")

    labels = json.loads(args.labels.read_text(encoding="utf-8")) if args.labels else {}
    files = collect_files(args.folder)
    if not files:
        sys.exit("No files found in that folder.")

    print(
        f"Model: {args.model} | Code: {args.code_model or 'same'} | "
        f"Vision: {args.vision_model or 'off'} | OCR: {'on' if args.ocr else 'off'} | "
        f"Mode: {'one-step' if args.one_step else 'two-step'} | Files: {len(files)}\n"
    )

    scored = hits = skipped = review = 0
    durations = []
    used = set()

    for path in files:
        suggestion, elapsed, summary_or_reason = process_file(path, args)

        if elapsed == 0.0:
            skipped += 1
            print(f"[SKIP] {path.name}: {summary_or_reason}\n")
            continue

        durations.append(elapsed)
        summary = summary_or_reason
        output = f"{path.name}\n"
        if not args.one_step or path.suffix.lower() in IMAGE_EXTS:
            output += f"   summary: {summary[:160]}\n"

        if not suggestion or suggestion in EXAMPLE_NAMES:
            review += 1
            diagnostic = get_last_raw_response()
            reason = f" model said: {str(diagnostic)[:80]}" if not summary.strip() else ""
            output += (
                f"   -> [REVIEW] no reliable name (empty or unusable description)"
                f"{reason}   ({elapsed:.1f}s)"
            )
        else:
            output += f"   -> {unique_filename(suggestion, path.suffix.lower(), used)}   ({elapsed:.1f}s)"

        if path.name in labels:
            scored += 1
            expected = labels[path.name]
            passed = bool(suggestion) and any(
                keyword.lower() in suggestion for keyword in expected
            )
            hits += passed
            output += f"   {'PASS' if passed else 'FAIL'} (wanted one of {expected})"

        print(output + "\n")

    print("-" * 50)
    if durations:
        print(f"Average time per file: {sum(durations) / len(durations):.1f}s (first call includes model load)")
    if skipped:
        print(f"Skipped: {skipped}")
    if review:
        print(f"Needs manual review: {review}")
    if scored:
        print(f"Keyword accuracy: {hits}/{scored} = {hits / scored:.0%}")
    else:
        print("No labels given, so review the names manually. Add --labels for a score.")

    print("\nDRY RUN ONLY: no files were renamed or moved.")


if __name__ == "__main__":
    main()

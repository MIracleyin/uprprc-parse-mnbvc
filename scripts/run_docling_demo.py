#!/usr/bin/env python3
"""
Minimal Docling PDF parsing demo.

Given one or more PDF files or directories, this script uses the custom
DoclingExtractor (PyMuPDF backend + post-processing) to extract text and
metadata, then writes results to disk for quick sanity checks.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from loguru import logger

from blocks.extractors.docling import DoclingExtractor, DoclingPostProcessingOptions



def collect_pdfs(raw_paths: list[str]) -> list[Path]:
    """Expand provided paths into a sorted list of PDF files.

    Supports directories, individual PDF files, and newline-delimited *.txt
    files containing one path per line (relative paths are resolved against
    the text file's parent directory).
    """

    pdfs: list[Path] = []
    seen: set[Path] = set()

    def add_pdf(path: Path) -> None:
        if path not in seen:
            pdfs.append(path)
            seen.add(path)

    def resolve_candidate(raw: str, base_dir: Path | None) -> Path:
        raw_path = Path(raw.strip()).expanduser()
        candidates: list[Path] = []
        if raw_path.is_absolute():
            candidates.append(raw_path)
        else:
            if base_dir is not None:
                candidates.append((base_dir / raw_path).expanduser())
            candidates.append(raw_path)

        for candidate in candidates:
            try:
                resolved = candidate.resolve(strict=False)
            except FileNotFoundError:
                resolved = candidate.absolute()
            if resolved.exists():
                return resolved

        try:
            return candidates[0].resolve(strict=False)
        except (FileNotFoundError, IndexError):
            return raw_path

    def handle_entry(path: Path) -> None:
        if path.is_dir():
            for pdf in sorted(path.rglob("*.pdf")):
                add_pdf(pdf)
            return

        if path.is_file():
            suffix = path.suffix.lower()
            if suffix == ".pdf":
                add_pdf(path)
                return
            if suffix == ".txt":
                try:
                    lines = path.read_text(encoding="utf-8").splitlines()
                except OSError as exc:
                    logger.warning("Failed to read list file {}: {}", path, exc)
                    return
                for line in lines:
                    stripped = line.strip()
                    if not stripped or stripped.startswith("#"):
                        continue
                    candidate = resolve_candidate(stripped, path.parent)
                    handle_entry(candidate)
                return

        logger.warning("Skipping path (not found or unsupported type): {}", path)

    for raw in raw_paths:
        candidate = resolve_candidate(raw, None)
        handle_entry(candidate)

    return pdfs


def save_outputs(text: str, meta: dict, output_dir: Path, pdf_path: Path, keep_doc_dict: bool) -> tuple[Path, Path]:
    """Persist extracted text and metadata to disk."""
    output_dir.mkdir(parents=True, exist_ok=True)
    base = pdf_path.stem
    text_path = output_dir / f"{base}.txt"
    meta_path = output_dir / f"{base}.meta.json"

    # Drop the heavy docling document dump unless explicitly requested.
    meta_to_dump = dict(meta)
    if not keep_doc_dict:
        meta_to_dump.pop("docling_doc_dict", None)

    text_path.write_text(text, encoding="utf-8")
    meta_path.write_text(json.dumps(meta_to_dump, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return text_path, meta_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Docling extraction on local PDFs.")
    parser.add_argument("inputs", nargs="+", help="PDF file or directory (recursively scans for *.pdf)")
    parser.add_argument("-o", "--output", default="outputs/docling_demo", help="Directory to store extracted text/metadata")
    parser.add_argument("--limit", type=int, default=0, help="Process at most N PDFs (0 means all)")
    parser.add_argument("--timeout", type=int, default=600, help="Per-document timeout in seconds")
    parser.add_argument("--keep-doc-dict", action="store_true", help="Keep full docling_doc_dict in metadata JSON")
    parser.add_argument(
        "--use-pymupdf-layout",
        action="store_true",
        help="Enable pymupdf_layout acceleration (requires licensed package)",
    )
    parser.add_argument(
        "--pymupdf-layout-license",
        default=None,
        help="License key for pymupdf_layout (falls back to env PYMUPDF_LAYOUT_LICENSE)",
    )
    args = parser.parse_args()

    pdf_paths = collect_pdfs(args.inputs)
    if args.limit > 0:
        pdf_paths = pdf_paths[: args.limit]

    if not pdf_paths:
        logger.error("No PDF files found from inputs: {}", args.inputs)
        return 1

    extractor = DoclingExtractor(
        timeout=args.timeout,
        post_processing_options=DoclingPostProcessingOptions(),
        enable_pymupdf_layout=args.use_pymupdf_layout,
        pymupdf_layout_license=args.pymupdf_layout_license,
    )
    output_dir = Path(args.output)

    for pdf_path in pdf_paths:
        start = time.time()
        try:
            text, meta = extractor.extract(pdf_path.read_bytes(), {"source_path": str(pdf_path)})
            text_path, meta_path = save_outputs(text, meta, output_dir, pdf_path, args.keep_doc_dict)
            logger.info(
                "Parsed {} -> text:{} meta:{} | pages={} | {:.2f}s",
                pdf_path.name,
                text_path.name,
                meta_path.name,
                meta.get("num_pages"),
                time.time() - start,
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed to parse {}: {}", pdf_path, exc)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

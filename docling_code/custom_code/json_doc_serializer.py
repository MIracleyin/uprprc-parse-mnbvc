from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, Iterable, List, Optional

from loguru import logger

from docling_code.custom_code.doc_type import BlockType, ContentBlock


LabelDict = Dict[str, Any]


LABEL_TO_BLOCKTYPE = {
    "page_header": BlockType.HEADER,
    "page_footer": BlockType.FOOTER,
    "page_number": BlockType.PAGE_NUMBER,
    "footnote": BlockType.PAGE_FOOTNOTE,
    "section_header": BlockType.TITLE,
    "title": BlockType.TITLE,
    "text": BlockType.TEXT,
    "paragraph": BlockType.TEXT,
    "document_index": BlockType.TEXT,
    "list_item": BlockType.LIST,
    "table": BlockType.TABLE,
    "caption": BlockType.TABLE_CAPTION,
    "table_caption": BlockType.TABLE_CAPTION,
    "picture": BlockType.IMAGE,
    "chart": BlockType.IMAGE,
    "code": BlockType.CODE,
    "formula": BlockType.EQUATION,
    "reference": BlockType.REF_TEXT,
}


class JsonDocSerializer:
    """Serialize Docling documents into ContentBlock-based JSON structures."""

    def __init__(self, doc: "DoclingDocument") -> None:
        self.doc = doc

    def serialize(self) -> dict[str, Any]:
        """Return a dict containing pages and their blocks."""
        doc_dict = self.doc.export_to_dict()
        page_sizes = self._extract_page_sizes(doc_dict.get("pages", {}))
        per_page_blocks: dict[int, list[dict[str, Any]]] = defaultdict(list)

        collection_names = ("texts", "tables", "pictures")
        for collection in collection_names:
            items = doc_dict.get(collection, [])
            for block in self._blocks_from_items(items, page_sizes):
                per_page_blocks[block["page"]].append(block)

        pages = [
            {"page": page_no, "blocks": blocks}
            for page_no, blocks in sorted(per_page_blocks.items())
        ]
        return {"pages": pages}

    @staticmethod
    def _extract_page_sizes(pages: Dict[str, Any]) -> Dict[int, Dict[str, float]]:
        page_sizes: Dict[int, Dict[str, float]] = {}
        for key, value in pages.items():
            try:
                page_no = int(key)
            except (TypeError, ValueError):
                continue
            size = value.get("size")
            if size:
                page_sizes[page_no] = {
                    "width": max(float(size.get("width", 1.0)), 1.0),
                    "height": max(float(size.get("height", 1.0)), 1.0),
                }
        return page_sizes

    def _blocks_from_items(
        self,
        items: Iterable[LabelDict],
        page_sizes: Dict[int, Dict[str, float]],
    ) -> Iterable[dict[str, Any]]:
        for item in items:
            label = item.get("label", "text")
            block_type = LABEL_TO_BLOCKTYPE.get(label, BlockType.TEXT)
            content = item.get("text") or item.get("orig")
            for prov in item.get("prov", []):
                page_no = self._safe_int(prov.get("page_no"))
                bbox = self._normalize_bbox(prov.get("bbox"), page_sizes.get(page_no))
                if page_no is None or bbox is None:
                    continue
                try:
                    block = ContentBlock(
                        type=block_type,
                        bbox=bbox,
                        page=page_no,
                        content=content,
                    ).to_dict()
                except AssertionError as exc:
                    logger.debug("Skipping block due to validation error: {}", exc)
                    continue
                yield block

    @staticmethod
    def _safe_int(value: Any) -> Optional[int]:
        if value is None:
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _normalize_bbox(
        bbox: Optional[dict[str, Any]],
        size: Optional[dict[str, float]],
    ) -> Optional[List[float]]:
        if not bbox or not size:
            return None

        required = ("l", "r", "t", "b")
        if any(coord not in bbox for coord in required):
            return None

        width = size["width"]
        height = size["height"]
        x1 = max(0.0, min(1.0, float(bbox["l"]) / width))
        x2 = max(0.0, min(1.0, float(bbox["r"]) / width))

        if bbox.get("coord_origin", "").upper() == "BOTTOMLEFT":
            top = 1.0 - float(bbox["t"]) / height
            bottom = 1.0 - float(bbox["b"]) / height
        else:
            top = float(bbox["t"]) / height
            bottom = float(bbox["b"]) / height

        y1 = max(0.0, min(1.0, top))
        y2 = max(0.0, min(1.0, bottom))

        if x1 >= x2 or y1 >= y2:
            return None

        return [x1, y1, x2, y2]


# Avoid circular import at module level
from docling_core.types.doc.document import DoclingDocument  # noqa: E402  (import at end)



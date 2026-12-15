"""
File Name: backfill_sgk_chapters.py
Description: Idempotent backfill of chunks.chuong for SGK textbook chunks from chapter headings found in the text.
Created At: 2026-11-13
Created By: AI Agent
Updated At: 2026-12-15
Updated By: Tam Khang

Usage (from backend/ or inside smartlms_backend):
    python -m app.scripts.backfill_sgk_chapters [--dsn DSN] [--force]

Rules: a page "starts" chapter N when one of its text chunks begins with a heading such as
"CHUONG 1 ...", "Chuong II. ..." or "CHU DE 3 ...". Start pages are resolved in sequence (start(1) = first page with
chapter 1, start(n) = first page after start(n-1) with chapter n), which drops table-of-contents and running-header
noise. Page p gets the latest chapter n with start(n) <= p, stored as "Chuong N: TITLE". Documents with fewer than two
chapter numbers fall back to "Bai N" / "Unit N" headings. Pages before chapter 1 stay NULL. Documents that already
have chuong values are skipped unless --force. Connection comes from --dsn, env SGK_LOAD_DSN or DB_* env vars only.
"""
import argparse
import logging
import re
from collections import Counter
from typing import Dict, List, Optional, Sequence, Tuple

import psycopg2

from app.scripts.load_sgk_rag import default_dsn

logger = logging.getLogger("backfill_sgk_chapters")

# Heading keyword -> display label. Matching is on the first line of a text chunk.
_PRIMARY_RE = re.compile(r"^\W*(CHƯƠNG|Chương|CHỦ ĐỀ|Chủ đề|PHẦN|Phần)\s+([IVXLC]+|\d+)\b[\s.:\-–—]*(.*)$")
_FALLBACK_RE = re.compile(r"^\W*(BÀI|Bài|UNIT|Unit)\s+(\d+)\b[\s.:\-–—]*(.*)$")
_LABELS = {"chương": "Chương", "chủ đề": "Chủ đề", "phần": "Phần", "bài": "Bài", "unit": "Unit"}
_ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
MAX_TITLE_CHARS = 120


def parse_number(token: str) -> Optional[int]:
    """Parse an Arabic or Roman numeral token."""
    if token.isdigit():
        return int(token)
    total, prev = 0, 0
    for ch in reversed(token.upper()):
        value = _ROMAN.get(ch)
        if value is None:
            return None
        total += -value if value < prev else value
        prev = max(prev, value)
    return total or None


def match_heading(first_line: str, pattern: "re.Pattern[str]") -> Optional[Tuple[str, int, str]]:
    """Return (label, number, title) when the line is a chapter heading."""
    m = pattern.match((first_line or "").strip())
    if not m:
        return None
    number = parse_number(m.group(2))
    if number is None or number > 60:
        return None
    return _LABELS[m.group(1).lower()], number, m.group(3).strip(" .:-–—*#_")[:MAX_TITLE_CHARS]


_STOP_LINE_RE = re.compile(
    r"^\s*(CHƯƠNG|Chương|CHỦ ĐỀ|Chủ đề|PHẦN|Phần|BÀI|Bài|UNIT|Unit|MỤC TIÊU|Mục tiêu|YÊU CẦU CẦN ĐẠT|Yêu cầu cần đạt|SAU BÀI NÀY|KHỞI ĐỘNG|Nội dung|HĐ\d|[\[\-\•\*]|\d+\.)\b"
)
_BARE_KEYWORD_RE = re.compile(r"^\W*(CHƯƠNG|Chương|CHỦ ĐỀ|Chủ đề|PHẦN|Phần|BÀI|Bài|UNIT|Unit)\W*$")
_BARE_NUM_RE = re.compile(r"^([IVXLC]+|\d+)[.:\-–—]*$")
_TOC_TRAILING_PAGE_RE = re.compile(r"[\s.·…_]+(\d{1,3})\s*$")
_NOISE_SUFFIX_RE = re.compile(
    r"(?:\bPages?\s+\d+.*|\bp\.\s*\d+.*|\s+\d{1,3}\s+(?:Chương|Chủ đề|Bài|Unit)\b.*"
    r"|\b(?:Sau khi học xong|Học xong bài này|MỤC TIÊU|Mục tiêu|YÊU CẦU CẦN ĐẠT|Yêu cầu cần đạt)\b.*)",
    re.IGNORECASE,
)


def _clean_title(raw: str) -> str:
    """Collapse whitespace and strip TOC page ranges, embedded next headings, and body intro noise."""
    cleaned = re.sub(r"\s+", " ", (raw or "")).strip()
    cleaned = _NOISE_SUFFIX_RE.sub("", cleaned).strip()
    cleaned = _TOC_TRAILING_PAGE_RE.sub("", cleaned)
    cleaned = cleaned.strip(" .:-–—*#_·…")
    return cleaned[:MAX_TITLE_CHARS]


def _normalize_chunk_lines(content: str, max_lines: Optional[int] = 12) -> List[str]:
    """Return lines of a chunk with split 'KEYWORD\\nNUM' pairs merged into one line."""
    all_lines = (content or "").splitlines()
    if max_lines is not None:
        all_lines = all_lines[:max_lines]
    raw_lines = [ln.strip() for ln in all_lines]
    merged: List[str] = []
    i = 0
    while i < len(raw_lines):
        ln = raw_lines[i]
        if ln and _BARE_KEYWORD_RE.match(ln):
            # Look ahead past at most one blank line for a bare chapter/lesson number
            j = i + 1
            while j < len(raw_lines) and not raw_lines[j] and j <= i + 2:
                j += 1
            if j < len(raw_lines) and _BARE_NUM_RE.match(raw_lines[j]):
                merged.append(f"{ln} {raw_lines[j]}")
                i = j + 1
                continue
        merged.append(ln)
        i += 1
    return merged


def extract_headings_from_chunk(content: str, pattern: "re.Pattern[str]",
                                scan_all_lines: bool = False) -> List[Tuple[str, int, str]]:
    """Extract matching heading(s) from a chunk, joining wrapped title lines."""
    lines = _normalize_chunk_lines(content, max_lines=None if scan_all_lines else 12)
    hits: List[Tuple[str, int, str]] = []
    non_empty_seen = 0
    for idx, line in enumerate(lines):
        if not line:
            continue
        non_empty_seen += 1
        if not scan_all_lines and non_empty_seen > 4:
            break
        hit = match_heading(line, pattern)
        if not hit:
            continue
        label, number, title = hit
        if not title:
            parts: List[str] = []
            for cont_idx in range(idx + 1, min(idx + 5, len(lines))):
                nxt = lines[cont_idx]
                if not nxt:
                    if parts:
                        break
                    continue
                if _STOP_LINE_RE.match(nxt) or _BARE_KEYWORD_RE.match(nxt):
                    break
                # Stop if line looks like regular body prose sentence
                if (nxt.endswith(".") or nxt.endswith("?")) and not nxt.isupper():
                    if parts:
                        break
                    # Single sentence prose right under heading is not a title
                    if len(nxt) > 65:
                        break
                parts.append(nxt)
                if len(" ".join(parts)) >= MAX_TITLE_CHARS:
                    break
            title = _clean_title(" ".join(parts))
        else:
            title = _clean_title(title)
        hits.append((label, number, title))
    return hits


def extract_toc_titles(page_chunks: Dict[int, List[str]], pattern: "re.Pattern[str]") -> Dict[Tuple[str, int], str]:
    """Extract canonical (label, number) -> title map from table-of-contents pages (pages 1-8)."""
    toc_titles: Dict[Tuple[str, int], str] = {}
    for page in sorted(p for p in page_chunks if p <= 8):
        for chunk_text in page_chunks[page]:
            for label, number, title in extract_headings_from_chunk(chunk_text, pattern, scan_all_lines=True):
                if title and len(title) >= 3:
                    prev = toc_titles.get((label, number), "")
                    if len(title) > len(prev):
                        toc_titles[(label, number)] = title
    return toc_titles


def _resolve_starts(page_chunks: Dict[int, List[str]], pattern: "re.Pattern[str]",
                    toc_titles: Optional[Dict[Tuple[str, int], str]] = None) -> Tuple[Optional[str], List[Tuple[int, int, str]]]:
    """Resolve dominant label and sequential (start_page, number, title) list."""
    found: Dict[int, List[Tuple[str, int, str]]] = {}
    for page, chunks in page_chunks.items():
        for chunk_text in chunks:
            for hit in extract_headings_from_chunk(chunk_text, pattern, scan_all_lines=False):
                found.setdefault(page, []).append(hit)
    if not found:
        return None, []
    # Use the dominant keyword (e.g. "Chương" or "Chủ đề") so stray headings cannot derail the sequence.
    label = Counter(h[0] for hits in found.values() for h in hits).most_common(1)[0][0]
    numbers = sorted({h[1] for hits in found.values() for h in hits if h[0] == label})
    if len(numbers) < 2:
        return None, []

    # Identify TOC pages (pages <= 8 containing MỤC LỤC/CONTENTS or listing >= 2 distinct heading numbers)
    toc_pages = set()
    for p, chunks in page_chunks.items():
        if p > 8:
            continue
        joined = "\n".join(chunks)
        if re.search(r"\b(MỤC LỤC|Mục lục|CONTENTS|Book Map)\b", joined):
            toc_pages.add(p)
        elif len({h[1] for h in found.get(p, []) if h[0] == label}) >= 2:
            toc_pages.add(p)

    starts: List[Tuple[int, int, str]] = []  # (page, number, title)
    last_page = -1
    expected = numbers[0]
    for n in numbers:
        if n < expected:
            continue
        if n == numbers[0]:
            candidates = sorted(p for p, hits in found.items() if p not in toc_pages and any(h[0] == label and h[1] == n for h in hits))
            if not candidates:
                candidates = sorted(p for p, hits in found.items() if any(h[0] == label and h[1] == n for h in hits))
        else:
            candidates = sorted(p for p, hits in found.items() if p > last_page and p not in toc_pages and any(h[0] == label and h[1] == n for h in hits))
        if not candidates:
            continue
        page = candidates[0]
        matching_hits = [h[2] for h in found[page] if h[0] == label and h[1] == n]
        body_title = next((t for t in matching_hits if t), "")
        toc_title = (toc_titles or {}).get((label, n), "")
        # Prefer TOC title when body title is empty or clearly truncated/noisy
        title = body_title if (body_title and len(body_title) >= len(toc_title) * 0.7) else (toc_title or body_title)
        starts.append((page, n, title))
        last_page = page
    if len(starts) < 2:
        return None, []
    return label, starts


def _resolve(page_chunks: Dict[int, List[str]], pattern: "re.Pattern[str]") -> Dict[int, str]:
    """Map page -> heading label using sequential start pages; {} when fewer than two numbers exist."""
    toc_titles = extract_toc_titles(page_chunks, pattern)
    label, starts = _resolve_starts(page_chunks, pattern, toc_titles=toc_titles)
    if not label or not starts:
        return {}
    out: Dict[int, str] = {}
    for page in sorted(page_chunks):
        current = None
        for start_page, n, title in starts:
            if start_page <= page:
                current = (n, title)
        if current:
            out[page] = f"{label} {current[0]}: {current[1]}" if current[1] else f"{label} {current[0]}"
    return out


def compute_page_chapters(page_lines: Dict[int, Sequence[str]]) -> Dict[int, str]:
    """Compute page -> chuong for one document from the top lines of its text chunks per page."""
    lines = {p: list(v) for p, v in page_lines.items()}
    return _resolve(lines, _PRIMARY_RE) or _resolve(lines, _FALLBACK_RE)


def compute_page_chapters_and_lessons(page_lines: Dict[int, Sequence[str]]) -> Tuple[Dict[int, str], Dict[int, str]]:
    """Compute (page -> chuong, page -> bai) with lesson reset at every chapter boundary."""
    lines = {p: list(v) for p, v in page_lines.items()}
    prim_toc = extract_toc_titles(lines, _PRIMARY_RE)
    prim_label, prim_starts = _resolve_starts(lines, _PRIMARY_RE, toc_titles=prim_toc)

    if not prim_label or not prim_starts:
        # Book has no primary chapters (e.g. Ngữ văn / Tiếng Anh): fall back to Bài/Unit for chuong
        return _resolve(lines, _FALLBACK_RE), {}

    lesson_toc = extract_toc_titles(lines, _FALLBACK_RE)
    lesson_label, lesson_starts = _resolve_starts(lines, _FALLBACK_RE, toc_titles=lesson_toc)

    chapters_out: Dict[int, str] = {}
    lessons_out: Dict[int, str] = {}

    for page in sorted(lines):
        cur_chap = None
        for start_page, n, title in prim_starts:
            if start_page <= page:
                cur_chap = (start_page, n, title)
        if not cur_chap:
            continue
        chap_start_page, chap_num, chap_title = cur_chap
        chapters_out[page] = f"{prim_label} {chap_num}: {chap_title}" if chap_title else f"{prim_label} {chap_num}"

        if lesson_label and lesson_starts:
            cur_lesson = None
            for l_start, l_num, l_title in lesson_starts:
                # Only assign lessons that start on or after the current chapter's start page (prevents leakage)
                if chap_start_page <= l_start <= page:
                    cur_lesson = (l_num, l_title)
            if cur_lesson:
                l_num, l_title = cur_lesson
                lessons_out[page] = f"{lesson_label} {l_num}: {l_title}" if l_title else f"{lesson_label} {l_num}"

    return chapters_out, lessons_out


def backfill(conn, force: bool = False) -> Dict[str, int]:
    """Backfill chuong and bai for every sgk_docs document; returns {doc_id: chunks updated}."""
    result: Dict[str, int] = {}
    with conn.cursor() as cur:
        cur.execute("SELECT doc_id FROM sgk_docs ORDER BY doc_id")
        doc_ids = [r[0] for r in cur.fetchall()]
    for doc_id in doc_ids:
        with conn.cursor() as cur:
            if not force:
                cur.execute("SELECT 1 FROM chunks WHERE doc_id = %s AND chuong IS NOT NULL LIMIT 1", (doc_id,))
                if cur.fetchone():
                    result[doc_id] = 0
                    continue
            cur.execute(
                "SELECT page, CASE WHEN page <= 8 THEN content ELSE left(content, 1200) END FROM chunks "
                "WHERE doc_id = %s AND modality = 'text' AND page IS NOT NULL", (doc_id,))
            page_lines: Dict[int, List[str]] = {}
            for page, head_text in cur.fetchall():
                page_lines.setdefault(page, []).append(head_text or "")
            cur.execute("SELECT DISTINCT page FROM chunks WHERE doc_id = %s AND page IS NOT NULL", (doc_id,))
            for (page,) in cur.fetchall():
                page_lines.setdefault(page, [])
            mapping, lesson_mapping = compute_page_chapters_and_lessons(page_lines)
            updated = 0
            if force:
                cur.execute("UPDATE chunks SET chuong = NULL, bai = NULL WHERE doc_id = %s", (doc_id,))
            for page, chapter in mapping.items():
                lesson = lesson_mapping.get(page)
                cur.execute(
                    "UPDATE chunks SET chuong = %s, bai = COALESCE(bai, %s) "
                    "WHERE doc_id = %s AND page = %s AND chuong IS NULL",
                    (chapter, lesson, doc_id, page),
                )
                updated += cur.rowcount
        conn.commit()
        result[doc_id] = updated
        logger.info("doc %s: %d chapters, %d lessons, %d chunks updated",
                    doc_id, len(set(mapping.values())), len(set(lesson_mapping.values())), updated)
    return result


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dsn", default=None)
    ap.add_argument("--force", action="store_true", help="recompute even for documents that already have chuong")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    conn = psycopg2.connect(args.dsn or default_dsn())
    try:
        backfill(conn, force=args.force)
        with conn.cursor() as cur:
            cur.execute("ANALYZE chunks")
        conn.commit()
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Get plain text out of a book: EPUB, PDF or TXT -> a list of chapters.

A book is untrusted input. Nothing in it is executed, archive paths are never written to disk, and the
size of what is unpacked is capped.
"""

import posixpath
import re
import zipfile
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree

MAX_ENTRY = 20_000_000  # bytes of one unpacked file
BLOCKS = {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "blockquote", "br", "hr", "tr", "section"}
SKIP = {"style", "script", "head", "sup"}
VOID = {"br", "hr", "img", "link", "meta", "input", "wbr", "col", "area", "base", "embed", "source", "track"}

ONES = "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen"
NUMBER = rf"(?:\d+|[ivxlc]+|(?:the\s+)?(?:(?:twenty|thirty|forty|fifty)[- ]?)?(?:{ONES.replace(' ', '|')}|twenty|thirty|forty|fifty|first|second|third|last))"
# "Chapter 3", "CHAPTER III. Down the hole", "Part Two", and when a book has none of these: "IV. THE BLUE CARBUNCLE"
HEADING = re.compile(rf"^(?i:(?:chapter|book|part|adventure|story|act|stave)\s+{NUMBER})\b(?![ ,]+[a-z]).{{0,80}}$")
NUMBERED = re.compile(r"^(?:[IVXL]+|\d{1,2})\.?[ ]+[A-Z][A-Z’', -]{3,60}$")
LIGATURES = str.maketrans({"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl"})


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts, self.skip, self.heading, self.in_heading = [], 0, "", False

    def handle_starttag(self, tag, attrs):
        if tag in SKIP and tag not in VOID:
            self.skip += 1
        if tag in BLOCKS:
            self.parts.append("\n\n")
        if tag in {"h1", "h2", "h3"} and not self.heading.strip():
            self.in_heading = True

    def handle_startendtag(self, tag, attrs):  # <br/> and friends open and close at once
        if tag in BLOCKS:
            self.parts.append("\n\n")

    def handle_endtag(self, tag):
        if tag in SKIP and tag not in VOID:
            self.skip = max(0, self.skip - 1)
        if tag in BLOCKS:
            self.parts.append("\n\n")
        if tag in {"h1", "h2", "h3"}:
            self.in_heading = False

    def handle_data(self, data):
        if self.skip:
            return
        self.parts.append(data)
        if self.in_heading:
            self.heading += data


def tidy(text):
    text = re.sub(r"[ \t\r\f\v\u00a0]*\n[ \t\r\f\v\u00a0]*", "\n", text)
    paragraphs = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n{2,}", text)]
    return "\n\n".join(p for p in paragraphs if p)


def _html(raw):
    parser = _Text()
    parser.feed(raw.decode("utf-8", "replace"))
    return re.sub(r"\s+", " ", parser.heading).strip(), tidy("".join(parser.parts))


def _entry(book, name):
    if book.getinfo(name).file_size > MAX_ENTRY:
        raise ValueError(f"{name} is too large to be a chapter")
    return book.read(name)


def _xml(raw):
    if b"<!ENTITY" in raw:  # entity expansion can blow up memory; no real EPUB needs it here
        raise ValueError("the EPUB declares XML entities; refusing to parse it")
    return ElementTree.fromstring(raw)


def read_epub(path):
    with zipfile.ZipFile(path) as book:
        container = _xml(_entry(book, "META-INF/container.xml"))
        opf_path = next(e.get("full-path") for e in container.iter() if e.tag.endswith("rootfile"))
        opf = _xml(_entry(book, opf_path))
        base, names = posixpath.dirname(opf_path), set(book.namelist())
        items = {e.get("id"): e.get("href") for e in opf.iter() if e.tag.endswith("}item")}
        chapters = []
        for ref in (e.get("idref") for e in opf.iter() if e.tag.endswith("}itemref")):
            name = posixpath.normpath(posixpath.join(base, unquote((items.get(ref) or "").split("#")[0])))
            if name not in names:
                continue
            title, text = _html(_entry(book, name))
            if len(text.split()) >= 30:  # covers, blank pages, title pages
                chapters.append({"title": title or f"Part {len(chapters) + 1}", "text": text})
        return chapters


def _furniture(pages):
    """The lines a page carries around: running heads and page numbers. [[line]] -> the same without them."""
    plain = lambda line: re.sub(r"[\W\d_]+", " ", line).strip().lower()
    edges = Counter(key for page in pages for key in {plain(x) for x in page[:2] + page[-2:]})
    often = max(3, len(pages) // 5)  # a head may change with the chapter, or alternate left and right
    out = []
    for page in pages:
        page = list(page)
        for end in (0, -1):
            for _ in range(2):
                line = page[end] if page else ""
                number = re.fullmatch(r"\W*(?:page\s+)?(?:\d{1,4}|[ivxl]{1,7})\W*(?:of\s+\d+)?\W*", line, re.IGNORECASE)
                if page and (number or plain(line) and edges[plain(line)] >= often and not HEADING.match(line)):
                    page.pop(end)
        out.append(page)
    return out


def _is_title(line):
    """Could this short line, right under "Chapter Two", be the chapter's name?"""
    words = re.findall(r"[^\W\d_][\w'’]*", line)
    main = words[:1] + [w for w in words if len(w) > 3 and w not in {"with", "from", "into", "upon", "over", "that", "than", "under", "after", "before"}]
    return 0 < len(words) <= 12 and not re.search(r"[.!?,;:]\W*(?:\s|$)", line.rstrip("!?")) and all(w[0].isupper() for w in main)


def _bookmarks(reader):
    """[(page, title)] from the PDF's own table of contents, its top level only."""
    try:
        marks = [(reader.get_destination_page_number(m), str(m.title).strip()) for m in reader.outline if not isinstance(m, list)]
    except Exception:  # noqa: BLE001  a broken outline is no reason to refuse the book
        return []
    return [(n, title) for n, title in marks if n is not None and title]


def read_pdf(path):
    from pypdf import PdfReader

    reader = PdfReader(path)
    pages = []
    for page in reader.pages:
        text = (page.extract_text() or "").translate(LIGATURES)
        pages.append([line.strip() for line in text.splitlines() if line.strip()])
    if sum(len(line.split()) for page in pages for line in page) < 30:
        raise ValueError("no text in this PDF: it is probably a scan, run OCR on it first")
    same = lambda x: re.sub(r"\W+", "", x).lower()
    lines, starts = [], {}  # starts: line number -> the title of the chapter that begins there
    marks = _bookmarks(reader)
    for n, page in enumerate(_furniture(pages)):
        for title in [t for at, t in marks if at == n]:
            here = next((i for i, line in enumerate(page) if same(line) and same(title).startswith(same(line)) or same(line).startswith(same(title))), 0)
            starts[len(lines) + here] = title
        lines += page
    if len(starts) < 2:
        starts = {i: None for i, line in enumerate(lines) if HEADING.match(line)}
    if len(starts) < 2:
        starts = {i: None for i, line in enumerate(lines) if NUMBERED.match(line)}
    if len(starts) < 2:
        return [{"title": "Full text", "text": _flow(lines)}]
    at = [*sorted(starts), len(lines)]
    chapters = []
    for a, b in zip(at, at[1:]):
        title, first = starts[a], a
        if title:  # the heading is printed on the page too: do not read it out
            while first < b and same(lines[first]) and same(lines[first]) in same(title):
                first += 1
        else:
            title, first = lines[a], a + 1
            while first < min(b, a + 3) and _is_title(lines[first]):
                title, first = f"{title} {lines[first]}", first + 1
        chapters.append({"title": title, "text": _flow(lines[first:b])})
    return [c for c in chapters if len(c["text"].split()) >= 30]  # drops the table of contents


def _flow(lines):
    """Printed lines back to paragraphs. A line that ends a sentence ends the paragraph, which is close enough."""
    text = "\n".join(lines)
    text = re.sub(r"(\w)[-\u00ad]\n(?=[a-z])", r"\1", text).replace("\u00ad", "")  # words hyphenated across lines
    text = re.sub(r"(?<![.!?:\"”’])\n(?=\S)", " ", text)  # lines wrapped inside a paragraph
    return tidy(text.replace("\n", "\n\n"))


def split_text(text):
    """Split on chapter headings when there are any, else return one chapter."""
    marks = list(re.finditer(HEADING.pattern, text, re.MULTILINE))
    if len(marks) < 2:
        marks = list(re.finditer(NUMBERED.pattern, text, re.MULTILINE))
    if len(marks) < 2:
        return [{"title": "Full text", "text": tidy(text)}]
    ends = [m.start() for m in marks[1:]] + [len(text)]
    chapters = [{"title": m.group(0).strip(), "text": tidy(text[m.end():end])} for m, end in zip(marks, ends)]
    return [c for c in chapters if len(c["text"].split()) >= 30]  # drops the table of contents


def read_book(path):
    kind = Path(path).suffix.lower()
    if kind == ".epub":
        return read_epub(path)
    if kind == ".pdf":
        return read_pdf(path)
    if kind in {".txt", ".md"}:
        return split_text(Path(path).read_text(encoding="utf-8"))
    raise ValueError(f"cannot read {kind or 'this file'}: use an .epub, .pdf or .txt")

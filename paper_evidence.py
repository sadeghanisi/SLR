"""Locate evidence without changing source text or silently guessing missing data."""

import re


def _layout_text(text):
    """Collapse layout whitespace and paired Markdown emphasis, mapping back to source."""
    chars, indices = [], []
    # Ignore balanced emphasis only. Preserve numbers, case, punctuation and symbols.
    markers = set()
    for match in re.finditer(r"(?<!\w)(\*\*|__|_|\*)(?=\S)(.{1,240}?)(?<=\S)\1(?!\w)", text):
        markers.update(range(match.start(), match.start(2)))
        markers.update(range(match.end(2), match.end()))
    for i, ch in enumerate(text):
        if i in markers:
            continue
        if ch.isspace():
            if not chars or chars[-1] == " ":
                continue
            ch = " "
        chars.append(ch)
        indices.append(i)
    return "".join(chars).rstrip(), indices


class EvidenceIndex:
    def __init__(self, source):
        self.source = source
        self._layout = None

    def locate(self, quote):
        """Return the actual source span and offset. Reject ambiguous approximate matches."""
        if not isinstance(quote, str) or not quote.strip():
            return None
        quote = quote.strip()
        pos = self.source.find(quote)
        if pos >= 0:
            return quote, pos
        if self._layout is None:
            self._layout = _layout_text(self.source)
        text, offsets = self._layout
        needle, _ = _layout_text(quote)
        pos = text.find(needle)
        if not needle or pos < 0 or text.find(needle, pos + 1) != -1:
            return None
        start, end = offsets[pos], offsets[pos + len(needle) - 1] + 1
        return self.source[start:end], start


UNVERIFIED = "Source excerpt could not be verified. Review the decision against the paper."


def screening_evidence(data, key, source, criteria):
    """Only publish source-backed excerpts, never an unchecked model paraphrase."""
    quote = data.get("evidence") or data.get(key)
    if not isinstance(quote, str) or len(quote) > 600:
        return UNVERIFIED
    located = EvidenceIndex(source).locate(quote)
    if not located:
        return UNVERIFIED
    criterion = data.get("criterion")
    if isinstance(criterion, str) and 0 < len(criterion.strip()) <= 250 and criterion in criteria:
        return f"Criterion: {criterion}\nSource: {located[0]}"
    return located[0]


def ordered_byline(page, markdown):
    """Use geometric row order for the title and byline only, preserving the body columns."""
    heading = re.search(r"(?im)^[ \t#*_]*abstract\b", markdown[:5000])
    if not heading:
        return markdown
    lines = []
    for block in page.get_text("dict", flags=0)["blocks"]:
        for line in block.get("lines", []):
            if line["dir"][0] < .98:  # e.g. rotated preprint identifiers
                continue
            text = "".join(span["text"] for span in line["spans"]).strip()
            if text:
                lines.append((line["bbox"][1], line["bbox"][0], text))
    cutoff = min((y for y, _, text in lines if re.match(r"^abstract\b", text, re.I)), default=None)
    if cutoff is None:
        return markdown
    rows = []
    for y, x, text in sorted(lines):
        if y >= cutoff - 2:
            break
        if not rows or y - rows[-1][0][0] > 3:
            rows.append([])
        rows[-1].append((y, x, text))
    if not any(len(row) > 1 for row in rows):
        return markdown
    front = "\n".join("    ".join(item[2] for item in sorted(row, key=lambda t: t[1]))
                      for row in rows)
    # If the converter put unrelated material before the abstract, don't discard it.
    before = markdown[:heading.start()]
    tokens = set(re.findall(r"\w{3,}", before.casefold()))
    if not front or not tokens or len(tokens.intersection(re.findall(r"\w{3,}", front.casefold()))) < len(tokens) * .85:
        return markdown
    return front + "\n\n" + markdown[heading.start():]


def _name_parts(value):
    return re.findall(r"[^\W\d_]+", value.casefold())


def _check_first_author(authors, value, quote):
    # Compare the family name only when the linked citation explicitly delimits it.
    first = authors.split(";")[0]
    if "," not in first:
        return True
    family = _name_parts(first.split(",", 1)[0])
    return bool(family) and all(part in _name_parts(value) and part in _name_parts(quote)
                                for part in family)


def verify_fields(names, data, chunk, authors=""):
    """Keep independently verified fields and return review reasons for the rest."""
    index = EvidenceIndex(chunk)
    values, issues = {}, {}
    for name in names:
        key = name.lower().replace(" ", "_").replace("-", "_")
        answer, quote = data.get(key), data.get(key + "_quote")
        if not all(isinstance(s, str) and s.strip() for s in (answer, quote)):
            issues[name] = "missing answer or evidence"
            continue
        answer, quote = answer.strip(), quote.strip()
        offset = None
        if answer.casefold() == "not reported" or quote.casefold() == "not reported":
            if answer.casefold() != quote.casefold():
                issues[name] = "inconsistent missing-value markers"
                continue
            answer = quote = "Not reported"
        else:
            located = index.locate(quote)
            if not located:
                issues[name] = "source excerpt not verified"
                continue
            quote, offset = located
            if key in {"first_author", "first_author_surname", "first_author_last_name"}:
                if not _check_first_author(authors, answer, quote):
                    issues[name] = "first author conflicts with linked citation"
                    continue
            if re.fullmatch(r"[+-]?\d+(?:\.\d+)?%?", answer):
                number = re.escape(answer.rstrip("%"))
                if not re.search(rf"(?<![\d.]){number}(?!\d|\.\d)", quote):
                    issues[name] = "numeric answer absent from excerpt"
                    continue
        values[name] = answer
        values[name + "_quote"] = quote
        values[name + "_offset"] = offset
    return values, issues

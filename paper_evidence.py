"""Locate evidence without changing source text or silently guessing missing data."""

from bisect import bisect_right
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
        if pos >= 0 and self.source.find(quote, pos + 1) >= 0:
            return None
        if self._layout is None:
            self._layout = _layout_text(self.source)
        text, offsets = self._layout
        needle, _ = _layout_text(quote)
        pos = text.find(needle)
        if not needle or (pos >= 0 and text.find(needle, pos + 1) >= 0):
            return None
        # A quote can start or end inside a Markdown emphasis span. Keep its
        # exact punctuation even if the balanced-markup view has no match.
        exact = self.source.find(quote)
        if exact >= 0:
            if pos >= 0 and (offsets[pos] > exact + len(quote) - 1
                             or offsets[pos + len(needle) - 1] < exact):
                return None
            return quote, exact
        if pos < 0:
            text, offsets = self._join_split_words(text, offsets)
            pos = text.find(needle)
            if pos < 0 or text.find(needle, pos + 1) >= 0:
                return None
        start, end = offsets[pos], offsets[pos + len(needle) - 1] + 1
        return self.source[start:end], start

    def _join_split_words(self, text, offsets):
        # Allow a PDF line-end hyphen inside a word only, never a numeric sign.
        skip = set()
        for match in re.finditer(r"(?<=[^\W\d_])- (?=[^\W\d_])", text):
            if "\n" in self.source[offsets[match.start()]:offsets[match.end()]]:
                skip.update(range(match.start(), match.end()))
        if not skip:
            return text, offsets
        return ("".join(c for i,c in enumerate(text) if i not in skip),
                [p for i,p in enumerate(offsets) if i not in skip])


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


def text_windows(text, limit, *, prefer_sections=True, sections=()):
    """Yield overlapping, bounded, contiguous windows without dropping or reordering text."""
    if limit < 1:
        raise ValueError("The text limit must be positive")
    start = 0
    overlap = min(1200, limit // 8)
    while True:
        end = min(len(text), start + limit)
        if end < len(text) and prefer_sections:
            floor = start + limit * 3 // 4
            boundary = text.rfind("\n\n", floor, end)
            for match in re.finditer(r"(?im)^#*\s*([a-z]+)\b", text[floor:end]):
                if match[1].lower() in sections:
                    boundary = floor + match.start()
            if boundary > start + overlap:
                end = boundary
        yield start, text[start:end]
        if end == len(text):
            break
        start = end - overlap


def source_details(text, offset, quote, page_starts=(), first_page=1):
    """Locations are relative to the original converted document, never a rearranged excerpt."""
    if offset is None or text[offset:offset + len(quote)] != quote:
        return {}
    start = bisect_right(page_starts, offset)
    end = bisect_right(page_starts, offset + len(quote) - 1)
    page = ""
    if start:
        page = str(start + first_page - 1)
        if end != start:
            page += "-" + str(end + first_page - 1)
    heading = ""
    for m in re.finditer(r"(?im)^(?:#{1,6}[ \t]+[^\n]{1,140}|(?:\d+\.?[ \t]+)?"
                         r"(?:abstract|introduction|methods|results|discussion|conclusions?)\b[^\n]{0,60})$",
                         text[:offset]):
        heading = m[0].lstrip("# ")
    return {"page": page, "section": heading,
            "context": text[max(0, offset-100):offset + len(quote) + 100]}


_NUMBER = re.compile(r"(?<![\w.])([+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?)(?!\d|\.\d)")
_NEGATION = re.compile(r"\b(?:not|never|none|no|neither|without|unable|failed to|didn't|wasn't)\b", re.I)
_COUNT = re.compile(r"(?:sample_size|population|participants|count|number_of_.*|n)$")


def _plain(value):
    return _layout_text(value)[0].replace("−", "-").replace("–", "-").replace("％", "%")


def _numeric_support(key, answer, quote):
    """A positive digit inside a negative value, unit or decimal is not a numeric match."""
    value, source = _plain(answer), _plain(quote)
    # Ranges and compound measurements require the full literal expression.
    parts = list(_NUMBER.finditer(value))
    if not parts:
        return True
    if len(parts) > 1 or parts[0].start():
        return bool(re.search(r"(?<![\w.+-])" + re.escape(value) + r"(?!\w|\.\d)", source))
    target = parts[0]
    unit = value[target.end():].strip()
    for item in _NUMBER.finditer(source):
        if item[1] != target[1]:
            continue
        if not target[1].startswith(("-", "+")) and re.search(r"[+-]\s*$", source[:item.start()]):
            continue
        following = source[item.end():].lstrip()
        if unit and not re.match(re.escape(unit) + r"(?!\w|/)", following):
            continue
        if _COUNT.fullmatch(key) and re.match(r"%|(?:percent|mg|g|kg|ml|years?|months?)\b", following, re.I):
            continue
        return True
    return False


def needs_review(answer, quote):
    """Ask for a second reading for missing, inferred or context-dependent values."""
    if answer.casefold() in {"not reported", "yes", "no", "true", "false"}:
        return True
    if answer == quote:
        return False
    # A single literal count backed by an unambiguous short excerpt.
    return not (answer.isdigit() and len(list(_NUMBER.finditer(_plain(quote)))) == 1
                and len(quote) <= 100 and not _NEGATION.search(quote))


def _explicit_value(key, text):
    # A labeled value in a line or table is reason to challenge a claim of absence.
    label = r"[\s_-]+".join(re.escape(w) for w in key.split("_"))
    for match in re.finditer(r"(?im)(?<!\w)" + label + r"\s*[*_]*\s*[:=|]\s*([^|\n]{1,120})", text):
        value = _plain(match[1]).strip(" .:-").casefold()
        if value and value not in {"not reported", "not available", "unknown", "na", "n/a", "nr"}:
            return True
    return False


def verify_fields(names, data, chunk, authors="", *, confirmed=(), index=None):
    """Keep individually supported fields. Inferences and absences require a second reading."""
    supplied = index is not None
    index = index or EvidenceIndex(chunk)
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
            if name not in confirmed:
                issues[name] = "absence requires a second search"
                continue
            if _explicit_value(key, chunk):
                issues[name] = "possible labeled value found, check the source"
                continue
            answer = quote = "Not reported"
        else:
            is_byline = key in {"first_author", "first_author_surname", "first_author_last_name"}
            heading = re.search(r"(?im)^[ \t#*_]*abstract\b", chunk[:5000]) if is_byline else None
            # A name can recur in correspondence and citations. Only the
            # identified byline is relevant to a first-author field.
            located = (EvidenceIndex(chunk[:heading.start()]).locate(quote) if heading and not supplied
                       else index.locate(quote))
            if not located:
                issues[name] = "source excerpt not verified"
                continue
            quote, offset = located
            if is_byline:
                if not _check_first_author(authors, answer, quote):
                    issues[name] = "first author conflicts with linked citation"
                    continue
            if not _numeric_support(key, answer, quote):
                issues[name] = "number, sign or unit conflicts with excerpt"
                continue
            if answer.casefold() in {"yes", "true"} and _NEGATION.search(quote):
                issues[name] = "affirmative answer has negated evidence"
                continue
            if key in {"city", "country", "institution", "journal", "doi", "first_author",
                       "first_author_surname", "first_author_last_name"}:
                if not set(_name_parts(answer)).issubset(_name_parts(quote)):
                    issues[name] = "name does not match the excerpt"
                    continue
            if name not in confirmed and needs_review(answer, quote):
                issues[name] = "interpretation requires a second reading"
                continue
        values[name] = answer
        values[name + "_quote"] = quote
        values[name + "_offset"] = offset
    return values, issues

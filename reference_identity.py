"""Shared, conservative bibliographic matching for the desktop and workspace."""
import re
import unicodedata
from collections import defaultdict
from html import unescape
from difflib import SequenceMatcher

try:
    from thefuzz.fuzz import token_sort_ratio
except ImportError:
    def token_sort_ratio(a, b):
        return 100 * SequenceMatcher(None, sorted(a.split()), sorted(b.split())).ratio()


def normalize_doi(value):
    return re.sub(r"^(?:doi:\s*|(?:https?://)?(?:dx\.)?doi\.org/)+", "",
                  str(value or "").strip().casefold()).strip()


def _words(value):
    return " ".join(re.findall(r"\w+", unescape(value or "").casefold()))


def bib_doi(doi, eprint, archive):
    """Map typed arXiv identifiers to the report DOI. Keep publication DOIs distinct."""
    if doi and doi.strip():
        return doi.strip()
    value = (eprint or "").strip()
    if (archive or "").strip().casefold() != "arxiv" and not value.casefold().startswith("arxiv:"):
        return ""
    match = re.fullmatch(
        r"(?:arxiv:\s*)?(\d{4}\.\d{4,5}|[a-z][a-z0-9.-]*/\d{7})(?:v[1-9]\d*)?",
        value, re.I,
    )
    return "10.48550/arXiv." + match[1] if match else ""


def _authors(value):
    # Normalize "Surname, Given" vs "Given Surname" within each author only.
    names = []
    for author in (value or "").split(";"):
        parts = author.split(",")
        if len(parts) == 2:
            author = parts[1] + " " + parts[0]
        name = _words(author)
        if name:
            names.append(name)
    return tuple(names)


def duplicate_links(records, threshold=90):
    """Map duplicate indices directly to (kept index, method, score).

    Match DOI-bearing rows first. A missing identifier cannot bridge two DOIs.
    Ambiguous matches stay visible for manual assessment.
    """
    if not 0 < float(threshold) <= 100:
        raise ValueError("Duplicate threshold must be in (0, 100].")
    links, doi_rows, kept = {}, {}, []
    keys = [(_words(r.get("title")), normalize_doi(r.get("doi")),
             (_authors(r.get("authors")), _words(r.get("year")), _words(r.get("journal"))))
            for r in records]
    for idx, (_, doi, _) in enumerate(keys):
        if doi in doi_rows:
            links[idx] = (doi_rows[doi], "doi", 100.0)
        elif doi:
            doi_rows[doi] = idx
            kept.append(idx)
    for idx, (title, doi, fields) in enumerate(keys):
        if doi:
            continue
        matches = []
        for other in kept:
            other_title, _, other_fields = keys[other]
            if not title or not other_title:
                continue
            pairs = [(a, b) for a, b in zip(fields, other_fields, strict=True) if a and b]
            if not pairs or any(a != b for a, b in pairs):
                continue
            if min(len(title.split()), len(other_title.split())) < 4:
                if not fields[0] or not other_fields[0] or len(pairs) < 2:
                    continue
            score = token_sort_ratio(title, other_title)
            if score >= float(threshold):
                matches.append((other, "fuzzy", float(score)))
                if len(matches) > 1:
                    break
        if len(matches) == 1:
            links[idx] = matches[0]
        else:
            kept.append(idx)
    return links


def _study_key(value):
    return "".join(c for c in unicodedata.normalize("NFKD", unescape(value or "").casefold())
                   if c.isalnum())


def _is_preprint(record):
    return (normalize_doi(record.get("doi")).startswith(("10.48550/arxiv.", "10.1101/"))
            or _study_key(record.get("journal")) in {"arxiv", "medrxiv", "biorxiv"})


def _first_author(value):
    first = (value or "").split(";")[0].strip()
    if not first:
        return "", ""
    if "," in first:
        surname, given = first.split(",", 1)
    else:
        parts = first.split()
        surname, given = parts[-1], " ".join(parts[:-1])
    return _study_key(surname), _study_key(given)[:1]


def study_pairs(records):
    """Suggest one-to-one version links. Never merge, suppress, or change a screening record."""
    titles = defaultdict(list)
    for record in records:
        key = _study_key(record.get("title"))
        if len(key) >= 7:
            titles[key].append(record)
    for group in titles.values():
        if len(group) != 2:
            continue
        pre, pub = sorted(group, key=_is_preprint, reverse=True)
        if not _is_preprint(pre) or _is_preprint(pub) or not pub.get("journal"):
            continue
        if pre.get("doi") and normalize_doi(pre["doi"]) == normalize_doi(pub.get("doi")):
            continue
        author = _first_author(pre.get("authors"))
        if not all(author) or author != _first_author(pub.get("authors")):
            continue
        try:
            difference = int(pub["year"]) - int(pre["year"])
        except (KeyError, TypeError, ValueError):
            continue
        if -1 <= difference <= 4:
            yield pre["record_id"], pub["record_id"]

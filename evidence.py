"""Build an in-memory posting list for each word in the runbook collection."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
import re


def words(text):
    return set(re.findall(r"\w+", text.casefold()))


@dataclass(frozen=True)
class Passage:
    source: str
    line: int
    digest: str
    title: str
    heading: str
    quote: str


def passages(path):
    raw = path.read_bytes()
    digest = sha256(raw).hexdigest()
    lines = raw.decode("utf-8").splitlines()
    if len(lines) < 3 or not lines[0].startswith("# ") or not lines[0][2:].strip():
        raise ValueError(f"{path.name} needs a title and at least one section")
    title = lines[0][2:].strip()
    for i in range(1, len(lines), 2):
        heading = lines[i]
        if (not heading.startswith("## ") or not heading[3:].strip()
                or i + 1 >= len(lines) or not lines[i + 1].strip()
                or lines[i + 1].startswith("#")):
            raise ValueError(f"{path.name} line {i + 1} needs a heading and one evidence line")
        yield Passage(path.name, i + 2, digest, title, heading[3:].strip(), lines[i + 1])


class Index:
    def __init__(self, folder):
        self.entries = []
        self.postings = defaultdict(list)
        for path in sorted(folder.iterdir()):
            if path.suffix != ".md" or path.is_symlink() or not path.is_file():
                continue
            for entry in passages(path):
                number = len(self.entries)
                self.entries.append(entry)
                for term in words(f"{entry.title} {entry.heading} {entry.quote}"):
                    self.postings[term].append(number)
        if not self.entries:
            raise ValueError("no runbooks found")

    def search(self, query, limit):
        terms = words(query)
        counts = Counter(number for term in terms for number in self.postings.get(term, ()))
        ranked = sorted(counts, key=lambda n: (-counts[n], n))
        hits = []
        for number in ranked[:limit]:
            entry = self.entries[number]
            hits.append({**vars(entry), "score": counts[number]})
        return {"terms": sorted(terms), "total": len(ranked), "hits": hits}

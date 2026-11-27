"""Retriever for the PawPal+ care planner (offline TF-IDF over knowledge/*.md).

Each `## Heading` in a knowledge file is one chunk. A chunk has simple
`key: value` metadata lines (species, age, category, frequency, duration_min)
followed by free-text body.
"""
from __future__ import annotations

import logging
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

KNOWLEDGE_DIR = Path(__file__).parent / "knowledge"
META_KEYS = {"species", "age", "category", "frequency", "duration_min"}
STOPWORDS = {"a", "an", "and", "the", "of", "to", "for", "is", "are", "in", "on",
             "or", "with", "my", "me", "set", "up", "it", "your", "as", "be"}
# Words that describe "make me a plan" but say nothing about the topic. A query made only
# of these is a broad request, so every chunk for the pet's species/age is a candidate.
GENERIC = {"routine", "schedule", "plan", "care", "weekly", "daily", "monthly", "yearly",
           "everything", "all", "need", "needs", "help", "create", "make", "build", "pet"}


@dataclass
class Chunk:
    source: str  # file name, used for citations
    title: str
    species: str = "any"
    age: str = "any"
    category: str = ""
    frequency: str = "once"
    duration_min: int = 15
    text: str = ""


@dataclass
class Result:
    chunk: Chunk
    score: float  # 0..1, used as the confidence score


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z]+", text.lower())
    words = [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in words]
    return [w for w in words if w not in STOPWORDS and len(w) > 1]


def load_chunks(directory: Path = KNOWLEDGE_DIR) -> list[Chunk]:
    """Parse every knowledge/*.md file into chunks. Malformed chunks are skipped and logged."""
    chunks: list[Chunk] = []
    for path in sorted(Path(directory).glob("*.md")):
        for block in re.split(r"^## ", path.read_text(encoding="utf-8"), flags=re.M)[1:]:
            title, _, rest = block.partition("\n")
            meta: dict[str, str] = {}
            body: list[str] = []
            for line in rest.splitlines():
                key, sep, value = line.partition(":")
                if sep and key.strip() in META_KEYS and not body:
                    meta[key.strip()] = value.strip()
                else:
                    body.append(line)
            try:
                chunks.append(Chunk(
                    source=path.name, title=title.strip(),
                    species=meta.get("species", "any"), age=meta.get("age", "any"),
                    category=meta.get("category", ""), frequency=meta.get("frequency", "once"),
                    duration_min=int(meta.get("duration_min", 15)),
                    text=" ".join(body).strip()))
            except ValueError:
                logger.warning("Skipping malformed chunk %r in %s", title.strip(), path.name)
    logger.info("Loaded %d chunks from %s", len(chunks), directory)
    return chunks


class Retriever:
    def __init__(self, chunks: list[Chunk] | None = None):
        self.chunks = chunks if chunks is not None else load_chunks()
        self._docs = [Counter(tokenize(f"{c.title} {c.category} {c.text}")) for c in self.chunks]
        n = len(self._docs)
        df = Counter(t for d in self._docs for t in d)
        self._idf = {t: math.log((1 + n) / (1 + f)) + 1 for t, f in df.items()}

    def _vector(self, counts: Counter) -> dict[str, float]:
        return {t: c * self._idf.get(t, 0.0) for t, c in counts.items()}

    @staticmethod
    def _cosine(a: dict[str, float], b: dict[str, float]) -> float:
        dot = sum(v * b.get(t, 0.0) for t, v in a.items())
        norm = math.sqrt(sum(v * v for v in a.values())) * math.sqrt(sum(v * v for v in b.values()))
        return dot / norm if norm else 0.0

    def search(self, query: str, species: str = "any", age: str = "any", k: int = 5) -> list[Result]:
        """Return up to k chunks ranked by score. Chunks for a different species/age are excluded,
        and so are chunks sharing no words with a topical query.

        score = 0.6 * text similarity + 0.2 * exact species match + 0.2 * exact age match
        """
        species, age = species.lower(), age.lower()
        tokens = tokenize(query)
        broad = all(t in GENERIC for t in tokens)  # no topic words: rank on metadata only
        q = self._vector(Counter(tokens))
        results: list[Result] = []
        for chunk, doc in zip(self.chunks, self._docs):
            if chunk.species not in ("any", species) or chunk.age not in ("any", age):
                continue
            sim = self._cosine(q, self._vector(doc))
            if sim == 0 and not broad:
                continue  # topic words given, but this chunk shares none of them
            score = (0.6 * sim
                     + 0.2 * (chunk.species == species)
                     + 0.2 * (chunk.age == age))
            results.append(Result(chunk, round(score, 3)))
        results.sort(key=lambda r: r.score, reverse=True)
        logger.info("Query %r (%s/%s) -> %d results", query, species, age, len(results))
        return results[:k]

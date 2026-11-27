import pytest

from pawpal_system import Frequency
from retriever import Retriever, load_chunks


@pytest.fixture(scope="module")
def retriever():
    return Retriever()


def test_knowledge_base_loads_with_valid_metadata():
    chunks = load_chunks()
    assert len(chunks) > 0
    for c in chunks:
        assert c.title and c.text
        assert c.duration_min > 0
        Frequency(c.frequency)  # raises ValueError on an unknown frequency


def test_results_never_cross_species(retriever):
    for r in retriever.search("play and exercise", species="dog", age="adult", k=50):
        assert r.chunk.species in ("dog", "any")
    for r in retriever.search("play and exercise", species="cat", age="adult", k=50):
        assert r.chunk.species in ("cat", "any")


def test_results_never_cross_age(retriever):
    for r in retriever.search("walk", species="dog", age="adult", k=50):
        assert r.chunk.age in ("adult", "any")


def test_topical_query_ranks_matching_chunk_first(retriever):
    top = retriever.search("walk", species="dog", age="adult")[0]
    assert top.chunk.category == "walk"


def test_scores_are_between_zero_and_one(retriever):
    for r in retriever.search("feeding schedule", species="cat", age="kitten", k=50):
        assert 0.0 <= r.score <= 1.0


def test_nonsense_query_returns_nothing(retriever):
    assert retriever.search("quantum physics", species="dog", age="adult") == []


def test_unknown_species_only_gets_generic_chunks(retriever):
    for r in retriever.search("water", species="axolotl", age="adult", k=50):
        assert r.chunk.species == "any"


def test_malformed_chunk_is_skipped_not_fatal(tmp_path):
    (tmp_path / "bad.md").write_text(
        "# Test\n\n## Good\nspecies: dog\nduration_min: 10\nA fine chunk.\n\n"
        "## Bad\nspecies: dog\nduration_min: abc\nBroken duration.\n",
        encoding="utf-8")
    chunks = load_chunks(tmp_path)
    assert [c.title for c in chunks] == ["Good"]

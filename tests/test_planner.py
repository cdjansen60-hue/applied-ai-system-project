from datetime import date, time

import pytest

from pawpal_system import Frequency, Pet, Priority
from planner import MIN_CONFIDENCE, age_bucket, plan
from retriever import Retriever

START = date(2026, 11, 2)


@pytest.fixture(scope="module")
def retriever():
    return Retriever()


@pytest.fixture
def mochi():
    return Pet("Mochi", "dog", 3)


@pytest.mark.parametrize("request_text", [
    "what dosage of ibuprofen can I give",
    "my dog has symptoms of being sick",
    "diagnose my dog",
    "he ate poison",
])
def test_medical_requests_are_refused(request_text, mochi, retriever):
    result = plan(request_text, mochi, retriever, START)
    assert result.status == "refused"
    assert result.proposals == []
    assert "veterinarian" in result.message


@pytest.mark.parametrize("request_text", ["quantum physics", "is my dog's limp serious", "wlak my dog"])
def test_requests_without_a_care_topic_are_out_of_scope(request_text, mochi, retriever):
    result = plan(request_text, mochi, retriever, START)
    assert result.status == "out_of_scope"
    assert result.proposals == []


def test_alias_words_are_understood(mochi, retriever):
    result = plan("meds", mochi, retriever, START)
    assert {p.task.category for p in result.proposals} == {"medication"}


@pytest.mark.parametrize("request_text", ["", "   "])
def test_unmatched_or_empty_requests_are_low_confidence(request_text, mochi, retriever):
    result = plan(request_text, mochi, retriever, START)
    assert result.status == "low_confidence"
    assert result.proposals == []


def test_valid_request_yields_cited_confident_tasks(mochi, retriever):
    result = plan("daily walks and feeding", mochi, retriever, START)
    assert result.status == "ok"
    assert {p.task.category for p in result.proposals} == {"walk", "feeding"}
    for p in result.proposals:
        assert p.confidence >= MIN_CONFIDENCE
        assert "->" in p.source and p.reason
        assert p.task.due_date == START and p.task.duration_minutes > 0


def test_category_words_restrict_results(mochi, retriever):
    result = plan("feeding", mochi, retriever, START)
    assert {p.task.category for p in result.proposals} == {"feeding"}


def test_proposals_use_pet_age_bucket(retriever):
    puppy = plan("feeding", Pet("Rex", "dog", 0), retriever, START)
    assert [p.task.description for p in puppy.proposals] == ["Puppy feeding schedule"]


def test_proposal_fields_come_from_the_knowledge_base(retriever):
    result = plan("vet checkup", Pet("Rex", "dog", 3), retriever, START)
    vet = next(p.task for p in result.proposals if p.task.category == "vet")
    assert vet.frequency == Frequency.YEARLY
    assert vet.priority == Priority.HIGH
    assert vet.start_time == time(10, 0)


def test_planning_does_not_modify_the_schedule(mochi, retriever):
    plan("daily walks and feeding", mochi, retriever, START)
    assert mochi.tasks == []


def test_already_scheduled_tasks_are_not_proposed_again(mochi, retriever):
    first = plan("daily walks and feeding", mochi, retriever, START)
    for p in first.proposals:
        mochi.add_task(p.task)
    second = plan("daily walks and feeding", mochi, retriever, START)
    assert second.proposals == []
    assert second.status == "ok"


@pytest.mark.parametrize("species,age,expected", [
    ("dog", 0, "puppy"), ("dog", 1, "adult"), ("dog", 7, "adult"), ("dog", 8, "senior"),
    ("cat", 0, "kitten"), ("cat", 9, "adult"), ("cat", 10, "senior"),
])
def test_age_buckets(species, age, expected):
    assert age_bucket(species, age) == expected

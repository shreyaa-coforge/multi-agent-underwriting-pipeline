import pytest

from underwriting.store import CaseNotFoundError, CaseStore

# Synthetic case record, trimmed to the fields the store needs.
CASE = {"case_id": "APP-001", "status": "in_progress"}


@pytest.fixture
def store(tmp_path):
    return CaseStore(tmp_path)


# ---------- save and load ----------
def test_case_store_load_returns_saved_record(store):
    store.save(CASE)

    assert store.load("APP-001") == CASE


def test_case_store_save_twice_overwrites_instead_of_duplicating(store):
    store.save(CASE)
    store.save({**CASE, "status": "complete"})

    assert store.load("APP-001")["status"] == "complete"


def test_case_store_unknown_case_id_raises_case_not_found(store):
    with pytest.raises(CaseNotFoundError):
        store.load("APP-999")


# ---------- review queue ----------
def test_case_store_review_queue_entry_is_appended(store):
    store.add_to_review_queue("APP-001", "risk scoring failed")

    assert [entry["case_id"] for entry in store.review_queue()] == ["APP-001"]

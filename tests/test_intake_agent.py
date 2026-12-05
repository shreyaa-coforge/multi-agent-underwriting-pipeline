import copy
import json

import pytest

from tests.conftest import FakeLLM
from underwriting.agents.intake import intake_agent
from underwriting.llm.base import InvalidLLMOutputError

# Synthetic application.
RAW_APP = {
    "application_id": "APP-001",
    "applicant_id": "CUST-1001",
    "text": (
        "Daniel Okafor. Homeowners insurance for my single-family brick house at "
        "18 Maple Court, built 2015. Coverage $350,000. No claims."
    ),
    "submitted_at": "2026-12-03T14:21:58Z",
}

# What a correct LLM extraction of RAW_APP looks like. square_feet, roof_age_years, and
# occupancy are null because the text doesn't state them (DESIGN.md 5.1: never guess).
VALID_INTAKE_JSON = json.dumps(
    {
        "full_name": "Daniel Okafor",
        "property_address": "18 Maple Court",
        "coverage_type": "homeowners",
        "property_type": "single_family",
        "year_built": 2015,
        "construction_type": "masonry",
        "dwelling_coverage_amount": 350000,
        "square_feet": None,
        "roof_age_years": None,
        "occupancy": None,
        "self_reported_claims": [],
    }
)


# The LLM wrongly returns an applicant_id. The agent must ignore it and copy the one from
# the submission system (DESIGN.md 5.1).
WRONG_ID_INTAKE_JSON = json.dumps({**json.loads(VALID_INTAKE_JSON), "applicant_id": "WRONG-ID"})

# Required fields from DESIGN.md 5.1, written out here so the test doesn't trust the code's list.
REQUIRED_INTAKE_FIELDS = [
    "full_name",
    "property_address",
    "coverage_type",
    "property_type",
    "year_built",
    "construction_type",
    "dwelling_coverage_amount",
]


def _intake_json_with_null(field: str) -> str:
    return json.dumps({**json.loads(VALID_INTAKE_JSON), field: None})


# Whitespace only: DESIGN.md 5.1 says empty text skips the LLM.
BLANK_APP = {**RAW_APP, "text": "   "}
EMPTY_APP = {**RAW_APP, "text": ""}


class _ExplodingLLM:
    def complete(self, system: str, user: str):
        raise AssertionError("LLM should not be called when the application text is empty")


_exploding_llm = _ExplodingLLM()


# Applicant asks for auto insurance, which this pipeline doesn't support (DESIGN.md 5.1).
AUTO_COVERAGE_INTAKE_JSON = json.dumps({**json.loads(VALID_INTAKE_JSON), "coverage_type": "auto"})

# Everyday words the LLM may copy from the application, and the allowed value each maps to
# (DESIGN.md 5.1 normalization).
CONSTRUCTION_WORDS = [
    ("brick", "masonry"),
    ("stone", "masonry"),
    ("Wood", "frame"),
    ("timber", "frame"),
    ("steel", "fire_resistive"),
]
CONSTRUCTION_IDS = [word for word, _ in CONSTRUCTION_WORDS]

PROPERTY_WORDS = [
    ("house", "single_family"),
    ("detached", "single_family"),
    ("apartment", "condo"),
    ("row house", "townhouse"),
    ("duplex", "multi_family"),
]
PROPERTY_IDS = [word for word, _ in PROPERTY_WORDS]


def _intake_json_with(**fields) -> str:
    """VALID_INTAKE_JSON with the given fields replaced."""
    return json.dumps({**json.loads(VALID_INTAKE_JSON), **fields})


# ---------- happy path ----------
def test_intake_agent_extracts_year_built():
    assert intake_agent(RAW_APP, llm=FakeLLM([VALID_INTAKE_JSON]))["year_built"] == 2015


def test_intake_agent_copies_applicant_id_from_raw_application():
    result = intake_agent(RAW_APP, llm=FakeLLM([WRONG_ID_INTAKE_JSON]))

    assert result["applicant_id"] == "CUST-1001"


def test_intake_agent_does_not_mutate_raw_application():
    raw_application = copy.deepcopy(RAW_APP)

    intake_agent(raw_application, llm=FakeLLM([VALID_INTAKE_JSON]))

    assert raw_application == RAW_APP


def test_intake_agent_complete_application_has_no_missing_fields():
    assert intake_agent(RAW_APP, llm=FakeLLM([VALID_INTAKE_JSON]))["missing_fields"] == []


def test_intake_agent_accepts_json_inside_code_fence():
    # Real Claude often wraps its JSON answer in a markdown code fence.
    fenced = "```json\n" + VALID_INTAKE_JSON + "\n```"

    result = intake_agent(RAW_APP, llm=FakeLLM([fenced]))

    assert result["year_built"] == 2015


def test_intake_agent_accepts_json_after_leading_text():
    # Real Claude sometimes puts a sentence before its JSON answer.
    with_preamble = "Here is the JSON:\n" + VALID_INTAKE_JSON

    result = intake_agent(RAW_APP, llm=FakeLLM([with_preamble]))

    assert result["year_built"] == 2015


# ---------- normalization ----------
@pytest.mark.parametrize(("word", "expected"), CONSTRUCTION_WORDS, ids=CONSTRUCTION_IDS)
def test_intake_agent_maps_everyday_construction_words(word, expected):
    llm = FakeLLM([_intake_json_with(construction_type=word)])

    result = intake_agent(RAW_APP, llm=llm)

    assert result["construction_type"] == expected


@pytest.mark.parametrize(("word", "expected"), PROPERTY_WORDS, ids=PROPERTY_IDS)
def test_intake_agent_maps_everyday_property_words(word, expected):
    llm = FakeLLM([_intake_json_with(property_type=word)])

    result = intake_agent(RAW_APP, llm=llm)

    assert result["property_type"] == expected


# ---------- missing fields ----------
@pytest.mark.parametrize("field", REQUIRED_INTAKE_FIELDS, ids=REQUIRED_INTAKE_FIELDS)
def test_intake_agent_null_required_field_is_in_missing_fields(field):
    result = intake_agent(RAW_APP, llm=FakeLLM([_intake_json_with_null(field)]))

    assert field in result["missing_fields"]


def test_intake_agent_unsupported_coverage_type_is_in_missing_fields():
    result = intake_agent(RAW_APP, llm=FakeLLM([AUTO_COVERAGE_INTAKE_JSON]))

    assert "coverage_type" in result["missing_fields"]


# ---------- empty application ----------
def test_intake_agent_empty_text_does_not_call_llm():
    intake_agent(BLANK_APP, llm=_exploding_llm)  # raises if the LLM is called


def test_intake_agent_empty_text_lists_every_required_field_as_missing():
    result = intake_agent(EMPTY_APP, llm=_exploding_llm)

    assert sorted(result["missing_fields"]) == sorted(REQUIRED_INTAKE_FIELDS)


# ---------- invalid LLM output ----------
def test_intake_agent_malformed_json_raises_invalid_llm_output_error():
    with pytest.raises(InvalidLLMOutputError):
        intake_agent(RAW_APP, llm=FakeLLM(["not json"]))

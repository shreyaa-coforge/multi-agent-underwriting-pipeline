import pytest

from underwriting.mock_data import mock_sources, sample_applications

CORE_SOURCES = ["credit_bureau", "claims_history", "property_records", "hazard_data"]
# Scenarios whose applicant must be found everywhere. Scenario 9 is deliberately missing
# from some sources; 4, 5, and 6 are referred before enrichment runs.
FULLY_RECORDED_SCENARIOS = [1, 2, 3, 7, 8]


def _applicant_id(scenario: int) -> str:
    by_scenario = {app["scenario"]: app["application"] for app in sample_applications()}
    return by_scenario[scenario]["applicant_id"]


# ---------- sample applications ----------
def test_sample_applications_have_unique_application_ids():
    applications = sample_applications()

    assert len({app["application"]["application_id"] for app in applications}) == len(applications)


def test_sample_applications_cover_scenarios_one_to_nine():
    assert sorted(app["scenario"] for app in sample_applications()) == list(range(1, 10))


# ---------- mock sources ----------
@pytest.mark.parametrize(
    "scenario",
    FULLY_RECORDED_SCENARIOS,
    ids=[f"scenario_{n}" for n in FULLY_RECORDED_SCENARIOS],
)
def test_mock_sources_have_applicant_in_core_sources(scenario):
    applicant_id = _applicant_id(scenario)
    sources = mock_sources()

    assert {name for name in CORE_SOURCES if applicant_id not in sources[name]} == set()


def test_mock_sources_scenario_nine_applicant_missing_from_claims_and_property_records():
    # Scenario 9 tests data gaps: its applicant must not be found in these two sources.
    applicant_id = _applicant_id(9)
    sources = mock_sources()

    found = (applicant_id in sources["claims_history"], applicant_id in sources["property_records"])

    assert found == (False, False)

from underwriting.mock_data import sample_applications


# ---------- sample applications ----------
def test_sample_applications_have_unique_application_ids():
    applications = sample_applications()

    assert len({app["application"]["application_id"] for app in applications}) == len(applications)


def test_sample_applications_cover_scenarios_one_to_nine():
    assert sorted(app["scenario"] for app in sample_applications()) == list(range(1, 10))

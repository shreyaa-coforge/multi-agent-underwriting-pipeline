from underwriting.mock_data import sample_applications


# ---------- sample applications ----------
def test_sample_applications_have_unique_application_ids():
    applications = sample_applications()

    assert len({app["application"]["application_id"] for app in applications}) == len(applications)

"""Synthetic mock data sources and sample applications (educational simulation only).

Every person, address, and number here is made up. Scenario numbers match the scenario
table in DESIGN.md section 11.
"""

from typing import Any

SUBMITTED_AT = "2026-12-03T09:00:00Z"

_SCENARIOS: list[tuple[int, str, str]] = [
    (1, "CUST-1001",
     ("Daniel Okafor. Homeowners insurance for my single-family brick house at 18 Maple "
     "Court, built 2015, about 2,100 sq ft. Roof is 9 years old. Coverage $350,000. "
     "No claims.")),
    (2, "CUST-1002",
     ("Margaret Lindqvist, homeowners policy for a single-family wood-frame house at 402 "
     "Birch Lane, built 1962, roughly 1,800 sq ft. Roof is 25 years old. Coverage "
     "$280,000. Two water damage claims, in 2022 and 2024.")),
    (3, "CUST-1003",
     ("Priya Raman. Homeowners insurance, single-family wood frame house at 9 Cedar Street, "
     "built 2004, 1,950 sq ft. Roof is 3 years old. Coverage $310,000. No claims.")),
    (4, "CUST-1004",
     ("Leo Martins, homeowners insurance for a townhouse at 14 Harbor View, wood frame. "
     "No claims.")),
    (5, "CUST-1005", ""),
    (6, "CUST-1006",
     "Ethan Moore. I need auto insurance for my 2020 sedan. Coverage $30,000. No claims."),
    (7, "CUST-1007",
     ("Nadia Petrova, homeowners coverage for a single-family brick home at 25 Linden "
     "Court, built 2010, 1,900 sq ft, roof 6 years old. Coverage $330,000. No claims.")),
    (8, "CUST-1008",
     ("Marcus Bell, homeowners insurance for a single-family brick house at 31 Aspen Lane, "
     "built 2008, 2,050 sq ft, roof 7 years old. Coverage $340,000. No claims.")),
    (9, "CUST-1009",
     ("Oliver Grant, homeowners insurance for a single-family masonry house at 8 Summit "
     "Place, built 1999, 1,700 sq ft, roof 10 years old. Coverage $260,000. No claims.")),
]


def sample_applications() -> list[dict[str, Any]]:
    """Return a new list each call, so callers can't change shared data."""
    return [
        {
            "scenario": number,
            "application": {
                "application_id": f"APP-{number:03d}",
                "applicant_id": applicant_id,
                "text": text,
                "submitted_at": SUBMITTED_AT,
            },
        }
        for number, applicant_id, text in _SCENARIOS
    ]


def mock_sources() -> dict[str, dict[str, Any]]:
    raise NotImplementedError

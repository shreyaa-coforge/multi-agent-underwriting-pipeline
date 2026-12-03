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
     "built 2004, 1,950 sq ft. New roof. Coverage $310,000. No claims.")),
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
    """Return the five mock sources from DESIGN.md 5.2, built fresh each call.

    Keyed by applicant_id. An applicant missing from a source means "not found" (a data
    gap). An empty claims list means "confirmed: no claims on record".
    """
    return {
        "credit_bureau": {
            "CUST-1001": "excellent",
            "CUST-1002": "poor",
            "CUST-1003": "good",
            "CUST-1007": "excellent",
            "CUST-1008": "good",
            "CUST-1009": "fair",
        },
        "claims_history": {
            "CUST-1001": [],
            "CUST-1002": [
                {"year": 2022, "type": "water", "payout": 12000.0},
                {"year": 2024, "type": "water", "payout": 8500.0},
            ],
            # The application says "No claims"; these records contradict it (scenario 3).
            "CUST-1003": [
                {"year": 2019, "type": "wind", "payout": 4200.0},
                {"year": 2021, "type": "water", "payout": 15000.0},
            ],
            "CUST-1007": [],
            "CUST-1008": [],
            # CUST-1009 deliberately missing: claims history not found (scenario 9).
        },
        "property_records": {
            "CUST-1001": {"year_built": 2015, "roof_age_years": 9, "construction_type": "masonry"},
            "CUST-1002": {"year_built": 1962, "roof_age_years": 25, "construction_type": "frame"},
            # The application says "New roof"; records show an 18-year-old roof (scenario 3).
            "CUST-1003": {"year_built": 2004, "roof_age_years": 18, "construction_type": "frame"},
            "CUST-1007": {"year_built": 2010, "roof_age_years": 6, "construction_type": "masonry"},
            "CUST-1008": {"year_built": 2008, "roof_age_years": 7, "construction_type": "masonry"},
            # CUST-1009 deliberately missing: property records not found (scenario 9).
        },
        "hazard_data": {
            "CUST-1001": {"flood_zone": False, "wildfire_risk": "low", "fire_station_miles": 1.2},
            "CUST-1002": {"flood_zone": True, "wildfire_risk": "low", "fire_station_miles": 3.8},
            "CUST-1003": {"flood_zone": False, "wildfire_risk": "low", "fire_station_miles": 2.0},
            "CUST-1007": {"flood_zone": False, "wildfire_risk": "low", "fire_station_miles": 1.0},
            "CUST-1008": {"flood_zone": False, "wildfire_risk": "low", "fire_station_miles": 1.4},
            "CUST-1009": {"flood_zone": False, "wildfire_risk": "low", "fire_station_miles": 3.0},
        },
        # Most homes have no inspection report on file, and that is not a gap.
        "inspection_reports": {},
    }

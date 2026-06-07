from pathlib import Path

import pytest

from evidence_onepager.fixture_loader import profile_from_fixture


@pytest.fixture
def fixture_path() -> Path:
    return Path(__file__).parent / "fixtures" / "microsoft_evidence.json"


@pytest.fixture
def microsoft_profile(fixture_path):
    return profile_from_fixture(fixture_path)


import importlib.util
import sys
from pathlib import Path

import pytest

# Load providers without importing the HA-dependent package __init__.
ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "tv_launcher" / "providers"
spec = importlib.util.spec_from_file_location("providers", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)])
providers = importlib.util.module_from_spec(spec)
sys.modules["providers"] = providers
spec.loader.exec_module(providers)

from providers.netflix import extract_netflix_id  # noqa: E402

EXPECTED = "m=http://api.netflix.com/catalog/titles/movies/80189685&source_type=4"


@pytest.mark.parametrize("content", [
    "80189685",
    " 80189685 ",
    "https://www.netflix.com/title/80189685",
    "https://www.netflix.com/de/title/80189685?s=a&trkid=1",
    "https://www.netflix.com/watch/80189685?trackId=123",
    "https://www.netflix.com/browse?jbv=80189685",
])
def test_extract(content):
    assert extract_netflix_id(content) == "80189685"


@pytest.mark.parametrize("content", ["", "abc", "https://example.com/title/80189685"])
def test_invalid(content):
    with pytest.raises(providers.ProviderError):
        extract_netflix_id(content)


def test_payload():
    req = providers.get_provider("netflix").build("https://www.netflix.com/title/80189685")
    assert req.payload() == {"id": "netflix", "contentId": EXPECTED}

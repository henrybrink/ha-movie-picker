import pytest

from custom_components.tv_launcher.providers import ProviderError, get_provider
from custom_components.tv_launcher.providers.netflix import extract_netflix_id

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
    with pytest.raises(ProviderError):
        extract_netflix_id(content)


def test_payload():
    req = get_provider("netflix").build("https://www.netflix.com/title/80189685")
    assert req.payload() == {"id": "netflix", "contentId": EXPECTED}


def test_search_payload():
    req = get_provider("netflix").build_search("Die Welle & mehr")
    assert req.payload() == {
        "id": "netflix",
        "contentId": "m=https://www.netflix.com/search?q=Die%20Welle%20%26%20mehr&source_type=4",
    }


def test_open_payload():
    assert get_provider("netflix").build_open().payload() == {"id": "netflix"}

from backend.app.kgm_cinema_gateway_youtube import (
    COSMIC_RHYMES_YOUTUBE_IDS,
    LEGACY_GATEWAY_YOUTUBE_MOVIES,
)


def test_gateway_youtube_ids_match_public_kmg_ids():
    assert len(COSMIC_RHYMES_YOUTUBE_IDS) == 45
    assert len(LEGACY_GATEWAY_YOUTUBE_MOVIES) == 46

    ids = {item["_id"] for item in LEGACY_GATEWAY_YOUTUBE_MOVIES}
    assert "youtube-fXnpFvsiCNE" in ids
    assert "youtube-cosmic-rhymes-A6HhDFskbXs" in ids
    assert "youtube-cosmic-rhymes-QijtbQT4MtE" in ids
    assert len(ids) == 46


def test_gateway_youtube_records_are_interaction_ready():
    for item in LEGACY_GATEWAY_YOUTUBE_MOVIES:
        assert item["source"] == "youtube"
        assert item["youtube_id"]
        assert item["title"]
        assert item["hidden"] is False
        assert item["download_allowed"] is False

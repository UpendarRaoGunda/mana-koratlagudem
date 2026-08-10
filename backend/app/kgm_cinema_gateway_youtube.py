"""Legacy YouTube films that were historically injected by the KGM web gateway.

These records use the exact public IDs already exposed by kgm-playstore so account
interactions (Like, My List, progress) can resolve them in the canonical backend.
KGM stores metadata only and continues to use the original YouTube embed.
"""

from typing import Any


COSMIC_RHYMES_YOUTUBE_IDS = [
    "A6HhDFskbXs",
    "iyNDaZmUcoE",
    "YlKIybg9G0A",
    "rN5f72lhJz8",
    "UaelNxjgGCo",
    "MDM1COWJ2Hc",
    "tBVUTFPate0",
    "iDRwimY4wH4",
    "sg4g_ZxO9qA",
    "afFw91fvNJM",
    "eAkb2mpybnM",
    "Bic-zP3P4qs",
    "9HDh5xZQ72U",
    "pSsWkooeIds",
    "030aray7H9U",
    "acBRahW5c-A",
    "8wtWvZczOx4",
    "KFS4oiVDeBI",
    "l98TvuVucGA",
    "YH3c1QZzRK4",
    "W_1RSVo3dLg",
    "fdQyD8B_odY",
    "6VEsK39h-98",
    "ZyW4QLEqFpM",
    "rWztA3Y1srQ",
    "rz4Dd1I_fX0",
    "DZGINaRUEkU",
    "JB7jSFeVz1U",
    "dybqaIUxijQ",
    "LcUNYGdNKlo",
    "5FiNZvuOkzY",
    "p0_YHVFoXkM",
    "P-yCfWK-J-c",
    "p_bl5dXY4gs",
    "746lnru2lGw",
    "wxDOpAM2FrQ",
    "L6zulqXLPUw",
    "Qd0aGNCE7bk",
    "6rdmpx39PRk",
    "CYQwrAhT7HA",
    "kqe9tEcZkno",
    "CxQKltWI0NA",
    "LFsdbLFHgY8",
    "iiPmgW21rwY",
    "QijtbQT4MtE",
]


def _cosmic_rhymes_movie(youtube_id: str, index: int) -> dict[str, Any]:
    return {
        "_id": f"youtube-cosmic-rhymes-{youtube_id}",
        "source": "youtube",
        "youtube_id": youtube_id,
        "title": f"Cosmic Rhymes STEM Video {index:02d}",
        "description": "A STEM video curated in the CuriousAtoms Cosmic Rhymes collection for young learners to explore science, technology, engineering and mathematics through video.",
        "category": "Kids Science",
        "channel": "CuriousAtoms · Cosmic Rhymes",
        "age_rating": "8+",
        "duration_label": "STEM video",
        "language": "English",
        "attribution": "CuriousAtoms · Cosmic Rhymes · YouTube",
        "source_page": f"https://www.youtube.com/watch?v={youtube_id}",
        "topics": ["STEM", "science", "curiosity", "young learners"],
        "learn": [
            "What scientific idea did this video help you understand?",
            "What evidence, demonstration or example did you notice?",
            "What new question would you investigate after watching?",
        ],
        "download_allowed": False,
        "featured": False,
        "like_count": 0,
        "hidden": False,
        "collection": "Cosmic Rhymes",
    }


LEGACY_GATEWAY_YOUTUBE_MOVIES: list[dict[str, Any]] = [
    {
        "_id": "youtube-fXnpFvsiCNE",
        "source": "youtube",
        "youtube_id": "fXnpFvsiCNE",
        "title": "The Ascent of Man — Jacob Bronowski",
        "description": "A landmark exploration of science, human knowledge, discovery and the responsibility that comes with understanding the world.",
        "category": "Scientists",
        "channel": "Jacob Bronowski",
        "age_rating": "13+",
        "duration_label": "Documentary",
        "language": "English",
        "attribution": "Jacob Bronowski · YouTube",
        "source_page": "https://www.youtube.com/watch?v=fXnpFvsiCNE",
        "topics": ["history of science", "scientific thinking", "humanity", "ethics", "knowledge"],
        "learn": [
            "How does scientific knowledge change human society?",
            "Why should scientific progress be connected with responsibility and integrity?",
            "What examples show the relationship between evidence, discovery and human values?",
        ],
        "download_allowed": False,
        "featured": True,
        "like_count": 0,
        "hidden": False,
    },
    *[_cosmic_rhymes_movie(youtube_id, index) for index, youtube_id in enumerate(COSMIC_RHYMES_YOUTUBE_IDS, start=1)],
]

assert len(COSMIC_RHYMES_YOUTUBE_IDS) == 45
assert len(LEGACY_GATEWAY_YOUTUBE_MOVIES) == 46
assert len({item["_id"] for item in LEGACY_GATEWAY_YOUTUBE_MOVIES}) == 46

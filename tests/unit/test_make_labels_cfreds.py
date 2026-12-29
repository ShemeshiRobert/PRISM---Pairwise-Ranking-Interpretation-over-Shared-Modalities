"""Unit tests for the CFReDS label rules, run on small synthetic manifests."""

import pandas as pd
import pytest
from make_labels_cfreds import (
    Label,
    build_reference,
    find_r2_candidates,
    label_exhibit,
    to_exhibits,
)

SECRET, SHARED = "a" * 32, "b" * 32
SEEDS = pd.DataFrame(
    {
        "file": ["secret.docx", "shared.docx"],
        "role": ["secret", "shared"],
        "md5": [SECRET.upper(), SHARED.upper()],
    }
)
NO_R2 = pd.DataFrame(columns=["exhibit_id", "seed_file", "notes"])
COLUMNS = [
    "exhibit_id",
    "exhibit_type",
    "source",
    "name",
    "full_path",
    "size_bytes",
    "md5",
    "text",
    "url",
    "referrer",
    "email_from",
    "email_to",
    "recovered",
    "event_utc",
]
AFTER = "2015-03-24 12:00:00+00:00"
# 23:59 on 22 March in New York, although already 23 March in UTC.
BEFORE = "2015-03-23 03:59:00+00:00"


def manifest(*rows: dict[str, str]) -> pd.DataFrame:
    numbered = [{"exhibit_id": f"x{i}"} | row for i, row in enumerate(rows)]
    return pd.DataFrame(numbered, columns=COLUMNS)


def label_all(*rows: dict[str, str], r2: pd.DataFrame = NO_R2) -> list[Label]:
    exhibits = to_exhibits(manifest(*rows))
    ref = build_reference(SEEDS, r2, exhibits)
    return [label_exhibit(ex, ref) for ex in exhibits]


def file(name: str, md5: str = "c" * 32) -> dict[str, str]:
    return {"exhibit_type": "file", "name": name, "md5": md5, "event_utc": AFTER}


def web(kind: str, url: str, time: str = AFTER, **fields: str) -> dict[str, str]:
    return {"exhibit_type": kind, "url": url, "event_utc": time} | fields


def confirmed(exhibit_id: str) -> pd.DataFrame:
    return pd.DataFrame(
        {"exhibit_id": [exhibit_id], "seed_file": ["secret.docx"], "notes": ["checked"]}
    )


def test_r1_secret_copy_under_any_name() -> None:
    [label] = label_all(file("my_favorite_cars.db", SECRET))
    assert label == Label("x0", 2, "secret.docx", "R1", "seed:secret.docx")


def test_r2_needs_a_manual_check() -> None:
    row = file("f01_secret_project_progress_3.doc")
    [unchecked] = label_all(row)
    [checked] = label_all(row, r2=confirmed("x0"))
    assert (unchecked.label_rule, unchecked.grade) == ("R5", 0)
    assert checked == Label(
        "x0", 2, "secret.docx", "R2", "seed:secret.docx", notes="checked"
    )


def test_r2_candidates_exclude_exact_and_checked_copies() -> None:
    m = manifest(
        file("f01_secret_project_a.doc"),
        file("[secret_project]_b.doc", SECRET),
        file("[secret_project]_c.doc"),
        file("other.doc"),
    )
    ref = build_reference(SEEDS, confirmed("x2"), to_exhibits(m))
    assert find_r2_candidates(m, ref)["exhibit_id"].tolist() == ["x0"]


def test_r3_shared_copy_is_confirmed_background() -> None:
    [label] = label_all(file("anything.docx", SHARED))
    assert label == Label("x0", 0, "shared.docx", "R3", "shared:shared.docx")


def test_r4_conspirator_thread_shares_a_group() -> None:
    rows = [
        {"exhibit_type": "email", "name": "Hello", "email_from": "spy <spy@x.org>"},
        {"exhibit_type": "email", "name": "RE: re: Hello", "email_to": "spy"},
        {"exhibit_type": "email", "name": "Hello", "email_from": "iaman"},
    ]
    sent, reply, other = label_all(*[r | {"event_utc": AFTER} for r in rows])
    assert sent.grade == reply.grade == 1
    assert sent.key_ref == "Q21"
    assert sent.group_id == reply.group_id == "email:hello"
    assert other.label_rule == "R5"


def test_r4_recovered_email_to_the_conspirator() -> None:
    [label] = label_all(
        {
            "exhibit_type": "email",
            "name": "It's me",
            "email_from": "iaman",
            "email_to": "spy",
            "recovered": "True",
            "event_utc": AFTER,
        }
    )
    assert label == Label("x0", 1, "email:it's me", "R4", "Q21, Q45, Q52")


def test_r4_key_search_only_from_incident_start() -> None:
    url = "https://www.google.com/#q=x"
    during, before, unrelated = label_all(
        web("web_search", url, text="DLP DRM"),
        web("web_search", url, BEFORE, text="DLP DRM"),
        web("web_search", url, text="Emmy Noether"),
    )
    assert (during.grade, during.group_id, during.key_ref) == (
        1,
        "search:dlp drm",
        "Q16",
    )
    assert before.label_rule == unrelated.label_rule == "R5"


def test_r4_page_opened_from_key_search_joins_its_group() -> None:
    search_url = "https://www.google.com/#q=eraser"
    _, visit = label_all(
        web("web_search", search_url, text="eraser"),
        web("web_visit", "http://a.com/", referrer=search_url),
    )
    assert (visit.grade, visit.group_id) == (1, "search:eraser")


@pytest.mark.parametrize(
    ("kind", "url"),
    [
        ("web_visit", "http://eraser.heidi.ie/download.php"),
        ("web_visit", "http://www.piriform.com/ccleaner/download"),
        ("web_download", "http://download.info.apple.com/x/icloudsetup.exe"),
        ("web_download", "https://dl.google.com/drive/googledrivesync.exe"),
    ],
)
def test_r4_tools(kind: str, url: str) -> None:
    during, before = label_all(web(kind, url), web(kind, url, BEFORE))
    assert (during.grade, during.key_ref) == (1, "Q52, Q29")
    assert during.group_id == f"tool:{url.split('/')[2]}"
    assert before.grade == 0


def test_ad_url_naming_a_tool_in_its_parameters_stays_background() -> None:
    [label] = label_all(
        web(
            "web_visit",
            "http://googleads.g.doubleclick.net/pagead/ads?client=x"
            "&url=http%3A%2F%2Feraser.heidi.ie%2F&ref=http://eraser.heidi.ie/",
        )
    )
    assert (label.grade, label.label_rule) == (0, "R5")


def test_r4_resignation_letter_is_marked_borderline() -> None:
    [label] = label_all(file("Resignation_Letter_(Iaman_Informant).docx"))
    assert (label.grade, label.group_id) == (1, "resignation")
    assert "borderline" in label.notes


def test_r5_everything_else_is_presumed_and_ungrouped() -> None:
    [label] = label_all(file("notes.txt"))
    assert label == Label("x0", 0, "x0", "R5", "", label_basis="presumed")


@pytest.mark.parametrize(
    ("md5", "r2", "rule"),
    [
        (SECRET, confirmed("x0"), "R1"),
        (SHARED, confirmed("x0"), "R2"),
        (SHARED, NO_R2, "R3"),
        ("c" * 32, NO_R2, "R4"),
    ],
)
def test_first_match_wins(md5: str, r2: pd.DataFrame, rule: str) -> None:
    """The name alone would match R4, so each earlier rule has to beat it."""
    [label] = label_all(file("resignation_letter.docx", md5), r2=r2)
    assert label.label_rule == rule

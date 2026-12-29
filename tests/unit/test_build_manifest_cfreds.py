"""Unit tests for the CFReDS manifest builder. Fixtures are synthetic rows."""

import pandas as pd
import pytest
from build_manifest_cfreds import (
    combine,
    download_exhibits,
    email_exhibits,
    file_exhibits,
    history_exhibits,
    search_terms,
    to_utc,
)

PC = "/img_cfreds_2015_data_leakage_pc.E01/vol_vol3"
RM2 = "/img_cfreds_2015_data_leakage_rm#2.E01/vol_vol2"
DOCS = f"{PC}/Users/informant/Documents"
NO_TIME = "0000-00-00 00:00:00"


def report_row(path: str, **overrides: str) -> dict[str, str]:
    name = path.rsplit("/", 1)[1]
    ext = f".{name.rsplit('.', 1)[1]}" if "." in name else ""
    row = {
        "Name": name,
        "File Extension": ext,
        "File Type": "r",
        "Is Deleted": "",
        "Last Accessed": NO_TIME,
        "File Created": NO_TIME,
        "Last Modified": "2015-03-24 00:30:00 IST",
        "Size": "10",
        "Hash Value": "a" * 32,
        "Full Path": path,
    }
    return row | overrides


def kept_names(*paths: str) -> list[str]:
    return file_exhibits(pd.DataFrame([report_row(p) for p in paths]))["name"].tolist()


def history(
    url: str, program: str, time: str = "2015-03-24 08:37:58 EDT"
) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "URL": [url],
            "Date Accessed": [time],
            "Program Name": [program],
            "Title": ["t"],
            "Referrer URL": [url],
            "Domain": ["d"],
        }
    )


@pytest.mark.parametrize(
    ("raw", "utc"),
    [
        ("2015-03-23 14:02:09 EDT", "2015-03-23 18:02:09"),
        ("2015-01-23 14:02:09 EST", "2015-01-23 19:02:09"),
        ("2015-03-24 00:00:00 IST", "2015-03-23 18:30:00"),
    ],
)
def test_times_are_converted_to_utc(raw: str, utc: str) -> None:
    assert to_utc(pd.Series([raw]))[0] == pd.Timestamp(utc, tz="UTC")


def test_unusable_times_become_nat() -> None:
    raw = pd.Series([NO_TIME, None, "1980-01-01 00:00:00 IST", "2015-03-23 14:02:09"])
    assert to_utc(raw).isna().all()


def test_report_times_are_read_as_ist() -> None:
    out = file_exhibits(pd.DataFrame([report_row(f"{DOCS}/a.docx")]))
    assert out["event_utc"].iloc[0] == pd.Timestamp("2015-03-23 19:00:00", tz="UTC")


@pytest.mark.parametrize(
    "program", ["Internet Explorer Analyzer", "Microsoft Edge Analyzer"]
)
def test_ie_and_edge_times_match_answer_key(program: str) -> None:
    row = history_exhibits(history("http://a.com/", program)).iloc[0]
    local = row["event_utc"].tz_convert("America/New_York")
    assert local.strftime("%H:%M:%S") == "14:07:58"
    assert row["time_corrected"]


def test_chrome_times_are_not_shifted() -> None:
    row = history_exhibits(history("http://a.com/", "Google Chrome")).iloc[0]
    assert row["event_utc"] == pd.Timestamp("2015-03-24 12:37:58", tz="UTC")
    assert not row["time_corrected"]


@pytest.mark.parametrize(
    ("url", "words"),
    [
        (
            "https://www.google.com/search?q=information+leakage+cases#q=intellectual+property+theft",
            "intellectual property theft",
        ),
        (
            "https://www.google.com/#q=security+checkpoint+cd-r",
            "security checkpoint cd-r",
        ),
        ("https://www.bing.com/search?q=file%20sharing&form=X", "file sharing"),
        ("https://www.google.com/search?q=c%2B%2B", "c++"),
        ("https://www.google.com/url?sa=t&q=&url=http://a.com", None),
        ("http://example.com/search?q=eraser", None),
        (float("nan"), None),
    ],
)
def test_search_words(url: str | float, words: str | None) -> None:
    assert search_terms(url) == words


def test_history_splits_searches_from_visits() -> None:
    search = history_exhibits(
        history("https://www.bing.com/search?q=x", "Google Chrome")
    )
    visit = history_exhibits(history("https://www.bing.com/", "Google Chrome"))
    assert search["exhibit_type"].tolist() == ["web_search"]
    assert visit["exhibit_type"].tolist() == ["web_visit"]


def test_embedded_parts_of_office_files_are_dropped() -> None:
    outer = f"{DOCS}/a.docx"
    assert kept_names(outer, f"{outer}/image1.png", f"{outer}/word/b.xml") == ["a.docx"]


def test_deny_list_applies_to_pc_only() -> None:
    kept = file_exhibits(
        pd.DataFrame([report_row(f"{d}/my_favorite_cars.db") for d in (DOCS, RM2)])
    )
    assert kept["source"].tolist() == ["rm2"]


def test_pc_scope() -> None:
    informant = f"{PC}/Users/informant"
    assert kept_names(
        f"{informant}/Desktop/desktop.txt",
        f"{informant}/AppData/Roaming/cache.txt",
        f"{informant}/AppData/Local/Microsoft/Windows/Burn/Burn/burn.txt",
        f"{PC}/$Recycle.Bin/S-1/recycled.txt",
        f"{PC}/$CarvedFiles/1/carved.txt",
        f"{PC}/Users/admin11/other_user.txt",
        f"{PC}/Windows/system.txt",
    ) == ["desktop.txt", "burn.txt", "recycled.txt", "carved.txt"]


@pytest.mark.parametrize(
    "name",
    [
        "Unalloc_1_0_512",
        "VOL (Volume Label Entry)",
        "a.docx-slack",
        "a.docx:Zone.Identifier",
        "$MFT",
    ],
)
def test_non_files_are_dropped_everywhere(name: str) -> None:
    assert kept_names(f"{RM2}/keep.docx", f"{RM2}/{name}") == ["keep.docx"]


def test_directories_are_dropped() -> None:
    rows = [
        report_row(f"{RM2}/a.docx"),
        report_row(f"{RM2}/design", **{"File Type": "d"}),
    ]
    assert file_exhibits(pd.DataFrame(rows))["name"].tolist() == ["a.docx"]


def test_image_extensions_need_a_type_check() -> None:
    out = file_exhibits(
        pd.DataFrame([report_row(f"{RM2}/{n}") for n in ("landscape.PNG", "a.docx")])
    )
    assert out["needs_type_check"].tolist() == [True, False]


def extracted_email(message_id: str, **overrides: str | None) -> dict[str, str | None]:
    row = {
        "message_id": message_id,
        "folder": "Sent Items",
        "subject": "Done",
        "sender": "iaman",
        "sent_utc": "2015-03-24 21:05:09.679000+00:00",
        "body_text": "Full text",
        "recovered": "False",
        "recipients": None,
    }
    return row | overrides


def autopsy_emails(*message_ids: str) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Message ID": message_ids,
            "Path": "\\Root\\IPM_SUBTREE\\Sent Items",
            "E-Mail From": "iaman <iaman@x.org>",
            "E-Mail To": "spy",
            "Thread ID": "1",
            "Message (Plaintext)": "Full te...",
        }
    )


def recovered_email() -> dict[str, str | None]:
    return extracted_email(
        "recovered:Message00019",
        folder="recovered",
        sent_utc="2015-03-23 20:38:47+00:00",
        recovered="True",
        recipients="spy",
    )


def test_email_text_comes_from_the_full_body() -> None:
    emails = pd.DataFrame(
        [extracted_email("m1"), extracted_email("m2", body_text=None)]
    )
    out = email_exhibits(emails, autopsy_emails("m1", "m2"))
    assert out["text"].iloc[0] == "Full text"
    assert out["body_missing"].tolist() == [False, True]


def test_live_email_keeps_autopsy_addresses() -> None:
    row = email_exhibits(
        pd.DataFrame([extracted_email("m1")]), autopsy_emails("m1")
    ).iloc[0]
    assert (row["email_from"], row["email_to"]) == ("iaman <iaman@x.org>", "spy")
    assert not row["recovered"]


def test_recovered_email_does_not_need_an_autopsy_row() -> None:
    emails = pd.DataFrame([extracted_email("m1"), recovered_email()])
    row = email_exhibits(emails, autopsy_emails("m1")).iloc[1]
    assert (row["email_from"], row["email_to"]) == ("iaman", "spy")
    assert row["recovered"]


def test_email_times_are_whole_seconds() -> None:
    emails = pd.DataFrame([extracted_email("m1"), recovered_email()])
    out = email_exhibits(emails, autopsy_emails("m1"))
    assert out["event_utc"].astype(str).tolist() == [
        "2015-03-24 21:05:09+00:00",
        "2015-03-23 20:38:47+00:00",
    ]


def test_email_known_to_autopsy_must_be_extracted() -> None:
    with pytest.raises(ValueError, match="m2"):
        email_exhibits(
            pd.DataFrame([extracted_email("m1")]), autopsy_emails("m1", "m2")
        )


# Real CFReDS message ids. The frozen labels and the folds refer to these exhibit ids.
@pytest.mark.parametrize(
    ("message_id", "expected"),
    [
        ("2098340", "cf_04fe4127e8bf"),
        ("2098692", "cf_98201999d876"),
        ("2100772", "cf_ec556982915a"),
        ("2101476", "cf_c08ecaa9a7f9"),
        ("2101700", "cf_ec96175d465c"),
        ("2101796", "cf_ae41028e73f4"),
        ("2102468", "cf_e7a4df9bfc29"),
        ("2103300", "cf_e4a428a6ab83"),
        ("2103780", "cf_c2652137006d"),
        ("2104484", "cf_8d2d33ded4f4"),
        ("2105284", "cf_7fbb626ef7a9"),
        ("2105860", "cf_e1337ebd7c99"),
        ("2106724", "cf_14344da002ad"),
        ("2106820", "cf_b6347b641e15"),
    ],
)
def test_existing_email_ids_are_unchanged(message_id: str, expected: str) -> None:
    out = email_exhibits(
        pd.DataFrame([extracted_email(message_id)]), autopsy_emails(message_id)
    )
    assert out["exhibit_id"].tolist() == [expected]


def test_downloads_without_url_are_dropped() -> None:
    downloads = pd.DataFrame(
        {
            "URL": ["http://a.com/setup.exe", None],
            "Path": ["C:\\Users\\informant\\setup.exe", "C:\\b.exe"],
            "Domain": ["a.com", None],
            "Program Name": ["Google Chrome"] * 2,
            "Date Accessed": ["2015-03-25 10:00:00 EDT"] * 2,
        }
    )
    assert download_exhibits(downloads)["name"].tolist() == ["setup.exe"]


def test_ids_are_stable_and_unique() -> None:
    report = pd.DataFrame([report_row(f"{RM2}/{n}") for n in ("a.docx", "b.docx")])
    first, second = file_exhibits(report), file_exhibits(report)
    assert first["exhibit_id"].tolist() == second["exhibit_id"].tolist()
    assert first["exhibit_id"].str.fullmatch(r"cf_[0-9a-f]{12}").all()
    with pytest.raises(ValueError, match="duplicate exhibit ids"):
        combine(first, second)

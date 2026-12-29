"""Build the CFReDS exhibit manifest from the Autopsy exports and the OST emails.

One row per exhibit. Exhibit types: file, email, web_visit, web_search, web_download.
Inputs (data/extracted/cfreds/): file-report.txt, emails.csv, web_history.csv,
web_downloads.csv, and emails_full.csv from extract_emails.py
Output: data/processed/cfreds/manifest.csv

The export problems corrected here are described in docs/data_preparation.md.
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pandas as pd

logger = logging.getLogger(__name__)

# Checked against the answer key: "file sharing and tethering" is exported as 08:37:58 EDT
# and the key says 14:07:58.
IE_EDGE_SHIFT = pd.Timedelta(hours=5, minutes=30)
IE_EDGE_PROGRAMS = ("Internet Explorer Analyzer", "Microsoft Edge Analyzer")
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
UTC_OFFSET_HOURS = {"EDT": -4, "EST": -5, "IST": 5.5, "UTC": 0, "GMT": 0}
SOURCE_NAMES = {
    "cfreds_2015_data_leakage_pc.E01": "pc",
    "cfreds_2015_data_leakage_rm#1.E01": "rm1",
    "cfreds_2015_data_leakage_rm#2.E01": "rm2",
    "rm3_raw.dd2.001": "rm3",
}
# AppData is excluded except the CD burn staging folder, because it is mostly application
# caches. The rest are the places where the suspect's own files can end up.
PC_SCOPE = re.compile(
    r"/Users/informant/(?!AppData/)"
    r"|/Users/informant/AppData/Local/Microsoft/Windows/Burn/"
    r"|/\$Recycle\.Bin/"
    r"|/\$CarvedFiles/"
)
# Applied to the PC only, because the suspect used some of these extensions as disguises
# on the removable media.
# fmt: off
DENY_EXT = {
    ".mft", ".dll", ".exe", ".sys", ".cab", ".pf", ".ttf", ".fon", ".icns", ".ico", ".fat",
    ".msi", ".cat", ".mui", ".dat", ".db", ".lnk", ".ini", ".url", ".tmp", ".etl", ".log",
}
# fmt: on
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tif", ".tiff", ".webp"}
SEARCH_URL = re.compile(r"(google|bing)\.com/(search|webhp|news/search|#q=|\?q=)")


def exhibit_id(*parts: str) -> str:
    """Stable id from the exhibit's identifying fields, so reruns give the same ids."""
    return "cf_" + hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()[:12]


def to_utc(series: pd.Series) -> pd.Series:
    """Parse '2015-03-23 14:02:09 EDT' style strings to UTC timestamps.

    Autopsy's all-zero placeholder and strings without a known zone become NaT.
    """
    s = series.fillna("").str.strip()
    zone = s.str.extract(r"\s([A-Z]{2,4})$")[0]
    without_zone = s.str.replace(r"\s[A-Z]{2,4}$", "", regex=True)
    naive = pd.to_datetime(without_zone, format=TIME_FORMAT, errors="coerce")
    # Zeroed timestamps surface as 1970 or 1980 depending on the file system.
    naive = naive.where(naive.dt.year > 1980)
    offset = pd.to_timedelta(zone.map(UTC_OFFSET_HOURS), unit="h")
    return (naive - offset).dt.tz_localize("UTC")


def search_terms(url: str | float) -> str | None:
    """Return the words of a Google or Bing search, or None if the URL is not a search.

    A search typed on a Google results page keeps the old q= in the query string and puts
    the new words after the #, so the fragment is read first.
    """
    if not isinstance(url, str) or not SEARCH_URL.search(url):
        return None
    parts = urlsplit(url)
    for chunk in (parts.fragment, parts.query):
        if q := parse_qs(chunk).get("q"):
            return q[-1].strip()
    return None


def drop_non_files(report: pd.DataFrame) -> pd.DataFrame:
    """Remove directories, slack, alternate streams, unallocated chunks and $ files."""
    name = report["Name"]
    return report[
        (report["File Type"] == "r")
        & ~name.str.endswith("-slack")
        & ~name.str.contains(":", regex=False)
        & ~name.str.startswith("$")
        & ~name.str.startswith("Unalloc_")
        & ~name.str.contains("(Volume Label Entry)", regex=False)
    ]


def drop_embedded(files: pd.DataFrame) -> pd.DataFrame:
    """Remove files whose path runs through another file, such as the parts of a .docx."""
    file_paths = set(files["Full Path"])

    def is_embedded(path: str) -> bool:
        parts = path.split("/")
        return any("/".join(parts[:i]) in file_paths for i in range(3, len(parts)))

    return files[~files["Full Path"].map(is_embedded)]


def apply_scope(files: pd.DataFrame) -> pd.DataFrame:
    """Limit PC files to the suspect's folders and to types that can be documents.

    Removable media are kept whole, because the suspect disguised confidential files there
    with arbitrary extensions (for example my_favorite_cars.db).
    """
    on_pc = files["source"].eq("pc")
    in_folder = files["Full Path"].str.contains(PC_SCOPE)
    denied = files["File Extension"].fillna("").str.lower().isin(DENY_EXT)
    return files[~on_pc | (in_folder & ~denied)]


def file_exhibits(report: pd.DataFrame) -> pd.DataFrame:
    """Turn the Autopsy file report into file exhibits."""
    image_name = report["Full Path"].str.extract(r"^/img_([^/]+)/")[0]
    report = report.assign(source=image_name.map(SOURCE_NAMES))
    kept = apply_scope(drop_embedded(drop_non_files(report)))
    path = kept["Full Path"]
    ext = kept["File Extension"].fillna("").str.lower()
    modified = to_utc(kept["Last Modified"])
    return pd.DataFrame(
        {
            "exhibit_type": "file",
            "source": kept["source"],
            "name": kept["Name"],
            "extension": ext,
            "full_path": path,
            "is_deleted": kept["Is Deleted"].eq("yes"),
            "is_carved": path.str.contains("/$CarvedFiles/", regex=False),
            "is_orphan": path.str.contains("/$OrphanFiles/", regex=False),
            "created_utc": to_utc(kept["File Created"]),
            "modified_utc": modified,
            "accessed_utc": to_utc(kept["Last Accessed"]),
            "size_bytes": pd.to_numeric(kept["Size"], errors="coerce"),
            "md5": kept["Hash Value"].where(kept["Hash Value"].str.len() == 32),
            "needs_type_check": ext.isin(IMAGE_EXT),
            "event_utc": modified,
            "exhibit_id": [exhibit_id("file", p) for p in path],
        }
    )


def email_exhibits(emails: pd.DataFrame, autopsy: pd.DataFrame) -> pd.DataFrame:
    """Turn the OST email extraction into email exhibits.

    Addresses, paths and thread ids come from the Autopsy export, because the extraction
    gives display names only and leaves recipients empty for live messages.
    Raises ValueError if the extraction lacks a message that Autopsy found.
    """
    if missing := set(autopsy["Message ID"]) - set(emails["message_id"]):
        raise ValueError(f"emails missing from the OST extraction: {sorted(missing)}")
    merged = emails.merge(
        autopsy, how="left", left_on="message_id", right_on="Message ID", validate="1:1"
    )
    return pd.DataFrame(
        {
            "exhibit_type": "email",
            "source": "pc",
            "name": merged["subject"],
            "full_path": merged["Path"],
            "email_from": merged["E-Mail From"].fillna(merged["sender"]),
            "email_to": merged["E-Mail To"].fillna(merged["recipients"]),
            "email_folder": merged["folder"],
            "thread_id": merged["Thread ID"],
            "text": merged["body_text"],
            "body_missing": merged["body_text"].isna(),
            "recovered": merged["recovered"].eq("True"),
            # Only some rows have fractions, and one column must have one time format.
            "event_utc": pd.to_datetime(
                merged["sent_utc"], utc=True, format="ISO8601"
            ).dt.floor("s"),
            "exhibit_id": [exhibit_id("email", m) for m in merged["message_id"]],
        }
    )


def web_ids(web: pd.DataFrame) -> list[str]:
    """Ids for web exhibits, which have no path and are identified by URL and time."""
    keys = zip(web["exhibit_type"], web["url"], web["event_utc"])
    return [exhibit_id(kind, str(url), str(time)) for kind, url, time in keys]


def history_exhibits(history: pd.DataFrame) -> pd.DataFrame:
    """Turn browser history into web_search and web_visit exhibits."""
    exported = to_utc(history["Date Accessed"])
    shifted = history["Program Name"].isin(IE_EDGE_PROGRAMS)
    terms = history["URL"].map(search_terms)
    visits = pd.DataFrame(
        {
            "exhibit_type": terms.notna().map({True: "web_search", False: "web_visit"}),
            "source": "pc",
            "name": history["Title"],
            "url": history["URL"],
            "referrer": history["Referrer URL"],
            "domain": history["Domain"],
            "program": history["Program Name"],
            "text": terms,
            "time_corrected": shifted,
            "event_utc": exported.where(~shifted, exported + IE_EDGE_SHIFT),
        }
    ).drop_duplicates(subset=["url", "event_utc", "program"])
    return visits.assign(exhibit_id=web_ids(visits))


def download_exhibits(downloads: pd.DataFrame) -> pd.DataFrame:
    """Turn browser downloads into web_download exhibits."""
    kept = downloads[downloads["URL"].notna()]
    exhibits = pd.DataFrame(
        {
            "exhibit_type": "web_download",
            "source": "pc",
            "name": kept["Path"].str.extract(r"([^\\/]+)$")[0],
            "full_path": kept["Path"],
            "url": kept["URL"],
            "domain": kept["Domain"],
            "program": kept["Program Name"],
            "event_utc": to_utc(kept["Date Accessed"]),
        }
    )
    return exhibits.assign(exhibit_id=web_ids(exhibits))


def combine(*exhibits: pd.DataFrame) -> pd.DataFrame:
    """Stack exhibit tables into one manifest.

    Raises ValueError if two exhibits share an id.
    """
    manifest = pd.concat(exhibits, ignore_index=True)
    manifest.insert(0, "dataset", "cfreds")
    if dupes := manifest["exhibit_id"].duplicated().sum():
        raise ValueError(f"{dupes} duplicate exhibit ids")
    return manifest


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Build the CFReDS exhibit manifest.")
    ap.add_argument("--extracted", type=Path, default=Path("data/extracted/cfreds"))
    ap.add_argument(
        "--out", type=Path, default=Path("data/processed/cfreds/manifest.csv")
    )
    return ap.parse_args()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    src = args.extracted
    report = pd.read_csv(
        src / "file-report.txt", sep="\t", dtype=str, encoding="utf-8-sig"
    )
    manifest = combine(
        file_exhibits(report),
        email_exhibits(
            pd.read_csv(src / "emails_full.csv", dtype=str),
            pd.read_csv(src / "emails.csv", dtype=str),
        ),
        history_exhibits(pd.read_csv(src / "web_history.csv", dtype=str)),
        download_exhibits(pd.read_csv(src / "web_downloads.csv", dtype=str)),
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    manifest.to_csv(args.out, index=False)
    for (kind, source), n in (
        manifest.groupby(["exhibit_type", "source"]).size().items()
    ):
        logger.info("exhibits type=%s source=%s count=%d", kind, source, n)
    logger.info("manifest path=%s total=%d", args.out, len(manifest))


if __name__ == "__main__":
    main()

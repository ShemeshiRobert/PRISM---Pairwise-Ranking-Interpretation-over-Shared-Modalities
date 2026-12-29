"""Apply the PRISM label protocol (docs/label_protocol.md) to the CFReDS manifest.

Rules, first match wins:
  R1 grade 2  file MD5 equals a secret_project seed file
  R2 grade 2  partial or altered copy, only after a manual check in r2_confirmed.csv
  R3 grade 0  file MD5 equals a shared_data seed file (confirmed background)
  R4 grade 1  suspect activity documented in the answer key
  R5 grade 0  everything else, label_basis = presumed

Inputs: data/processed/cfreds/manifest.csv, data/labels/seed_md5.csv,
data/labels/r2_confirmed.csv (optional)
Outputs: data/labels/cfreds_labels.csv, data/labels/cfreds_r2_candidates.csv
"""

from __future__ import annotations

import argparse
import logging
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd

logger = logging.getLogger(__name__)

CASE_ZONE = "America/New_York"
INCIDENT_START = pd.Timestamp("2015-03-23", tz=CASE_ZONE)
# Search words listed in the answer key (Q16, Q52), with the spellings found on the PC.
# fmt: off
KEY_SEARCHES = {
    "data leakage method", "data leakage methods", "leaking confidential information",
    "information leakage cases", "intellectual property theft", "how to leak a secret",
    "file sharing and tethering", "dlp drm", "e-mail investigation",
    "forensic email investigation", "what is windows system artifacts",
    "investigation on windows machine", "windows event logs", "cd burning method",
    "cd burning method in windows", "external device and forensics", "cloud storage",
    "digital forensics", "how to delete data", "anti-forensics", "system cleaner",
    "how to recover data", "data recovery tools", "apple icloud", "google drive",
    "security checkpoint cd-r", "anti-forensic tools", "eraser", "ccleaner",
}
# fmt: on
TOOL_URLS = (
    "eraser",
    "piriform.com/ccleaner",
    "ccsetup",
    "icloudsetup",
    "googledrivesync",
)
CANDIDATE_COLS = ["exhibit_id", "source", "name", "full_path", "size_bytes"]


@dataclass(frozen=True)
class Exhibit:
    """The manifest fields the rules read. Missing text is an empty string."""

    exhibit_id: str
    kind: str
    name: str = ""
    md5: str = ""
    text: str = ""
    url: str = ""
    referrer: str = ""
    email_parties: str = ""
    recovered: bool = False
    event_ny: pd.Timestamp = pd.NaT

    @property
    def during_incident(self) -> bool:
        return self.event_ny >= INCIDENT_START


@dataclass(frozen=True)
class Reference:
    """What exhibits are matched against."""

    secret: Mapping[str, str]  # MD5 to seed file name
    shared: Mapping[str, str]  # MD5 to seed file name
    r2_confirmed: Mapping[str, tuple[str, str]]  # exhibit id to seed file and notes
    key_searches: Mapping[str, str]  # URL to search words


@dataclass(frozen=True)
class Label:
    exhibit_id: str
    grade: int
    group_id: str
    label_rule: str
    key_ref: str
    label_basis: str = "confirmed"
    notes: str = ""


Rule = Callable[[Exhibit, Reference], Label | None]


def thread_subject(subject: str) -> str:
    """Subject without reply prefixes, so a whole email thread shares one group."""
    subject = subject.strip().lower()
    while subject.startswith("re:"):
        subject = subject[3:].strip()
    return subject


def r1_secret_copy(ex: Exhibit, ref: Reference) -> Label | None:
    if ex.kind != "file" or ex.md5 not in ref.secret:
        return None
    seed = ref.secret[ex.md5]
    return Label(ex.exhibit_id, 2, seed, "R1", f"seed:{seed}")


def r2_altered_copy(ex: Exhibit, ref: Reference) -> Label | None:
    if ex.kind != "file" or ex.exhibit_id not in ref.r2_confirmed:
        return None
    seed, notes = ref.r2_confirmed[ex.exhibit_id]
    return Label(ex.exhibit_id, 2, seed, "R2", f"seed:{seed}", notes=notes)


def r3_shared_copy(ex: Exhibit, ref: Reference) -> Label | None:
    if ex.kind != "file" or ex.md5 not in ref.shared:
        return None
    seed = ref.shared[ex.md5]
    return Label(ex.exhibit_id, 0, seed, "R3", f"shared:{seed}")


def r4_conspirator_email(ex: Exhibit, ref: Reference) -> Label | None:
    if ex.kind != "email" or "spy" not in ex.email_parties.lower():
        return None
    # "It's me" is the one recovered email. The key also lists it in Q45 and Q52.
    key_ref = "Q21, Q45, Q52" if ex.recovered else "Q21"
    return Label(ex.exhibit_id, 1, f"email:{thread_subject(ex.name)}", "R4", key_ref)


def r4_key_search(ex: Exhibit, ref: Reference) -> Label | None:
    if ex.kind != "web_search" or not ex.during_incident or ex.text not in KEY_SEARCHES:
        return None
    return Label(ex.exhibit_id, 1, f"search:{ex.text}", "R4", "Q16")


def r4_opened_from_search(ex: Exhibit, ref: Reference) -> Label | None:
    """Matches nothing in the current export, where the referrer repeats the page URL."""
    if ex.kind != "web_visit" or not ex.during_incident:
        return None
    if ex.referrer not in ref.key_searches:
        return None
    return Label(
        ex.exhibit_id,
        1,
        f"search:{ref.key_searches[ex.referrer]}",
        "R4",
        "Q15, Q16",
        notes="page opened from a key search",
    )


def r4_tool(ex: Exhibit, ref: Reference) -> Label | None:
    if ex.kind not in ("web_visit", "web_download") or not ex.during_incident:
        return None
    # Ad URLs carry the visited page in their parameters, so only host and path count.
    url = urlsplit(ex.url.lower())
    if not any(tool in url.netloc + url.path for tool in TOOL_URLS):
        return None
    return Label(
        ex.exhibit_id,
        1,
        f"tool:{url.netloc}",
        "R4",
        "Q52, Q29",
        notes="anti-forensics or cloud tool download",
    )


def r4_resignation_letter(ex: Exhibit, ref: Reference) -> Label | None:
    if ex.kind != "file" or not ex.name.lower().startswith("resignation_letter"):
        return None
    return Label(
        ex.exhibit_id,
        1,
        "resignation",
        "R4",
        "Q36, Q37",
        notes="borderline, confirm grade",
    )


def r5_background(ex: Exhibit) -> Label:
    return Label(ex.exhibit_id, 0, ex.exhibit_id, "R5", "", label_basis="presumed")


# Order is part of the protocol: a seed copy stays grade 2 whatever else it matches.
RULES: tuple[Rule, ...] = (
    r1_secret_copy,
    r2_altered_copy,
    r3_shared_copy,
    r4_conspirator_email,
    r4_key_search,
    r4_opened_from_search,
    r4_tool,
    r4_resignation_letter,
)


def label_exhibit(ex: Exhibit, ref: Reference) -> Label:
    """Apply the rules in order and return the first match, or R5."""
    matches = (rule(ex, ref) for rule in RULES)
    return next((label for label in matches if label), r5_background(ex))


def to_exhibits(manifest: pd.DataFrame) -> list[Exhibit]:
    """Read manifest rows into the fields the rules use."""
    event = pd.to_datetime(manifest["event_utc"], utc=True).dt.tz_convert(CASE_ZONE)
    m = manifest.astype(object).fillna("")
    fields = pd.DataFrame(
        {
            "exhibit_id": m["exhibit_id"],
            "kind": m["exhibit_type"],
            "name": m["name"],
            "md5": m["md5"].str.lower(),
            "text": m["text"].str.strip().str.lower(),
            "url": m["url"],
            "referrer": m["referrer"],
            "email_parties": m["email_from"] + " " + m["email_to"],
            "recovered": m["recovered"].eq("True"),
            "event_ny": event,
        }
    )
    return [Exhibit(**row) for row in fields.to_dict("records")]


def build_reference(
    seeds: pd.DataFrame, r2_confirmed: pd.DataFrame, exhibits: list[Exhibit]
) -> Reference:
    """Collect the seed hashes, manual checks and key searches the rules match on."""
    seeds = seeds.assign(md5=seeds["md5"].str.lower()).drop_duplicates("md5")
    by_role = {
        role: dict(zip(rows["md5"], rows["file"]))
        for role, rows in seeds.groupby("role")
    }
    r2 = r2_confirmed.fillna("")
    return Reference(
        secret=by_role["secret"],
        shared=by_role["shared"],
        r2_confirmed=dict(
            zip(r2["exhibit_id"], zip(r2["seed_file"], r2["notes"], strict=True))
        ),
        key_searches={
            ex.url: ex.text
            for ex in exhibits
            if ex.kind == "web_search" and ex.text in KEY_SEARCHES
        },
    )


def find_r2_candidates(manifest: pd.DataFrame, ref: Reference) -> pd.DataFrame:
    """Files named like a secret seed that match no hash and have not been checked yet."""
    named_like_seed = manifest["name"].str.contains(
        "secret_project", case=False, na=False
    )
    is_exact_copy = manifest["md5"].str.lower().isin(ref.secret)
    is_checked = manifest["exhibit_id"].isin(ref.r2_confirmed)
    is_file = manifest["exhibit_type"].eq("file")
    return manifest.loc[
        is_file & named_like_seed & ~is_exact_copy & ~is_checked, CANDIDATE_COLS
    ]


def read_r2_confirmed(path: Path) -> pd.DataFrame:
    """The manual check may not have been done yet, in which case no R2 label is given."""
    if not path.exists():
        return pd.DataFrame(columns=["exhibit_id", "seed_file", "notes"])
    return pd.read_csv(path, dtype=str)


def log_summary(labels: pd.DataFrame, n_secret: int, n_candidates: int) -> None:
    for (grade, rule), n in labels.groupby(["grade", "label_rule"]).size().items():
        logger.info("labels grade=%s rule=%s count=%d", grade, rule, n)
    found = labels.loc[labels["label_rule"] == "R1", "group_id"].nunique()
    logger.info("secret seeds found=%d of=%d", found, n_secret)
    logger.info("r2 candidates to check by hand=%d", n_candidates)


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Label the CFReDS manifest.")
    ap.add_argument(
        "--manifest", type=Path, default=Path("data/processed/cfreds/manifest.csv")
    )
    ap.add_argument("--seeds", type=Path, default=Path("data/labels/seed_md5.csv"))
    ap.add_argument("--r2", type=Path, default=Path("data/labels/r2_confirmed.csv"))
    ap.add_argument("--out", type=Path, default=Path("data/labels/cfreds_labels.csv"))
    return ap.parse_args()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    manifest = pd.read_csv(args.manifest, dtype=str)
    exhibits = to_exhibits(manifest)
    ref = build_reference(
        pd.read_csv(args.seeds, dtype=str), read_r2_confirmed(args.r2), exhibits
    )
    labels = pd.DataFrame([asdict(label_exhibit(ex, ref)) for ex in exhibits])
    candidates = find_r2_candidates(manifest, ref)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    labels.to_csv(args.out, index=False)
    candidates.to_csv(args.out.with_name("cfreds_r2_candidates.csv"), index=False)
    log_summary(labels, len(ref.secret), len(candidates))


if __name__ == "__main__":
    main()

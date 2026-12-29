"""Extract full email text from the CFReDS Outlook file, including recovered deleted messages.

Why: Autopsy's email export (emails.csv) has no body text for 13 of the 14 messages, and the deleted
message "It's me" is missing. The content features need the text.

Tools:
- libpff Python bindings (pip install libpff-python) read the live messages and their bodies.
- pffexport from libpff (pff-tools on Linux or WSL) recovers deleted items: run
  `pffexport -m all -t <prefix> iaman.informant@nist.gov.ost` and pass <prefix>.recovered as --recovered.

Inputs:  data/extracted/cfreds/iaman.informant@nist.gov.ost (SHA-1 E133182F58E9F1726F2166BF9FCD7D3F71B06AD9)
Output:  data/extracted/cfreds/emails_full.csv
"""
from __future__ import annotations

import argparse
import hashlib
import html
import re
from pathlib import Path

import pandas as pd
import pypff


def html_to_text(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style).*?</\1>", "", raw)
    raw = re.sub(r"(?is)<!--.*?-->", "", raw)
    raw = re.sub(r"(?i)<br\s*/?>|</p>|</div>", "\n", raw)
    text = html.unescape(re.sub(r"<[^>]+>", "", raw))
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()


def decode(value) -> str | None:
    if not value:
        return None
    return value.decode("utf-8", "replace") if isinstance(value, bytes) else value


def body_of(message) -> str | None:
    plain = decode(message.plain_text_body)
    if plain:
        return plain.strip()
    rich = decode(message.html_body)
    return html_to_text(rich) if rich else None


def email_exhibit_id(message_id: str) -> str:
    """Same id scheme as build_manifest_cfreds.py, so rows join on exhibit_id."""
    return "cf_" + hashlib.sha1(f"email|{message_id}".encode("utf-8")).hexdigest()[:12]


def live_messages(ost: Path) -> list[dict]:
    store = pypff.file()
    store.open(str(ost))
    rows: list[dict] = []

    def walk(folder, path: str) -> None:
        here = f"{path}/{folder.name or ''}"
        for i in range(folder.number_of_sub_messages):
            m = folder.get_sub_message(i)
            sent = m.client_submit_time or m.delivery_time
            rows.append({
                "message_id": str(m.identifier),
                "exhibit_id": email_exhibit_id(str(m.identifier)),
                "folder": here.rsplit("/", 1)[-1],
                "subject": decode(m.subject),
                "sender": decode(m.sender_name),
                "sent_utc": pd.Timestamp(sent).tz_localize("UTC") if sent else pd.NaT,
                "body_text": body_of(m),
                "recovered": False,
                "source": "libpff live item",
            })
        for i in range(folder.number_of_sub_folders):
            walk(folder.get_sub_folder(i), here)

    walk(store.get_root_folder(), "")
    store.close()
    return rows


def read_header(headers: str, key: str) -> str | None:
    match = re.search(rf"^{key}:\s*(.+)$", headers, flags=re.MULTILINE)
    return match.group(1).strip() if match else None


def recovered_messages(folder: Path) -> list[dict]:
    rows: list[dict] = []
    for msg_dir in sorted(p for p in folder.rglob("Message*") if p.is_dir()):
        headers = (msg_dir / "OutlookHeaders.txt").read_text(errors="replace") if (msg_dir / "OutlookHeaders.txt").exists() else ""
        if (msg_dir / "Message.txt").exists():
            body = (msg_dir / "Message.txt").read_text(errors="replace").strip()
        elif (msg_dir / "Message.html").exists():
            body = html_to_text((msg_dir / "Message.html").read_text(errors="replace"))
        else:
            body = None
        sent = read_header(headers, "Client submit time") or read_header(headers, "Delivery time")
        sent_ts = pd.to_datetime(sent.replace(" UTC", ""), format="%b %d, %Y %H:%M:%S.%f", errors="coerce") if sent else pd.NaT
        recipients = (msg_dir / "Recipients.txt").read_text(errors="replace") if (msg_dir / "Recipients.txt").exists() else ""
        rows.append({
            "message_id": f"recovered:{msg_dir.name}",
            "exhibit_id": email_exhibit_id(f"recovered:{msg_dir.name}"),
            "folder": "recovered",
            "subject": read_header(headers, "Subject"),
            "sender": read_header(headers, "Sender name"),
            "recipients": read_header(recipients, "Display name"),
            "sent_utc": sent_ts.tz_localize("UTC") if pd.notna(sent_ts) else pd.NaT,
            "body_text": body,
            "recovered": True,
            "source": "pffexport -m all recovered item",
        })
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ost", type=Path, default=Path("data/extracted/cfreds/iaman.informant@nist.gov.ost"))
    ap.add_argument("--recovered", type=Path, default=None, help="pffexport <prefix>.recovered folder")
    ap.add_argument("--out", type=Path, default=Path("data/extracted/cfreds/emails_full.csv"))
    args = ap.parse_args()
    rows = live_messages(args.ost)
    if args.recovered:
        rows += recovered_messages(args.recovered)
    df = pd.DataFrame(rows).sort_values("sent_utc")
    df.to_csv(args.out, index=False)
    print(df[["folder", "subject", "sent_utc", "recovered"]].to_string(index=False))
    print(f"messages: {len(df)}, with body: {df['body_text'].notna().sum()}, recovered: {df['recovered'].sum()}")


if __name__ == "__main__":
    main()
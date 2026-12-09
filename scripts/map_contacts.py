#!/usr/bin/env python3
"""
Privacy-first contact mapper for Python 9ja Wrapped 2026.

Reads ONLY the saved sender names from python_9ja_chat_2026.txt, matches them
against a local .vcf contacts export in memory, and outputs SHA-256 hashed
phone IDs to contact_hashes.json.

- Unmatched contacts from the .vcf are immediately discarded.
- Raw phone numbers are NEVER printed or written to disk.
"""

import hashlib
import json
import quopri
import re
import sys
import unicodedata
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CHAT_PATH = REPO_ROOT / "raw" / "python_9ja_chat_2026.txt"
OUT_PATH = REPO_ROOT / "config" / "contact_hashes.json"
SALT = "p9ja-wrapped-2026"

TS_RE = re.compile(
    r"^[\u200e\u200f\ufeff]*(\d{1,2})/(\d{1,2})/(\d{2}),\s+(\d{1,2}:\d{2})\s+-\s+(.*)$"
)


def normalize_name(name: str) -> str:
    """Normalize Unicode & whitespace for reliable name matching."""
    return " ".join(unicodedata.normalize("NFC", name).strip().split()).casefold()


def normalize_phone(raw: str) -> str:
    """Normalize phone number to E.164-like digits (handles NG 0XXXXXXXXXX and +2340XXXXXXXXXX)."""
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 11 and digits.startswith("0"):
        digits = "234" + digits[1:]
    elif len(digits) == 14 and digits.startswith("2340"):
        digits = "234" + digits[4:]
    return digits


def hash_phone(digits: str) -> str:
    return hashlib.sha256(f"{SALT}:{digits}".encode("utf-8")).hexdigest()


def extract_saved_senders(chat_path: Path) -> list[str]:
    names = set()
    with chat_path.open("r", encoding="utf-8") as f:
        for line in f:
            m = TS_RE.match(line.rstrip("\r\n"))
            if m and ": " in m.group(5):
                sender = m.group(5).split(": ", 1)[0]
                if not sender.startswith("+"):
                    names.add(sender)
    return sorted(names)


def decode_vcard_value(params: str, value: str) -> str:
    if "QUOTED-PRINTABLE" in params.upper():
        try:
            return quopri.decodestring(value.encode("utf-8")).decode("utf-8", errors="replace")
        except Exception:
            return value
    return value


def parse_vcf(vcf_path: Path) -> list[tuple[str, list[str]]]:
    """Parse vCard 2.1/3.0/4.0 into list of (full_name, [normalized_digits...])."""
    raw_lines = vcf_path.read_text(encoding="utf-8", errors="replace").splitlines()

    # Unfold folded lines (RFC 2425 / 6350 + quoted-printable soft breaks)
    unfolded: list[str] = []
    for line in raw_lines:
        if line.startswith((" ", "\t")) and unfolded:
            unfolded[-1] += line[1:]
        elif unfolded and unfolded[-1].endswith("=") and "QUOTED-PRINTABLE" in unfolded[-1].upper():
            unfolded[-1] = unfolded[-1][:-1] + line
        else:
            unfolded.append(line)

    contacts: list[tuple[str, list[str]]] = []
    in_card = False
    fn = ""
    n_fallback = ""
    phones: list[str] = []

    for line in unfolded:
        upper = line.strip().upper()
        if upper == "BEGIN:VCARD":
            in_card = True
            fn = ""
            n_fallback = ""
            phones = []
            continue
        if upper == "END:VCARD":
            if in_card:
                display = (fn or n_fallback).strip()
                if display and phones:
                    contacts.append((display, sorted(set(phones))))
            in_card = False
            continue
        if not in_card or ":" not in line:
            continue

        prop_part, value = line.split(":", 1)
        prop_name = prop_part.split(";", 1)[0].upper()
        # Strip vCard group prefix like item1.TEL
        if "." in prop_name:
            prop_name = prop_name.split(".", 1)[1]

        if prop_name == "FN":
            fn = decode_vcard_value(prop_part, value).strip()
        elif prop_name == "N" and not n_fallback:
            parts = [p.strip() for p in decode_vcard_value(prop_part, value).split(";")]
            # N format: Family;Given;Additional;Prefix;Suffix
            ordered = [p for p in (parts[1:2] + parts[2:3] + parts[0:1]) if p]
            n_fallback = " ".join(ordered)
        elif prop_name == "TEL":
            digits = normalize_phone(value)
            if len(digits) >= 7:
                phones.append(digits)

    return contacts


def fill_interactive() -> None:
    """Interactively hash missing contacts into contact_hashes.json without saving raw numbers."""
    if not OUT_PATH.is_file():
        print(f"Error: {OUT_PATH} not found. Run with your .vcf file(s) first.")
        sys.exit(1)

    data = json.loads(OUT_PATH.read_text(encoding="utf-8"))
    unmatched = list(data.get("unmatched_saved_senders", []))
    matched_contacts: dict[str, list[str]] = data.get("matched_contacts", {})
    hash_to_name: dict[str, str] = data.get("hash_to_name", {})

    skip_auto = {"Meta AI", "Unknown"}
    remaining = []
    print("Paste phone number(s) (comma-separated if multiple), '=Existing Name' to copy hashes, or Enter to skip:\n")

    for name in unmatched:
        if name in skip_auto:
            remaining.append(name)
            continue
        raw = input(f"  {name}: ").strip()
        if not raw:
            remaining.append(name)
            continue
        if raw.startswith("="):
            ref = raw[1:].strip()
            if ref in matched_contacts:
                matched_contacts[name] = list(matched_contacts[ref])
                print(f"    -> linked to {ref} ({len(matched_contacts[name])} hash(es))")
            else:
                print(f"    -> '{ref}' not found in matched_contacts; keeping unmatched.")
                remaining.append(name)
            continue

        hashes = []
        for part in raw.split(","):
            digits = normalize_phone(part)
            if len(digits) >= 7:
                hashes.append(hash_phone(digits))
        if hashes:
            matched_contacts[name] = sorted(set(hashes))
            for h in hashes:
                hash_to_name[h] = name
            print(f"    -> hashed & saved ({len(hashes)} ID(s))")
        else:
            print("    -> invalid number; keeping unmatched.")
            remaining.append(name)

    data["matched_contacts"] = dict(sorted(matched_contacts.items()))
    data["hash_to_name"] = dict(sorted(hash_to_name.items()))
    data["unmatched_saved_senders"] = remaining
    data["matched_count"] = len(matched_contacts)
    OUT_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nDone! Now matched: {len(matched_contacts)} / {data['total_saved_senders']}. Updated {OUT_PATH}")


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python3 map_contacts.py /path/to/contacts1.vcf [/path/to/contacts2.vcf ...]")
        print("  python3 map_contacts.py --fill   (interactively hash any remaining unmatched names)")
        sys.exit(1)

    if sys.argv[1] == "--fill":
        fill_interactive()
        return

    vcf_paths = [Path(arg).expanduser().resolve() for arg in sys.argv[1:]]
    for vcf_path in vcf_paths:
        if not vcf_path.is_file():
            print(f"Error: VCF file not found: {vcf_path}")
            sys.exit(1)

    saved_senders = extract_saved_senders(CHAT_PATH)
    vcf_contacts: list[tuple[str, list[str]]] = []
    for vcf_path in vcf_paths:
        parsed = parse_vcf(vcf_path)
        print(f"Loaded {len(parsed):,} contacts with phone numbers from {vcf_path.name}")
        vcf_contacts.extend(parsed)

    # Index VCF by normalized name (discarding everything not in our allowlist)
    allowlist = {normalize_name(name): name for name in saved_senders}
    matched_contacts: dict[str, list[str]] = {}
    hash_to_name: dict[str, str] = {}

    for vcf_name, phone_list in vcf_contacts:
        key = normalize_name(vcf_name)
        if key in allowlist:
            chat_name = allowlist[key]
            hashes = [hash_phone(p) for p in phone_list]
            existing = set(matched_contacts.get(chat_name, []))
            existing.update(hashes)
            matched_contacts[chat_name] = sorted(existing)
            for h in hashes:
                hash_to_name[h] = chat_name

    unmatched = [name for name in saved_senders if name not in matched_contacts]

    result = {
        "salt": SALT,
        "hash_algorithm": "sha256",
        "normalization": "digits_only_ng_0_to_234",
        "matched_count": len(matched_contacts),
        "total_saved_senders": len(saved_senders),
        "matched_contacts": dict(sorted(matched_contacts.items())),
        "hash_to_name": dict(sorted(hash_to_name.items())),
        "unmatched_saved_senders": unmatched,
    }

    OUT_PATH.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Matched {len(matched_contacts)} / {len(saved_senders)} saved chat senders.")
    print(f"Total unique hashed phone IDs written: {len(hash_to_name)}")
    print(f"Saved to: {OUT_PATH}")
    if unmatched:
        print(f"\nUnmatched saved senders ({len(unmatched)}):")
        vcf_unique_names = sorted({name for name, _ in vcf_contacts})
        for name in unmatched:
            # Safe partial check: look for VCF names sharing a distinctive word (>=4 chars)
            tokens = [t for t in re.findall(r"[a-z0-9]{4,}", normalize_name(name)) if t not in {"dev", "python", "nigeria", "gemini"}]
            candidates = []
            if tokens:
                for vn in vcf_unique_names:
                    vn_norm = normalize_name(vn)
                    if any(t in vn_norm for t in tokens):
                        candidates.append(vn)
            hint = f"  (close in VCF: {', '.join(candidates[:4])})" if candidates else ""
            print(f"  - {name}{hint}")


if __name__ == "__main__":
    main()

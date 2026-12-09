# Python 9ja Wrapped 2026 — Data & Insights

**Theme:** `2026: Final Commits`  
**Date Range:** `2026-01-01` → `2026-12-05` (339 active days, 53,641 user messages, 450 active speakers)

This repository contains the privacy-safe, precomputed static JSON bundle (`dist_data/`), schema specification, and reproducible Python pipeline powering **Python 9ja Wrapped 2026**.

## Repository Layout

```text
├── DATA_SCHEMA_FOR_LOULOU.md   # Frontend contract, lookup hashing & edge cases
├── dist_data/                  # Ready-to-serve static JSON bundle
│   ├── global.json             # Community stats, lore, Hall of Fame, Top 10
│   └── members/<sha256>.json   # Per-member personal Wrapped stories (446 files)
├── config/
│   ├── contact_hashes.json     # Salted SHA-256 lookup IDs + display names (zero raw numbers)
│   └── curated_moments.json    # Stage 2 curated standout moments for active regulars
├── scripts/
│   ├── map_contacts.py         # Privacy-first local VCF -> salted SHA-256 mapper
│   └── build_wrapped_data.py   # End-to-end static JSON bundle generator
└── raw/                        # Gitignored — holds local python_9ja_chat_2026.txt only
```

## Privacy Guarantees

- **Zero raw phone numbers** in Git or `dist_data/` — every lookup uses `sha256("p9ja-wrapped-2026:" + normalized_digits)`.
- **Zero raw chat logs** in Git — `raw/`, `*.txt`, `*.zip`, `*.vcf`, and `stage1_candidates.json` are gitignored.
- **Per-member isolation** — each member's personal stats live in their own `<sha256>.json` file.

## Rebuilding `dist_data/`

Place the filtered 2026 WhatsApp export at `raw/python_9ja_chat_2026.txt` and run:

```bash
python3 scripts/build_wrapped_data.py
```

See [`DATA_SCHEMA_FOR_LOULOU.md`](./DATA_SCHEMA_FOR_LOULOU.md) for the complete frontend integration guide.

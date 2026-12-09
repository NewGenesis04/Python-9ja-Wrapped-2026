# Python 9ja Wrapped 2026 — Frontend Data Bundle & Schema Spec

**Theme:** `2026: Final Commits`  
**Date Range:** `2026-01-01` → `2026-12-05`  
**Bundle Location:** `dist_data/`

All data is **precomputed, static, UI-agnostic JSON** — zero heavy math, zero raw chat logs, and zero raw phone numbers ever touch the frontend.

---

## 1. Static File Layout

```text
dist_data/
├── global.json                 # ~11 KB — load once on boot
└── members/
    └── <sha256>.json           # ~3–5 KB per member — fetch on-demand after phone lookup
```

- **Host anywhere** (Vercel, Netlify, Cloudflare Pages, GitHub Pages) by copying `dist_data/` into `public/data/`.
- **Multi-number members** (e.g., LouLou, Obi Madu) already have identical JSON written under *both* of their phone hashes — no special-casing needed.
- **404 = Silent Observer:** If `fetch('/data/members/<hash>.json')` returns `404`, render `global.lurker_fallback`.

---

## 2. Phone Number Lookup (5-Line Client Hashing)

Normalize the user's input to match the Python pipeline exactly, then SHA-256 hash with the salt from `global.meta.salt` (`"p9ja-wrapped-2026"`):

```ts
export function normalizePhone(raw: string): string {
  let digits = raw.replace(/\D/g, "");
  // Nigerian local format: 0803... -> 234803...
  if (digits.length === 11 && digits.startsWith("0")) {
    digits = "234" + digits.slice(1);
  }
  // Accidental leading zero after country code: +234-0915... -> 234915...
  else if (digits.length === 14 && digits.startsWith("2340")) {
    digits = "234" + digits.slice(4);
  }
  return digits;
}

export async function phoneToHash(rawPhone: string, salt = "p9ja-wrapped-2026"): Promise<string> {
  const digits = normalizePhone(rawPhone);
  const data = new TextEncoder().encode(`${salt}:${digits}`);
  const buf = await crypto.subtle.digest("SHA-256", data);
  return Array.from(new Uint8Array(buf))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

// Usage:
const hash = await phoneToHash(userInput, globalData.meta.salt);
const res = await fetch(`/data/members/${hash}.json`);
if (res.status === 404) {
  // Show Silent Observer story using globalData.lurker_fallback
}
const memberData = await res.json();
```

---

## 3. `global.json` Schema

Loaded once on app start. Powers **Chapter 1 (Community)**, **Chapter 3 (Hall of Fame + Top 10)**, and the **Silent Observer** fallback.

```json
{
  "meta": {
    "year": 2026,
    "theme_title": "2026: Final Commits",
    "salt": "p9ja-wrapped-2026",
    "date_range": { "start": "2026-01-01", "end": "2026-12-05" },
    "community_size_approx": 900
  },
  "ch1_community": {
    "total_messages": 53641,
    "active_members": 450,
    "active_days": 339,
    "media_shared": 7665,
    "links_shared": 1902,
    "github_links": 113,
    "edited_messages": 1048,
    "peak_hour": 19,
    "peak_hour_label": "7 PM",
    "loudest_month": { "month": "September", "count": 8913 },
    "loudest_day": { "date": "2026-07-20", "count": 2055 },
    "messages_by_month": [/* 12 ints: Jan..Dec */],
    "messages_by_day": [/* 365 entries (2026-01-01..2026-12-31): int for Jan 1–Dec 5 (339 days), null after Dec 5 */],
    "first_message_of_2026": {
      "date": "2026-01-01",
      "time": "00:01",
      "sender": "LouLou",
      "text": "I dropped the first message of the year 2024, 2025, and now 2026"
    },
    "group_name_history": [
      { "date": "2026-01-01", "from": "Python 9ja v2026.0-beta 🎉", "to": "Python 9ja General" },
      { "date": "2026-12-01", "from": "Python 9ja General", "to": "2026 Final Commits" }
    ],
    "explosions": [
      { "date": "2026-07-20", "count": 2055, "headline": "...", "recap": "..." },
      { "date": "2026-08-20", "count": 1299, "headline": "...", "recap": "..." },
      { "date": "2026-01-14", "count": 621,  "headline": "...", "recap": "..." }
    ],
    "cultural_dna": {
      "ai_models":   [{ "name": "Claude", "mentions": 493 }],
      "top_domains": [{ "domain": "x.com", "count": 558 }],
      "top_slang":   [{ "term": "na", "count": 2065 }],
      "top_emojis":  [{ "emoji": "😂", "count": 4056 }]
    }
  },
  "ch3_hall_of_fame": [
    {
      "award": "Longest Daily Streak",
      "winner": "NewGenesis 😎",
      "stat": "70 consecutive days",
      "blurb": "..."
    }
  ],
  "ch3_top10": [
    {
      "rank": 1,
      "display_name": "NewGenesis 😎",
      "archetype": "The Community Pillar",
      "messages": 7621,
      "pct_of_top": 100.0
    }
  ],
  "lurker_fallback": {
    "archetype": "The Silent Observer",
    "tagline": "...",
    "reasons": ["..."]
  }
}
```

---

## 4. `members/<sha256>.json` Schema

Fetched on demand after phone lookup. Powers **Chapter 2 (Footprint + Chat Mate)**, **Chapter 3 (Personal Identity + Pinned Rank)**, **Chapter 4 (Timeline & Receipts)**, and **Chapter 5 (9:16 Flex Card)**.

```json
{
  "id": "<sha256>",
  "display_name": "macmkboy",
  "is_named": true,
  "ch2_footprint": {
    "messages": 1383,
    "active_days": 146,
    "longest_streak": 14,
    "busiest_month": { "month": "September", "count": 290 },
    "rank": 10,
    "total_active_members": 450,
    "percentile_label": "Top 5% of Python 9ja",
    "in_top_10": true,
    "peak_hour": 19,
    "peak_hour_label": "7 PM",
    "night_owl_pct": 5.6,
    "early_bird_pct": 14.2,
    "links_shared": 49,
    "github_links": 10,
    "media_shared": 112,
    "chat_revivals": 12,
    "edited_messages": 61,
    "messages_by_month": [/* 12 ints: Jan..Dec */],
    "messages_by_day": [/* 365 entries (2026-01-01..2026-12-31): int for Jan 1–Dec 5 (339 days), null after Dec 5 */]
  },
  "ch2_chat_mate": {
    "has_mate": true,
    "quiz_ready": true,
    "top_mate": {
      "name": "Obi Madu",
      "back_and_forths": 133,
      "mentions": 5,
      "is_mutual": false
    },
    "top_3": [
      { "rank": 1, "name": "Obi Madu", "back_and_forths": 133, "mentions": 5, "score_pct": 100 },
      { "rank": 2, "name": "Ebuka Gaus", "back_and_forths": 88, "mentions": 2, "score_pct": 77 },
      { "rank": 3, "name": "NewGenesis 😎", "back_and_forths": 72, "mentions": 3, "score_pct": 63 }
    ],
    "quiz_options": [
      { "name": "Ebuka Gaus", "is_top1": false, "rank": 2, "back_and_forths": 88, "score_pct": 77 },
      { "name": "Obi Madu", "is_top1": true, "rank": 1, "back_and_forths": 133, "score_pct": 100 },
      { "name": "Ada", "is_top1": false, "rank": null, "back_and_forths": 12, "score_pct": 0 },
      { "name": "NewGenesis 😎", "is_top1": false, "rank": 3, "back_and_forths": 72, "score_pct": 63 }
    ]
  },
  "ch3_identity": {
    "archetype": "The Link Plug",
    "tagline": "Always dropping repos, tools, and alpha before anyone else.",
    "reasons": [
      "Dropped 49 links (10 GitHub repos)",
      "Peak sharing hour: 7 PM"
    ]
  },
  "ch4_timeline": {
    "day_one": {
      "date": "2026-01-02",
      "time": "08:14",
      "text": "..."
    },
    "standout_moments": [
      {
        "type": "project",
        "date": "2026-12-02",
        "label": "Shipped a Build",
        "text": "Check in actions for my latest build",
        "url": "https://github.com/pyth0nkod3r/rikkahub-agent"
      }
    ]
  },
  "ch5_flex_card": {
    "display_name": "macmkboy",
    "archetype": "The Link Plug",
    "headline_stats": [
      { "label": "RANK", "value": "#10 of 450" },
      { "label": "MESSAGES", "value": "1,383" },
      { "label": "ACTIVE DAYS", "value": "146" },
      { "label": "CHAT MATE", "value": "Obi Madu" }
    ]
  }
}
```

---

## 5. Frontend Edge-Case Rules (Zero Guesswork)

| Field | Condition | Recommended Frontend Behavior |
| :--- | :--- | :--- |
| `is_named` | `false` (`display_name` is `"Member ••••XXXX"`) | Offer an optional text input on Chapter 5 so the user can type their own name onto the 9:16 PNG Flex Card before exporting. |
| `ch2_footprint.in_top_10` | `false` | On the Chapter 3 Top 10 leaderboard, pin the user's own rank row (`ch2_footprint.rank`, `ch2_footprint.messages`) below `#10`. |
| `ch2_chat_mate` | `quiz_ready === true` | Supports **either** an interactive 4-choice quiz (using `quiz_options`, checking `is_top1` on tap, then dropping `rank === null`) **or** a direct Reveal card (using `top_mate` & `top_3`). |
| `ch2_chat_mate` | `has_mate === true && !quiz_ready` | Skip quiz; show direct Reveal card using `top_mate`. |
| `ch2_chat_mate` | `has_mate === false` | Show Lone Wolf fallback. |
| `ch4_timeline.standout_moments` | `[]` (empty array) | Auto-skip the Standout Moments slide and jump straight to Chapter 5. |
| HTTP `404` on member fetch | Number not in 2026 speakers | Render the Silent Observer flow using `global.lurker_fallback` (with Chapter 1 community stats still shown!). |

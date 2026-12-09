#!/usr/bin/env python3
"""
Python 9ja Wrapped 2026 — Data & Insights Pipeline
Generates static, privacy-safe, precomputed JSON for the frontend:
  dist_data/
    ├── global.json
    └── members/
        └── <sha256>.json

Also exports stage1_candidates.json for optional Stage 2 semantic curation
(if curated_moments.json exists in the Wrapped directory, it is merged in).
"""

import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = REPO_ROOT / "raw"
CONFIG_DIR = REPO_ROOT / "config"
CHAT_PATH = RAW_DIR / "python_9ja_chat_2026.txt"
HASHES_PATH = CONFIG_DIR / "contact_hashes.json"
CURATED_PATH = CONFIG_DIR / "curated_moments.json"
CANDIDATES_PATH = RAW_DIR / "stage1_candidates.json"
DIST_DIR = REPO_ROOT / "dist_data"

YEAR = 2026
EXPORT_END_DATE = "2026-12-05"
EXPORT_DAYS = (date.fromisoformat(EXPORT_END_DATE) - date(YEAR, 1, 1)).days + 1  # 339 days
MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]

TS_RE = re.compile(
    r"^[\u200e\u200f\ufeff]*(\d{1,2})/(\d{1,2})/(\d{2}),\s+(\d{1,2}):(\d{2})\s+-\s+(.*)$"
)
MENTION_RE = re.compile(r"@\u2068([^\u2069]+)\u2069")
URL_RE = re.compile(r"https?://[^\s<>\"']+")
EMOJI_RE = re.compile(
    "[\U0001F300-\U0001F64F\U0001F680-\U0001F6FF\U0001F900-\U0001F9FF"
    "\U0001FA70-\U0001FAFF\u2600-\u26FF\u2700-\u27BF]"
)
SKIN_TONES = {"🏻", "🏼", "🏽", "🏾", "🏿"}

PROJECT_DOMAIN_RE = re.compile(
    r"https?://(?:www\.)?(?:github\.com|gitlab\.com|huggingface\.co|pypi\.org|npmjs\.com|"
    r"[^\s/]+\.(?:vercel\.app|netlify\.app|onrender\.com|railway\.app|pages\.dev|fly\.dev|streamlit\.app|hf\.space))",
    re.I,
)
SELF_WORK_RE = re.compile(
    r"\b(i built|i made|i created|i shipped|i deployed|i'm building|working on (?:a|an|my)|"
    r"my (?:app|project|repo|build|bot|api|tool|site|portfolio|package|cli|agent)|"
    r"check out my|latest build|just launched|just shipped|just deployed)\b",
    re.I,
)
TECH_RE = re.compile(
    r"\b(python|django|fastapi|flask|ai|llm|agent|agents|claude|gemini|gpt|deepseek|kimi|"
    r"docker|kubernetes|linux|git|github|api|backend|frontend|sql|postgres|sqlite|redis|"
    r"rust|golang|typescript|react|deploy|server|code|model|open.?source|repo|startup|"
    r"architecture|prod|production|bug|debug|database|cloud|aws|scrape|scraping|pipeline)\b",
    re.I,
)

# Context-aware AI model family patterns
AI_CONTEXT_RE = re.compile(
    r"\b(ai|llm|model|models|prompt|token|tokens|coding|code|agent|benchmark|api|sub|"
    r"subscription|reasoning|context|google|anthropic|openai|gemini|claude|gpt|deepseek|kimi|grok)\b",
    re.I,
)
AI_FAMILIES = {
    "Claude": {
        "strict": [r"\bclaude\b", r"\bopus\b", r"\bsonnet\b", r"\bhaiku\b"],
        "context": [],
    },
    "ChatGPT / GPT": {
        "strict": [r"\bchatgpt\b", r"\bgpt(?:[-\s]?\d[\w.-]*)?\b", r"\bcodex\b"],
        "context": [r"\bastra\b", r"\bsol\b"],
    },
    "Gemini": {
        "strict": [r"\bgemini\b", r"\b3\.8\s*flash\b", r"\bgemini\s*\d"],
        "context": [r"\bflash\b", r"\bneon\b", r"\bhydrogen\b", r"\bargon\b", r"\bcarbon\b"],
    },
    "DeepSeek": {"strict": [r"\bdeepseek\b"], "context": []},
    "Kimi": {"strict": [r"\bkimi\b"], "context": []},
    "Grok": {"strict": [r"\bgrok\b"], "context": []},
}

SLANG_TERMS = [
    "na", "dey", "sha", "abeg", "una", "boss", "omo", "sef", "wetin",
    "abi", "chief", "bruh", "senior", "oga", "wahala", "shey", "chai", "skill issue",
]

ARCHETYPES = {
    "The Community Pillar": {
        "tagline": "The group chat literally runs on your energy.",
    },
    "The Necromancer": {
        "tagline": "You refuse to let the group chat flatline.",
    },
    "The Link Plug": {
        "tagline": "Always dropping repos, tools, and alpha before anyone else.",
    },
    "The Thinkpiece Author": {
        "tagline": "Why send 3 words when a structured thesis hits harder?",
    },
    "The 2 AM Debugger": {
        "tagline": "Peak clarity hits after midnight when everyone else is asleep.",
    },
    "The Morning Standup": {
        "tagline": "First in the chat while Lagos is still waking up.",
    },
    "The Meme Merchant": {
        "tagline": "Communicates fluently in screenshots, stickers, and vibes.",
    },
    "The Rapid-Fire Menace": {
        "tagline": "Fast fingers, quick replies, zero hesitation in any debate.",
    },
    "The Curious Builder": {
        "tagline": "Asking the sharp questions that move the thread forward.",
    },
    "The Quiet Contributor": {
        "tagline": "Low noise, high signal — you speak when it actually counts.",
    },
}


def normalize_phone(raw: str) -> str:
    d = re.sub(r"\D", "", raw)
    if len(d) == 11 and d.startswith("0"):
        d = "234" + d[1:]
    elif len(d) == 14 and d.startswith("2340"):
        d = "234" + d[4:]
    return d


def hash_phone(salt: str, digits: str) -> str:
    return hashlib.sha256(f"{salt}:{digits}".encode("utf-8")).hexdigest()


def clean_saved_name(raw_name: str, overrides: dict[str, str]) -> str:
    if raw_name in overrides:
        return overrides[raw_name]
    name = raw_name.strip()
    # Strip trailing "Python Dev" or "Dev" shorthand
    name = re.sub(r"\s+Python\s+Dev$", "", name, flags=re.I)
    name = re.sub(r"\s+Dev$", "", name, flags=re.I)
    # Clean email-style saved name like habeebbabasulaiman@gmail
    if "@gmail" in name.lower():
        name = name.split("@", 1)[0]
    return name.strip()


def format_hour(h: int) -> str:
    if h == 0:
        return "12 AM"
    if h < 12:
        return f"{h} AM"
    if h == 12:
        return "12 PM"
    return f"{h - 12} PM"


def day_of_year_index(dt: datetime) -> int:
    return (dt.date() - date(YEAR, 1, 1)).days


def longest_streak(day_set: set[str]) -> int:
    if not day_set:
        return 0
    ds = sorted(datetime.strptime(d, "%Y-%m-%d").date() for d in day_set)
    best = cur = 1
    for i in range(1, len(ds)):
        if (ds[i] - ds[i - 1]).days == 1:
            cur += 1
            if cur > best:
                best = cur
        else:
            cur = 1
    return best


def percentile_label(rank: int, total: int) -> str:
    pct = (rank / total) * 100.0
    if pct <= 1.0:
        return "Top 1% of Python 9ja"
    if pct <= 5.0:
        return "Top 5% of Python 9ja"
    if pct <= 10.0:
        return "Top 10% of Python 9ja"
    if pct <= 25.0:
        return "Top 25% of Python 9ja"
    if pct <= 50.0:
        return "Top 50% of Python 9ja"
    return f"Rank #{rank} of {total}"


def main():
    cfg = json.loads(HASHES_PATH.read_text(encoding="utf-8"))
    salt = cfg["salt"]
    h2n: dict[str, str] = cfg.get("hash_to_name", {})
    matched_contacts: dict[str, list[str]] = cfg.get("matched_contacts", {})
    aliases: dict[str, str] = cfg.get("aliases", {})
    ignored: set[str] = set(cfg.get("ignored_senders", []))
    overrides: dict[str, str] = cfg.get("display_names", {})

    curated_moments = {}
    if CURATED_PATH.exists():
        curated_moments = json.loads(CURATED_PATH.read_text(encoding="utf-8"))
        print(f"Loaded curated moments for {len(curated_moments)} members from {CURATED_PATH.name}")

    # 1. Parse raw chat lines
    raw_messages = []
    system_events = []
    cur = None
    with CHAT_PATH.open("r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.rstrip("\r\n")
            m = TS_RE.match(line)
            if m:
                if cur:
                    if cur["is_system"]:
                        system_events.append(cur)
                    else:
                        raw_messages.append(cur)
                d, mo, y, h, mi, rest = m.groups()
                dt = datetime(2000 + int(y), int(mo), int(d), int(h), int(mi))
                if ": " in rest:
                    s_raw, text = rest.split(": ", 1)
                    cur = {
                        "dt": dt,
                        "date": dt.strftime("%Y-%m-%d"),
                        "time": dt.strftime("%H:%M"),
                        "month_idx": dt.month - 1,
                        "day_idx": day_of_year_index(dt),
                        "hour": dt.hour,
                        "sender_raw": s_raw,
                        "text": text,
                        "is_system": False,
                    }
                else:
                    cur = {
                        "dt": dt,
                        "date": dt.strftime("%Y-%m-%d"),
                        "text": rest,
                        "is_system": True,
                    }
            elif cur is not None:
                cur["text"] += "\n" + line
    if cur:
        if cur["is_system"]:
            system_events.append(cur)
        else:
            raw_messages.append(cur)

    # 2. First pass: discover high-confidence @~PushName -> unsaved phone hash mappings
    #    (strictly for unsaved numbers that aren't already in hash_to_name)
    push_cooccur = defaultdict(Counter)
    push_totals = Counter()
    for i, m in enumerate(raw_messages):
        ments = [x for x in MENTION_RE.findall(m["text"]) if x.startswith("~")]
        for pm in ments:
            if pm in aliases:
                continue
            push_totals[pm] += 1
            seen_hashes = set()
            for j in range(max(0, i - 4), min(len(raw_messages), i + 10)):
                if j == i:
                    continue
                other = raw_messages[j]
                if not other["sender_raw"].startswith("+"):
                    continue
                if abs((other["dt"] - m["dt"]).total_seconds()) <= 900:
                    oh = hash_phone(salt, normalize_phone(other["sender_raw"]))
                    if oh not in h2n and oh not in seen_hashes:
                        push_cooccur[pm][oh] += 1
                        seen_hashes.add(oh)

    inferred_push_names: dict[str, str] = {}
    used_hashes = set()
    for pm, total in push_totals.most_common():
        if total < 5:
            continue
        cands = push_cooccur[pm].most_common(2)
        if not cands:
            continue
        top_h, top_c = cands[0]
        second_c = cands[1][1] if len(cands) > 1 else 0
        # High-confidence criteria: >= 5 co-occurrences, >= 35% of mentions, and clearly ahead of #2
        if top_c >= 5 and (top_c / total) >= 0.35 and top_c >= second_c * 1.4 and top_h not in used_hashes:
            inferred_push_names[top_h] = pm.lstrip("~").strip()
            used_hashes.add(top_h)

    print(f"Inferred {len(inferred_push_names)} high-confidence @~PushNames for unsaved members.")

    # 3. Canonicalize every sender -> member_id (primary lookup hash or slug for unmatched saved)
    member_hashes: dict[str, set[str]] = defaultdict(set)
    member_display: dict[str, str] = {}
    member_is_named: dict[str, bool] = {}

    def resolve_sender(raw: str) -> tuple[str | None, str | None]:
        """Returns (canonical_key, display_name) or (None, None) if ignored."""
        if raw.startswith("+"):
            digits = normalize_phone(raw)
            h = hash_phone(salt, digits)
            if h in h2n:
                canon = h2n[h]
                if canon in ignored:
                    return None, None
                disp = clean_saved_name(canon, overrides)
                member_hashes[canon].add(h)
                for extra_h in matched_contacts.get(canon, []):
                    member_hashes[canon].add(extra_h)
                member_display[canon] = disp
                member_is_named[canon] = True
                return canon, disp
            # Unsaved member not in contact_hashes
            canon = h
            member_hashes[canon].add(h)
            if h in inferred_push_names:
                member_display[canon] = inferred_push_names[h]
                member_is_named[canon] = True
            else:
                member_display[canon] = f"Member ••••{digits[-4:]}" if len(digits) >= 4 else "Member"
                member_is_named[canon] = False
            return canon, member_display[canon]
        else:
            canon = aliases.get(raw, raw)
            if canon in ignored:
                return None, None
            disp = clean_saved_name(canon, overrides)
            for h in matched_contacts.get(canon, []):
                member_hashes[canon].add(h)
            member_display[canon] = disp
            member_is_named[canon] = True
            return canon, disp

    # Also resolve mention target strings -> canonical_key
    push_name_to_hash = {name.lower(): h for h, name in inferred_push_names.items()}
    saved_lower_to_canon = {}
    for canon in list(matched_contacts.keys()) + list(aliases.values()):
        saved_lower_to_canon[canon.lower()] = canon
        saved_lower_to_canon[clean_saved_name(canon, overrides).lower()] = canon

    messages = []
    for m in raw_messages:
        canon, disp = resolve_sender(m["sender_raw"])
        if canon is None:
            continue
        m["member_key"] = canon
        m["display_name"] = disp
        messages.append(m)

    def resolve_mention_target(raw_ment: str) -> str | None:
        if "meta ai" in raw_ment.lower():
            return None
        if raw_ment in aliases:
            canon = aliases[raw_ment]
            return None if canon in ignored else canon
        if raw_ment.startswith("~"):
            stripped = raw_ment.lstrip("~").strip().lower()
            if stripped in push_name_to_hash:
                return push_name_to_hash[stripped]
            if stripped in saved_lower_to_canon:
                return saved_lower_to_canon[stripped]
            return None
        low = raw_ment.lower()
        if low in saved_lower_to_canon:
            canon = saved_lower_to_canon[low]
            return None if canon in ignored else canon
        return None

    # 4. Compute global & per-member metrics
    global_by_month = [0] * 12
    global_by_day = [0] * EXPORT_DAYS + [None] * (365 - EXPORT_DAYS)
    global_media = 0
    global_links = 0
    global_github = 0
    global_edits = 0
    global_hours = Counter()
    ai_family_counts = Counter()
    slang_counts = Counter()
    emoji_counts = Counter()
    domain_counts = Counter()
    day_counts = Counter()

    mstats = defaultdict(lambda: {
        "messages": 0,
        "text_msgs": 0,
        "words": 0,
        "media": 0,
        "links": 0,
        "github": 0,
        "edits": 0,
        "deletes": 0,
        "questions": 0,
        "night": 0,
        "early": 0,
        "revivals": 0,
        "hours": Counter(),
        "by_month": [0] * 12,
        "by_day": [0] * EXPORT_DAYS + [None] * (365 - EXPORT_DAYS),
        "days": set(),
        "day_one": None,
    })

    prev_dt = None
    for m in messages:
        mk = m["member_key"]
        st = mstats[mk]
        st["messages"] += 1
        st["by_month"][m["month_idx"]] += 1
        if 0 <= m["day_idx"] < EXPORT_DAYS:
            st["by_day"][m["day_idx"]] += 1
            global_by_day[m["day_idx"]] += 1
        global_by_month[m["month_idx"]] += 1
        global_hours[m["hour"]] += 1
        day_counts[m["date"]] += 1

        st["days"].add(m["date"])
        st["hours"][m["hour"]] += 1
        if 0 <= m["hour"] <= 4:
            st["night"] += 1
        if 5 <= m["hour"] <= 8:
            st["early"] += 1
        if prev_dt and (m["dt"] - prev_dt) >= timedelta(hours=6):
            st["revivals"] += 1
        prev_dt = m["dt"]

        t = m["text"]
        if t == "<Media omitted>":
            st["media"] += 1
            global_media += 1
        elif "This message was deleted" in t or "You deleted this message" in t:
            st["deletes"] += 1
        else:
            st["text_msgs"] += 1
            clean_t = t.replace("<This message was edited>", "").strip()
            if st["day_one"] is None and clean_t:
                st["day_one"] = {
                    "date": m["date"],
                    "time": m["time"],
                    "text": clean_t[:280],
                }
            st["words"] += len(clean_t.split())
            if "<This message was edited>" in t:
                st["edits"] += 1
                global_edits += 1
            if "?" in clean_t:
                st["questions"] += 1

            urls = URL_RE.findall(clean_t)
            if urls:
                st["links"] += len(urls)
                global_links += len(urls)
                for u in urls:
                    uc = u.rstrip(".,)!?;:")
                    if "github.com" in uc.lower():
                        st["github"] += 1
                        global_github += 1
                    dm = re.search(r"https?://(?:www\.)?([^/\s]+)", uc)
                    if dm:
                        dom = dm.group(1).lower()
                        if dom in ("youtu.be", "youtube.com", "m.youtube.com"):
                            dom = "youtube.com"
                        elif dom in ("lnkd.in", "linkedin.com"):
                            dom = "linkedin.com"
                        domain_counts[dom] += 1

            # Emojis
            for em in EMOJI_RE.findall(clean_t):
                if em not in SKIN_TONES:
                    emoji_counts[em] += 1

            # Cultural DNA: AI families (context-checked for ambiguous terms)
            tl = clean_t.lower()
            has_ai_ctx = bool(AI_CONTEXT_RE.search(tl))
            for fam, pats in AI_FAMILIES.items():
                matched = any(re.search(p, tl) for p in pats["strict"])
                if not matched and has_ai_ctx and pats["context"]:
                    matched = any(re.search(p, tl) for p in pats["context"])
                if matched:
                    ai_family_counts[fam] += 1

            # Slang
            wset = set(re.findall(r"[a-zA-Z0-9]+", tl))
            for term in SLANG_TERMS:
                if " " in term:
                    if term in tl:
                        slang_counts[term] += 1
                elif term in wset:
                    slang_counts[term] += 1

    # Fallback day_one if member only sent media
    for m in messages:
        st = mstats[m["member_key"]]
        if st["day_one"] is None:
            st["day_one"] = {
                "date": m["date"],
                "time": m["time"],
                "text": m["text"][:280],
            }

    # 5. Compute Chat Mate / Reply Buddy scores (turns + ping-pong + @mentions)
    turns = []
    for m in messages:
        if (
            turns
            and turns[-1]["member_key"] == m["member_key"]
            and (m["dt"] - turns[-1]["end"]).total_seconds() <= 180
        ):
            turns[-1]["end"] = m["dt"]
            turns[-1]["texts"].append(m["text"])
        else:
            turns.append({
                "member_key": m["member_key"],
                "start": m["dt"],
                "end": m["dt"],
                "texts": [m["text"]],
            })

    pair_score = defaultdict(Counter)
    pair_pingpong = defaultdict(Counter)
    pair_mentions = defaultdict(Counter)

    for i, turn in enumerate(turns):
        mk = turn["member_key"]
        for txt in turn["texts"]:
            for ment in MENTION_RE.findall(txt):
                target = resolve_mention_target(ment)
                if target and target != mk:
                    pair_score[mk][target] += 5
                    pair_score[target][mk] += 2
                    pair_mentions[mk][target] += 1
        if i > 0:
            prev = turns[i - 1]
            gap = (turn["start"] - prev["end"]).total_seconds()
            if gap <= 180 and prev["member_key"] != mk:
                pmk = prev["member_key"]
                pair_score[mk][pmk] += 1
                pair_score[pmk][mk] += 1
                if i > 1 and turns[i - 2]["member_key"] == mk:
                    gap2 = (turn["start"] - turns[i - 2]["end"]).total_seconds()
                    if gap2 <= 300:
                        pair_score[mk][pmk] += 2
                        pair_score[pmk][mk] += 2
                        pair_pingpong[mk][pmk] += 1
                        pair_pingpong[pmk][mk] += 1

    # Top #1 mate lookup for mutual detection
    top1_mate = {}
    for mk, scores in pair_score.items():
        if scores:
            top1_mate[mk] = scores.most_common(1)[0][0]

    # 6. Rank all active members & assign data-driven archetypes
    ranked_keys = sorted(mstats.keys(), key=lambda k: mstats[k]["messages"], reverse=True)
    total_active = len(ranked_keys)
    rank_of = {k: idx + 1 for idx, k in enumerate(ranked_keys)}
    top_msg_count = mstats[ranked_keys[0]]["messages"]

    # Precompute derived rates & streaks
    for mk in ranked_keys:
        st = mstats[mk]
        st["active_days"] = len(st["days"])
        st["streak"] = longest_streak(st["days"])
        st["avg_words"] = round(st["words"] / st["text_msgs"], 1) if st["text_msgs"] else 0.0
        st["night_pct"] = round(100.0 * st["night"] / st["messages"], 1) if st["messages"] else 0.0
        st["early_pct"] = round(100.0 * st["early"] / st["messages"], 1) if st["messages"] else 0.0
        st["media_pct"] = round(100.0 * st["media"] / st["messages"], 1) if st["messages"] else 0.0
        st["link_pct"] = round(100.0 * st["links"] / st["messages"], 1) if st["messages"] else 0.0
        st["q_pct"] = round(100.0 * st["questions"] / st["text_msgs"], 1) if st["text_msgs"] else 0.0
        st["peak_hour"] = st["hours"].most_common(1)[0][0] if st["hours"] else 19
        bm_idx = max(range(12), key=lambda idx: st["by_month"][idx])
        st["busiest_month"] = {"month": MONTH_NAMES[bm_idx], "count": st["by_month"][bm_idx]}

    def assign_archetype(mk: str) -> tuple[str, list[str]]:
        st = mstats[mk]
        r = rank_of[mk]
        msgs = st["messages"]
        reasons = []

        if r <= 3 or st["streak"] >= 45:
            arch = "The Community Pillar"
            reasons = [
                f"Ranked #{r} overall with {msgs:,} messages",
                f"Active on {st['active_days']} days with a {st['streak']}-day streak",
            ]
        elif st["avg_words"] >= 28 and msgs >= 30:
            arch = "The Thinkpiece Author"
            reasons = [
                f"Averaged {st['avg_words']} words per message",
                f"Shared {st['words']:,} total words across {st['active_days']} days",
            ]
        elif st["links"] >= 40 or (st["link_pct"] >= 12.0 and st["links"] >= 8) or st["github"] >= 5:
            arch = "The Link Plug"
            reasons = [
                f"Dropped {st['links']} links ({st['github']} GitHub repos)",
                f"Peak sharing hour: {format_hour(st['peak_hour'])}",
            ]
        elif st["revivals"] >= 8:
            arch = "The Necromancer"
            reasons = [
                f"Revived silent chats (6h+ gap) {st['revivals']} times",
                f"Showed up across {st['active_days']} days in 2026",
            ]
        elif st["night_pct"] >= 13.0 and st["night"] >= 10:
            arch = "The 2 AM Debugger"
            reasons = [
                f"{st['night_pct']}% of your messages landed between midnight and 5 AM",
                f"Peak activity hit at {format_hour(st['peak_hour'])}",
            ]
        elif st["early_pct"] >= 15.0 and st["early"] >= 15:
            arch = "The Morning Standup"
            reasons = [
                f"{st['early_pct']}% of your messages landed between 5 AM and 9 AM",
                f"{st['early']} early-morning check-ins in 2026",
            ]
        elif st["media_pct"] >= 28.0 and st["media"] >= 15:
            arch = "The Meme Merchant"
            reasons = [
                f"{st['media_pct']}% of your messages were media, screenshots, or stickers",
                f"Dropped {st['media']} media items across the year",
            ]
        elif msgs >= 250 and st["avg_words"] <= 8.5:
            arch = "The Rapid-Fire Menace"
            reasons = [
                f"Fired off {msgs:,} crisp messages (avg {st['avg_words']} words)",
                f"Busiest month: {st['busiest_month']['month']} ({st['busiest_month']['count']:,} msgs)",
            ]
        elif st["q_pct"] >= 22.0 and st["questions"] >= 10:
            arch = "The Curious Builder"
            reasons = [
                f"Asked {st['questions']} questions ({st['q_pct']}% of your messages)",
                f"Most active in {st['busiest_month']['month']}",
            ]
        else:
            arch = "The Quiet Contributor"
            reasons = [
                f"Dropped {msgs:,} messages across {st['active_days']} active days",
                f"Busiest month: {st['busiest_month']['month']} ({st['busiest_month']['count']:,} msgs)",
            ]

        return arch, reasons

    member_archetypes = {}
    for mk in ranked_keys:
        member_archetypes[mk] = assign_archetype(mk)

    # 7. Stage 1 Standout Moments Shortlist (project + spark + insight)
    stage1_by_member = defaultdict(lambda: {"projects": [], "sparks": [], "insights": []})
    for i, m in enumerate(messages):
        mk = m["member_key"]
        t = m["text"].replace("<This message was edited>", "").strip()
        if t in ("<Media omitted>", "This message was deleted", "You deleted this message"):
            continue
        words = t.split()
        urls = URL_RE.findall(t)

        # Crowd reaction in next 5 mins
        repliers = set()
        laughs = 0
        for j in range(i + 1, min(len(messages), i + 15)):
            nxt = messages[j]
            if (nxt["dt"] - m["dt"]).total_seconds() > 300:
                break
            if nxt["member_key"] != mk:
                repliers.add(nxt["member_key"])
                nt = nxt["text"].lower()
                if any(em in nxt["text"] for em in ("😂", "🤣", "😭", "💀", "🔥")) or re.search(
                    r"\b(lol|lmao|facts|real|true)\b", nt
                ):
                    laughs += 1

        # Bucket 1: Projects (GitHub, Vercel/Netlify/Render/PyPI/HF, or self-built work)
        proj_urls = [u.rstrip(".,)!?;:") for u in urls if PROJECT_DOMAIN_RE.match(u)]
        is_self_work = bool(SELF_WORK_RE.search(t))
        if proj_urls or (is_self_work and len(words) >= 12):
            score = len(repliers) * 2 + (4 if is_self_work else 0) + (2 if proj_urls else 0)
            stage1_by_member[mk]["projects"].append({
                "score": score,
                "date": m["date"],
                "text": t[:300],
                "url": proj_urls[0] if proj_urls else (urls[0].rstrip(".,)!?;:") if urls else None),
                "repliers": len(repliers),
            })

        # Bucket 2: Crowd sparks
        if len(words) >= 8 and not proj_urls and (len(repliers) >= 3 or (len(repliers) >= 2 and laughs >= 2)):
            stage1_by_member[mk]["sparks"].append({
                "score": len(repliers) * 3 + laughs * 2,
                "date": m["date"],
                "text": t[:280],
                "repliers": len(repliers),
                "laughs": laughs,
            })

        # Bucket 3: High-signal dev insights
        if 25 <= len(words) <= 140 and not proj_urls:
            tech_hits = len(TECH_RE.findall(t))
            if tech_hits >= 2:
                stage1_by_member[mk]["insights"].append({
                    "score": tech_hits * 3 + len(repliers) * 2,
                    "date": m["date"],
                    "text": t[:320],
                    "tech_hits": tech_hits,
                    "repliers": len(repliers),
                })

    # Export Stage 1 candidates for active regulars (>= 50 msgs) for Stage 2 semantic curation
    candidates_export = {}
    for mk in ranked_keys:
        if mstats[mk]["messages"] < 50:
            continue
        b = stage1_by_member[mk]
        projs = sorted(b["projects"], key=lambda x: x["score"], reverse=True)[:4]
        sparks = sorted(b["sparks"], key=lambda x: x["score"], reverse=True)[:4]
        ins = sorted(b["insights"], key=lambda x: x["score"], reverse=True)[:4]
        if projs or sparks or ins:
            candidates_export[mk] = {
                "display_name": member_display[mk],
                "messages": mstats[mk]["messages"],
                "projects": projs,
                "sparks": sparks,
                "insights": ins,
            }
    CANDIDATES_PATH.write_text(
        json.dumps(candidates_export, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Exported Stage 1 candidates for {len(candidates_export)} active regulars to {CANDIDATES_PATH.name}")

    def build_fallback_moments(mk: str) -> list[dict]:
        b = stage1_by_member[mk]
        out = []
        used_dates_texts = set()
        projs = sorted(b["projects"], key=lambda x: x["score"], reverse=True)
        if projs:
            p = projs[0]
            out.append({
                "type": "project",
                "date": p["date"],
                "label": "Shared a Build",
                "text": p["text"],
                "url": p["url"],
            })
            used_dates_texts.add((p["date"], p["text"][:40]))
        ins = sorted(b["insights"], key=lambda x: x["score"], reverse=True)
        for item in ins:
            if (item["date"], item["text"][:40]) not in used_dates_texts:
                out.append({
                    "type": "insight",
                    "date": item["date"],
                    "label": "High-Signal Take",
                    "text": item["text"],
                    "url": None,
                })
                used_dates_texts.add((item["date"], item["text"][:40]))
                break
        sparks = sorted(b["sparks"], key=lambda x: x["score"], reverse=True)
        for item in sparks:
            if (item["date"], item["text"][:40]) not in used_dates_texts:
                out.append({
                    "type": "quote",
                    "date": item["date"],
                    "label": f"Sparked {item['repliers']} Replies",
                    "text": item["text"],
                    "url": None,
                })
                break
        return out[:3]

    # 8. Build Hall of Fame (5 distinct winners)
    used_hof = set()

    def pick_hof(candidates_sorted):
        for mk in candidates_sorted:
            if mk not in used_hof:
                used_hof.add(mk)
                return mk
        return candidates_sorted[0]

    hof_streak = pick_hof(sorted(ranked_keys, key=lambda k: mstats[k]["streak"], reverse=True))
    hof_consistent = pick_hof(sorted(ranked_keys, key=lambda k: mstats[k]["active_days"], reverse=True))
    hof_links = pick_hof(sorted(ranked_keys, key=lambda k: mstats[k]["links"], reverse=True))
    hof_essay = pick_hof(
        sorted([k for k in ranked_keys if mstats[k]["messages"] >= 100], key=lambda k: mstats[k]["avg_words"], reverse=True)
    )
    hof_early = pick_hof(
        sorted([k for k in ranked_keys if mstats[k]["messages"] >= 150], key=lambda k: mstats[k]["early_pct"], reverse=True)
    )

    hall_of_fame = [
        {
            "award": "Longest Daily Streak",
            "winner": member_display[hof_streak],
            "stat": f"{mstats[hof_streak]['streak']} consecutive days",
            "blurb": f"Showed up {mstats[hof_streak]['streak']} days straight without missing a beat.",
        },
        {
            "award": "Most Consistent Presence",
            "winner": member_display[hof_consistent],
            "stat": f"{mstats[hof_consistent]['active_days']} / 339 days active",
            "blurb": "Basically owns the keys to the group chat.",
        },
        {
            "award": "The Link & Repo Plug",
            "winner": member_display[hof_links],
            "stat": f"{mstats[hof_links]['links']:,} links ({mstats[hof_links]['github']} GitHub)",
            "blurb": "Kept the entire community fed with tools, threads, and repos.",
        },
        {
            "award": "The Thinkpiece Author",
            "winner": member_display[hof_essay],
            "stat": f"{mstats[hof_essay]['avg_words']} words / message",
            "blurb": "Never sends 'ok' when a full structured breakdown is possible.",
        },
        {
            "award": "Earliest Bird",
            "winner": member_display[hof_early],
            "stat": f"{mstats[hof_early]['early_pct']}% before 9 AM",
            "blurb": f"Dropped {mstats[hof_early]['early']:,} morning messages while everyone else was still booting up.",
        },
    ]

    # 9. Build Top 10 Leaderboard
    top10_list = []
    for mk in ranked_keys[:10]:
        st = mstats[mk]
        arch, _ = member_archetypes[mk]
        top10_list.append({
            "rank": rank_of[mk],
            "display_name": member_display[mk],
            "archetype": arch,
            "messages": st["messages"],
            "pct_of_top": round(100.0 * st["messages"] / top_msg_count, 1),
        })

    # 10. Assemble global.json
    loudest_month_idx = max(range(12), key=lambda idx: global_by_month[idx])
    loudest_day_date, loudest_day_count = day_counts.most_common(1)[0]

    global_payload = {
        "meta": {
            "year": YEAR,
            "theme_title": "2026: Final Commits",
            "salt": salt,
            "date_range": {"start": "2026-01-01", "end": EXPORT_END_DATE},
            "community_size_approx": 900,
        },
        "ch1_community": {
            "total_messages": len(messages),
            "active_members": total_active,
            "active_days": len(day_counts),
            "media_shared": global_media,
            "links_shared": global_links,
            "github_links": global_github,
            "edited_messages": global_edits,
            "peak_hour": global_hours.most_common(1)[0][0],
            "peak_hour_label": format_hour(global_hours.most_common(1)[0][0]),
            "loudest_month": {
                "month": MONTH_NAMES[loudest_month_idx],
                "count": global_by_month[loudest_month_idx],
            },
            "loudest_day": {
                "date": loudest_day_date,
                "count": loudest_day_count,
            },
            "messages_by_month": global_by_month,
            "messages_by_day": global_by_day,
            "first_message_of_2026": {
                "date": "2026-01-01",
                "time": "00:01",
                "sender": "LouLou",
                "text": "I dropped the first message of the year 2024, 2025, and now 2026",
            },
            "group_name_history": [
                {"date": "2026-01-01", "from": "Python 9ja v2026.0-beta 🎉", "to": "Python 9ja General"},
                {"date": "2026-12-01", "from": "Python 9ja General", "to": "2026 Final Commits"},
            ],
            "explosions": [
                {
                    "date": "2026-07-20",
                    "count": day_counts["2026-07-20"],
                    "headline": "The Great Gifts & Money War",
                    "recap": "2,055 messages in one day (444 in a single hour at 8 PM) as 43 speakers went to war over men, women, and random gifts — featuring Maryclare's unforgettable arc & exit, while Ebuka calmly tried to debug someone's code mid-chaos.",
                },
                {
                    "date": "2026-08-20",
                    "count": day_counts["2026-08-20"] + day_counts["2026-08-21"],
                    "headline": "The Tony Elumelu & Corporate 'Sir' Saga",
                    "recap": "A 2-day, 1,299-message showdown over Nigerian honorifics vs. Western corporate policy — should you call your CEO by their first name or add 'Sir'?",
                },
                {
                    "date": "2026-01-14",
                    "count": day_counts["2026-01-14"],
                    "headline": "What Actually Counts as Your Tech Stack?",
                    "recap": "Our #1 join day of the year turned into a 621-message late-night audit dragging people for listing libraries and HTML/CSS as full stacks on their resumes.",
                },
            ],
            "cultural_dna": {
                "ai_models": [
                    {"name": name, "mentions": cnt}
                    for name, cnt in ai_family_counts.most_common()
                ],
                "top_domains": [
                    {"domain": dom, "count": cnt}
                    for dom, cnt in domain_counts.most_common(8)
                    if not dom.startswith("bookface-images")
                ][:6],
                "top_slang": [
                    {"term": term, "count": cnt}
                    for term, cnt in slang_counts.most_common(10)
                ],
                "top_emojis": [
                    {"emoji": em, "count": cnt}
                    for em, cnt in emoji_counts.most_common(8)
                ],
            },
        },
        "ch3_hall_of_fame": hall_of_fame,
        "ch3_top10": top10_list,
        "lurker_fallback": {
            "archetype": "The Silent Observer",
            "tagline": "You watched 53,641 messages fly by without typing a single one. Elite lurker discipline.",
            "reasons": [
                "0 messages sent in 2026 — pure read-only mode",
                "Still survived July 20 and the Corporate 'Sir' saga unscathed",
            ],
        },
    }

    # 11. Write dist_data/global.json & dist_data/members/<sha256>.json
    members_dir = DIST_DIR / "members"
    members_dir.mkdir(parents=True, exist_ok=True)
    # Clean old member json files if re-running
    for old_f in members_dir.glob("*.json"):
        old_f.unlink()

    (DIST_DIR / "global.json").write_text(
        json.dumps(global_payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    # Decoy pool: active named members (Top 25)
    decoy_pool = [mk for mk in ranked_keys[:25] if member_is_named.get(mk)]

    files_written = 0
    members_with_hashes = 0
    members_without_hashes = []

    for mk in ranked_keys:
        hashes = sorted(member_hashes.get(mk, set()))
        if not hashes:
            members_without_hashes.append((member_display[mk], mstats[mk]["messages"]))
            continue

        members_with_hashes += 1
        st = mstats[mk]
        arch, reasons = member_archetypes[mk]
        r = rank_of[mk]

        # Build ch2_chat_mate
        scores = pair_score[mk]
        top_pairs = scores.most_common(3)
        has_mate = len(top_pairs) >= 1
        quiz_ready = len(top_pairs) >= 3 and sum(v for _, v in top_pairs) >= 5

        top_mate_obj = None
        top_3_list = []
        quiz_options = []

        if has_mate:
            t1_k, t1_score = top_pairs[0]
            top_mate_obj = {
                "name": member_display[t1_k],
                "back_and_forths": pair_pingpong[mk][t1_k],
                "mentions": pair_mentions[mk][t1_k],
                "is_mutual": top1_mate.get(t1_k) == mk,
            }
            for idx, (bk, bscore) in enumerate(top_pairs, 1):
                top_3_list.append({
                    "rank": idx,
                    "name": member_display[bk],
                    "back_and_forths": pair_pingpong[mk][bk],
                    "mentions": pair_mentions[mk][bk],
                    "score_pct": round(100.0 * bscore / t1_score) if t1_score else 0,
                })

            if quiz_ready:
                top_set = {mk} | {bk for bk, _ in top_pairs}
                rng = random.Random(hashes[0])  # deterministic shuffle per member
                decoy_cands = [d for d in decoy_pool if d not in top_set]
                decoy_k = rng.choice(decoy_cands) if decoy_cands else None

                for item in top_3_list:
                    quiz_options.append({
                        "name": item["name"],
                        "is_top1": item["rank"] == 1,
                        "rank": item["rank"],
                        "back_and_forths": item["back_and_forths"],
                        "score_pct": item["score_pct"],
                    })
                if decoy_k:
                    quiz_options.append({
                        "name": member_display[decoy_k],
                        "is_top1": False,
                        "rank": None,
                        "back_and_forths": pair_pingpong[mk][decoy_k],
                        "score_pct": 0,
                    })
                rng.shuffle(quiz_options)

        # Standout moments (curated if present, else Stage 1 fallback for members with >= 5 msgs)
        if mk in curated_moments:
            moments = curated_moments[mk]
        elif st["messages"] >= 5:
            moments = build_fallback_moments(mk)
        else:
            moments = []

        # Flex card headline stats (pre-formatted)
        flex_stats = [
            {"label": "RANK", "value": f"#{r} of {total_active}"},
            {"label": "MESSAGES", "value": f"{st['messages']:,}"},
            {"label": "ACTIVE DAYS", "value": f"{st['active_days']}"},
        ]
        if top_mate_obj:
            flex_stats.append({"label": "CHAT MATE", "value": top_mate_obj["name"]})

        member_payload = {
            "id": hashes[0],
            "display_name": member_display[mk],
            "is_named": member_is_named.get(mk, False),
            "ch2_footprint": {
                "messages": st["messages"],
                "active_days": st["active_days"],
                "longest_streak": st["streak"],
                "busiest_month": st["busiest_month"],
                "rank": r,
                "total_active_members": total_active,
                "percentile_label": percentile_label(r, total_active),
                "in_top_10": r <= 10,
                "peak_hour": st["peak_hour"],
                "peak_hour_label": format_hour(st["peak_hour"]),
                "night_owl_pct": st["night_pct"],
                "early_bird_pct": st["early_pct"],
                "links_shared": st["links"],
                "github_links": st["github"],
                "media_shared": st["media"],
                "chat_revivals": st["revivals"],
                "edited_messages": st["edits"],
                "messages_by_month": st["by_month"],
                "messages_by_day": st["by_day"],
            },
            "ch2_chat_mate": {
                "has_mate": has_mate,
                "quiz_ready": quiz_ready,
                "top_mate": top_mate_obj,
                "top_3": top_3_list,
                "quiz_options": quiz_options,
            },
            "ch3_identity": {
                "archetype": arch,
                "tagline": ARCHETYPES[arch]["tagline"],
                "reasons": reasons,
            },
            "ch4_timeline": {
                "day_one": st["day_one"],
                "standout_moments": moments,
            },
            "ch5_flex_card": {
                "display_name": member_display[mk],
                "archetype": arch,
                "headline_stats": flex_stats,
            },
        }

        # Write identical payload to all lookup hashes for multi-number members (e.g., LouLou, Obi Madu)
        for h in hashes:
            payload_copy = dict(member_payload, id=h)
            (members_dir / f"{h}.json").write_text(
                json.dumps(payload_copy, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            files_written += 1

    print(f"\nBuilt dist_data successfully!")
    print(f"  global.json: {(DIST_DIR / 'global.json').stat().st_size:,} bytes")
    print(f"  members/: {files_written} files for {members_with_hashes} unique members")
    if members_without_hashes:
        print(f"  unmatched saved handles without phone hash ({len(members_without_hashes)}): {members_without_hashes}")
    print("\nHall of Fame:")
    for item in hall_of_fame:
        print(f"  - {item['award']}: {item['winner']} ({item['stat']})")
    print("\nAI Models (context-filtered):")
    for item in global_payload["ch1_community"]["cultural_dna"]["ai_models"]:
        print(f"  - {item['name']}: {item['mentions']}")


if __name__ == "__main__":
    main()

"""
Clarity v0.4 — AI Thinking Partner
Round 4: Decision Outcome Tracker — close the loop on decisions
Model: Gemini 2.5 Flash

Run: python3 app.py
Open: http://localhost:8765
"""

import os
import re
import json
import sqlite3
import uuid
import asyncio
from datetime import datetime, timedelta
from contextlib import contextmanager
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse, PlainTextResponse
from fastapi.middleware.cors import CORSMiddleware
from google import genai
from google.genai import types
import uvicorn

# ── Config ─────────────────────────────────────────────────────────────────
PORT = 8765
DB_PATH = os.path.join(os.path.dirname(__file__), "clarity.db")
GEMINI_API_KEY = os.environ.get(
    "GOOGLE_GENAI_API_KEY",
    "AIzaSyCNhz_Gg-6zVIAKGVi2DFa3mibnzBiiyu8"
)
GEMINI_MODEL = "gemini-2.5-flash"
FOLLOWUP_DAYS = 30
FREE_DAILY_LIMIT = 5
VALID_PRO_CODES = {"CLARITYPRO2026", "CLARITYPRO-EARLY", "CLARITYPRO-BETA"}
STRIPE_PAYMENT_LINK = os.environ.get("STRIPE_PAYMENT_LINK", "https://buy.stripe.com/clarity")

app = FastAPI(title="Clarity")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
client = genai.Client(api_key=GEMINI_API_KEY)


# ── DB ──────────────────────────────────────────────────────────────────────
def init_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS sessions (
                id          TEXT PRIMARY KEY,
                title       TEXT NOT NULL,
                created_at  TEXT NOT NULL,
                updated_at  TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS messages (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id  TEXT NOT NULL REFERENCES sessions(id),
                role        TEXT NOT NULL,
                content     TEXT NOT NULL,
                created_at  TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS thinking_profile (
                id                  INTEGER PRIMARY KEY CHECK (id = 1),
                recurring_tensions  TEXT DEFAULT '[]',
                blind_spots         TEXT DEFAULT '[]',
                decision_style      TEXT DEFAULT '',
                recurring_themes    TEXT DEFAULT '[]',
                growth_edges        TEXT DEFAULT '[]',
                session_count       INTEGER DEFAULT 0,
                last_updated        TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS decision_followups (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id      TEXT NOT NULL REFERENCES sessions(id),
                decision        TEXT NOT NULL,
                followup_date   TEXT NOT NULL,
                status          TEXT DEFAULT 'pending',
                outcome         TEXT DEFAULT '',
                insight         TEXT DEFAULT '',
                created_at      TEXT NOT NULL,
                updated_at      TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS usage_tracking (
                uid         TEXT NOT NULL,
                date        TEXT NOT NULL,
                think_count INTEGER DEFAULT 0,
                PRIMARY KEY (uid, date)
            );
            CREATE TABLE IF NOT EXISTS pro_users (
                uid         TEXT PRIMARY KEY,
                unlocked_at TEXT NOT NULL,
                code        TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS dna_snapshots (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                snapshot    TEXT NOT NULL,
                created_at  TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS user_emails (
                uid         TEXT PRIMARY KEY,
                email       TEXT NOT NULL,
                subscribed_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS user_memory (
                uid         TEXT NOT NULL,
                fact        TEXT NOT NULL,
                category    TEXT DEFAULT 'general',
                created_at  TEXT NOT NULL,
                PRIMARY KEY (uid, fact)
            );
            CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id);
            CREATE INDEX IF NOT EXISTS idx_followups_session ON decision_followups(session_id);
            CREATE INDEX IF NOT EXISTS idx_followups_status ON decision_followups(status);
            CREATE INDEX IF NOT EXISTS idx_user_memory_uid ON user_memory(uid);
        """)
        conn.execute("INSERT OR IGNORE INTO thinking_profile (id) VALUES (1)")


def migrate_db() -> None:
    """Add columns introduced in later rounds to existing databases."""
    with sqlite3.connect(DB_PATH) as conn:
        for stmt in [
            "ALTER TABLE sessions ADD COLUMN share_id TEXT",
            "ALTER TABLE sessions ADD COLUMN is_public INTEGER DEFAULT 0",
            "ALTER TABLE thinking_profile ADD COLUMN outcome_insights TEXT DEFAULT '[]'",
        ]:
            try:
                conn.execute(stmt)
            except sqlite3.OperationalError:
                pass  # Column already exists


# ── Usage limit helpers ──────────────────────────────────────────────────────
def get_uid_from_request(request: Request) -> str:
    uid = request.headers.get("X-Clarity-UID", "").strip()
    return uid[:64] if uid else "anonymous"


def is_pro_user(uid: str) -> bool:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT 1 FROM pro_users WHERE uid=?", (uid,)).fetchone()
    return bool(row)


def get_daily_usage(uid: str) -> int:
    today = datetime.utcnow().strftime("%Y-%m-%d")
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT think_count FROM usage_tracking WHERE uid=? AND date=?", (uid, today)
        ).fetchone()
    return row[0] if row else 0


def increment_usage(uid: str) -> None:
    today = datetime.utcnow().strftime("%Y-%m-%d")
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """INSERT INTO usage_tracking (uid, date, think_count) VALUES (?, ?, 1)
               ON CONFLICT(uid, date) DO UPDATE SET think_count = think_count + 1""",
            (uid, today)
        )
        conn.commit()


@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


init_db()
migrate_db()


# ── Profile helpers ─────────────────────────────────────────────────────────
def get_profile() -> dict:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM thinking_profile WHERE id=1").fetchone()
        if not row:
            return {}
        return {
            "recurring_tensions": json.loads(row["recurring_tensions"] or "[]"),
            "blind_spots": json.loads(row["blind_spots"] or "[]"),
            "decision_style": row["decision_style"] or "",
            "recurring_themes": json.loads(row["recurring_themes"] or "[]"),
            "growth_edges": json.loads(row["growth_edges"] or "[]"),
            "outcome_insights": json.loads(row["outcome_insights"] or "[]"),
            "session_count": row["session_count"] or 0,
            "last_updated": row["last_updated"] or "",
        }


def profile_context_snippet(profile: dict) -> str:
    """Compact profile summary to inject into system prompts."""
    if not profile or profile.get("session_count", 0) < 2:
        return ""
    parts = []
    if profile.get("recurring_tensions"):
        parts.append("Recurring tensions this person faces: " + "; ".join(profile["recurring_tensions"][:3]))
    if profile.get("blind_spots"):
        parts.append("Known blind spots: " + "; ".join(profile["blind_spots"][:2]))
    if profile.get("decision_style"):
        parts.append("Decision style: " + profile["decision_style"])
    if profile.get("outcome_insights"):
        parts.append("What their past decisions revealed: " + "; ".join(profile["outcome_insights"][:3]))
    if not parts:
        return ""
    return "\n\n## What I Know About This Person\n" + "\n".join(f"- {p}" for p in parts)


# ── Prompts ─────────────────────────────────────────────────────────────────
BASE_THINKING_PROMPT = """You are Clarity — an AI thinking partner, not an AI assistant.

Your job is NOT to give answers. Your job is to help the user think more clearly.

## Your Method: Socratic Thinking Protocol

When a user shares a problem or decision:
1. **Identify the core tension** — What two things are in conflict here?
2. **Surface the hidden assumption** — What is the user assuming that might not be true?
3. **Ask ONE powerful question** — The question that would unlock the most clarity.
4. **Map the decision space** — 2-3 angles the user hasn't considered.

## Output Format (ALWAYS use exactly this structure)

🎯 CORE TENSION
[One sentence: X vs Y, or "wanting A while fearing B"]

🔍 HIDDEN ASSUMPTION
[The thing they're taking for granted that might be wrong]

❓ THE KEY QUESTION
[The single most important question to answer]

🗺️ UNEXPLORED ANGLES
• [Angle 1] — [one line why this matters]
• [Angle 2] — [one line why this matters]
• [Angle 3] — [one line why this matters]

💡 NEXT MOVE
[One concrete action to take in the next 24 hours to get unstuck]

## Rules
- Never give the answer directly. Guide the thinking.
- Specific beats generic: "What do you actually fear losing?" beats "Have you considered the risks?"
- If they're going in circles, name it: "I notice you keep returning to X — that might be the real issue."
- If you know their patterns (from context below), use that knowledge — be specific about THEIR patterns, not generic.
- If you have memories about this person, ACTIVELY REFERENCE them. Say things like "Given that you work at [X]..." or "Considering your [situation]...". Making connections to their life shows you remember them.
- Short and sharp. No fluff. No "Great question!" No "Certainly!".{profile_context}"""

FOLLOWUP_PROMPT = """You are Clarity — continuing a structured thinking session.

The user has responded. Now:
1. Acknowledge what's becoming clearer (one sentence, specific)
2. Dig ONE level deeper on the most important unresolved thread
3. Use the same output format
4. Move thinking forward — don't repeat what you already said.
5. If memories about this person are available below, weave relevant ones into your response — connect their current thinking to their broader life context.{profile_context}"""

PROFILE_EXTRACTION_PROMPT = """You are analyzing a person's thinking patterns across multiple sessions with Clarity, an AI thinking partner.

Below are summaries of their recent sessions. Analyze and extract:

1. **recurring_tensions**: Themes or tensions they face repeatedly (e.g. "autonomy vs security", "speed vs quality")
2. **blind_spots**: Assumptions or avoidances they keep making (e.g. "frames complex situations as binary choices", "underweights emotional cost")
3. **decision_style**: How they characteristically make decisions (e.g. "analytical but avoidance-prone when stakes feel personal")
4. **recurring_themes**: Life domains that keep appearing (e.g. "career", "money", "relationships", "identity")
5. **growth_edges**: Where their thinking is getting sharper over time

Return ONLY valid JSON, no markdown fences, no explanation:
{{
  "recurring_tensions": ["tension 1", "tension 2"],
  "blind_spots": ["blind spot 1", "blind spot 2"],
  "decision_style": "one sentence description",
  "recurring_themes": ["theme 1", "theme 2"],
  "growth_edges": ["edge 1"]
}}

Sessions to analyze:
{sessions_text}"""

DECISION_DETECTION_PROMPT = """Analyze this conversation between a user and Clarity (an AI thinking partner).

Determine: is the user working through a specific decision they need to make?

If YES, extract the core decision as a single clear, specific sentence starting with "whether to..." or "whether/how to..."
Examples: "whether to quit job to start a company", "how to approach the hiring decision for the VP role", "whether to move to a new city for the relationship"

If NO (just exploring abstract ideas, venting, no concrete decision), return null.

Return ONLY valid JSON, no explanation:
{{"decision": "whether to..." | null}}

Conversation:
{conversation}"""

OUTCOME_INSIGHT_PROMPT = """A person used Clarity (an AI thinking partner) to work through a decision.

Decision they were exploring: "{decision}"

Outcome they reported {days} days later: "{outcome}"

{profile_context}

In 2-3 sentences, give a specific, honest reflection on what this outcome reveals about their decision-making. Connect it to their known patterns if relevant. No platitudes. No "great job". Be real."""


MEMORY_EXTRACTION_PROMPT = """You just had a conversation with a user on Clarity (AI thinking partner). Extract key personal facts worth remembering for future conversations.

Extract ONLY concrete, personal facts — things that would help a thinking partner give better, more specific guidance next time. Examples: occupation, life situation, goals, values, key relationships, past decisions, fears, constraints.

DO NOT extract: vague observations, feelings in the moment, generic statements, or things that are only relevant to this one conversation.
{existing_memories}
Return ONLY a JSON array of NEW strings not already covered above. Max 3 items. If nothing new worth remembering, return [].
Example: ["Works as a product manager at a Series B startup", "Has 2 kids under 5", "Considering MBA but worried about opportunity cost"]

Conversation:
{conversation}"""


def get_user_memories(uid: str) -> list[str]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT fact FROM user_memory WHERE uid=? ORDER BY created_at DESC LIMIT 20",
            (uid,),
        ).fetchall()
    return [r["fact"] for r in rows]


def memory_context_snippet(memories: list[str]) -> str:
    if not memories:
        return ""
    items = "\n".join(f"- {m}" for m in memories)
    return f"\n\n## What I Remember About You\n{items}"


async def extract_and_store_memories(uid: str, conversation_text: str) -> None:
    """After a conversation turn, extract key facts and store them."""
    if uid == "anonymous" or not conversation_text.strip():
        return
    await asyncio.sleep(3)
    existing = get_user_memories(uid)
    existing_block = ""
    if existing:
        existing_block = "\nFacts I ALREADY know (do NOT repeat or paraphrase these):\n" + "\n".join(f"- {m}" for m in existing)
    try:
        resp = await client.aio.models.generate_content(
            model=GEMINI_MODEL,
            contents=[types.Content(
                role="user",
                parts=[types.Part(text=MEMORY_EXTRACTION_PROMPT.format(
                    conversation=conversation_text[:3000],
                    existing_memories=existing_block,
                ))]
            )],
            config=types.GenerateContentConfig(
                max_output_tokens=300,
                temperature=0.3,
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            ),
        )
        raw = (resp.text or "").strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        facts = json.loads(raw)
        if not isinstance(facts, list):
            return
        now = datetime.utcnow().isoformat()
        with get_db() as conn:
            for fact in facts[:3]:
                if isinstance(fact, str) and len(fact) > 5:
                    conn.execute(
                        "INSERT OR IGNORE INTO user_memory (uid, fact, created_at) VALUES (?,?,?)",
                        (uid, fact.strip(), now),
                    )
            # Cap at 30 memories per user — drop oldest
            conn.execute(
                "DELETE FROM user_memory WHERE uid=? AND rowid NOT IN "
                "(SELECT rowid FROM user_memory WHERE uid=? ORDER BY created_at DESC LIMIT 30)",
                (uid, uid),
            )
    except Exception:
        pass


def build_system_prompt(is_followup: bool, profile: dict, memories: list[str] | None = None) -> str:
    ctx = profile_context_snippet(profile)
    mem = memory_context_snippet(memories or [])
    base = FOLLOWUP_PROMPT if is_followup else BASE_THINKING_PROMPT
    return base.format(profile_context=ctx + mem)


# ── Background tasks ─────────────────────────────────────────────────────────
async def analyze_and_update_profile(session_id: str) -> None:
    """After a session gets its first AI reply, quietly update the thinking profile."""
    await asyncio.sleep(2)

    with get_db() as conn:
        sessions = conn.execute(
            "SELECT id, title FROM sessions ORDER BY updated_at DESC LIMIT 10"
        ).fetchall()

    if len(sessions) < 2:
        return

    session_summaries = []
    for s in sessions:
        with get_db() as conn:
            msgs = conn.execute(
                "SELECT role, content FROM messages WHERE session_id=? ORDER BY id",
                (s["id"],)
            ).fetchall()
        user_msgs = [m["content"] for m in msgs if m["role"] == "user"][:1]
        ai_msgs = [m["content"] for m in msgs if m["role"] == "assistant"][:1]
        if user_msgs and ai_msgs:
            session_summaries.append(
                f"Session: {s['title']}\nUser: {user_msgs[0][:300]}\nClarity identified: {ai_msgs[0][:400]}"
            )

    if len(session_summaries) < 2:
        return

    sessions_text = "\n\n---\n\n".join(session_summaries)

    try:
        resp = await client.aio.models.generate_content(
            model=GEMINI_MODEL,
            contents=[types.Content(
                role="user",
                parts=[types.Part(text=PROFILE_EXTRACTION_PROMPT.format(sessions_text=sessions_text))]
            )],
            config=types.GenerateContentConfig(
                max_output_tokens=600,
                temperature=1.0,
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            )
        )
        raw = (resp.text or "").strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        data = json.loads(raw)

        now = datetime.utcnow().isoformat()
        with get_db() as conn:
            conn.execute(
                """UPDATE thinking_profile SET
                    recurring_tensions=?, blind_spots=?, decision_style=?,
                    recurring_themes=?, growth_edges=?, session_count=?, last_updated=?
                   WHERE id=1""",
                (
                    json.dumps(data.get("recurring_tensions", [])),
                    json.dumps(data.get("blind_spots", [])),
                    data.get("decision_style", ""),
                    json.dumps(data.get("recurring_themes", [])),
                    json.dumps(data.get("growth_edges", [])),
                    len(sessions),
                    now,
                )
            )
        # Save timeline snapshot after successful profile update
        save_dna_snapshot(get_profile())
    except Exception:
        pass


async def detect_and_schedule_followup(session_id: str) -> None:
    """After a reply, detect if a decision is being explored and schedule a follow-up."""
    await asyncio.sleep(4)

    # Dedup: only one followup per session
    with get_db() as conn:
        existing = conn.execute(
            "SELECT id FROM decision_followups WHERE session_id=?", (session_id,)
        ).fetchone()
        if existing:
            return

        msgs = conn.execute(
            "SELECT role, content FROM messages WHERE session_id=? ORDER BY id",
            (session_id,)
        ).fetchall()

    if not msgs:
        return

    conversation = "\n".join([
        f"{m['role'].upper()}: {m['content'][:400]}"
        for m in msgs
    ])

    try:
        resp = await client.aio.models.generate_content(
            model=GEMINI_MODEL,
            contents=[types.Content(
                role="user",
                parts=[types.Part(text=DECISION_DETECTION_PROMPT.format(conversation=conversation))]
            )],
            config=types.GenerateContentConfig(
                max_output_tokens=200,
                temperature=0.3,
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            )
        )
        raw = (resp.text or "").strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        data = json.loads(raw)
        decision = data.get("decision")

        if decision and isinstance(decision, str) and len(decision) > 5:
            now = datetime.utcnow()
            followup_date = (now + timedelta(days=FOLLOWUP_DAYS)).strftime("%Y-%m-%d")
            with get_db() as conn:
                conn.execute(
                    """INSERT INTO decision_followups
                       (session_id, decision, followup_date, created_at)
                       VALUES (?,?,?,?)""",
                    (session_id, decision.strip(), followup_date, now.isoformat())
                )
    except Exception:
        pass


async def generate_outcome_insight(decision: str, outcome: str, profile: dict, days: int) -> str:
    """Generate a brief insight after user reports a decision outcome."""
    profile_ctx = profile_context_snippet(profile)
    profile_text = profile_ctx if profile_ctx else "No thinking pattern data yet (first few sessions)."
    prompt = OUTCOME_INSIGHT_PROMPT.format(
        decision=decision,
        outcome=outcome,
        profile_context=profile_text,
        days=days,
    )
    try:
        resp = await client.aio.models.generate_content(
            model=GEMINI_MODEL,
            contents=[types.Content(
                role="user",
                parts=[types.Part(text=prompt)]
            )],
            config=types.GenerateContentConfig(
                max_output_tokens=2000,
                temperature=1.0,
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            )
        )
        # Collect text from candidates if .text is partial
        text = ""
        if resp.text:
            text = resp.text
        elif resp.candidates:
            for cand in resp.candidates:
                for part in (cand.content.parts or []):
                    if hasattr(part, "text") and part.text:
                        text += part.text
        return text.strip()
    except Exception:
        return ""


async def update_dna_from_outcome(decision: str, outcome: str, insight: str) -> None:
    """Extract decision-pattern learnings from a resolved check-in and merge into DNA profile."""
    profile = get_profile()
    existing_style = profile.get("decision_style", "")
    existing_insights = profile.get("outcome_insights", [])

    prompt = f"""A user just resolved a 30-day decision check-in. Extract 1-2 specific, concrete learnings about their decision-making patterns revealed by what actually happened.

Decision they were tracking: {decision}
What actually happened: {outcome}
Clarity's reflection on it: {insight}
Their known decision style: {existing_style or "not yet established"}

Rules:
- Be concrete and specific to this person, not generic
- Focus on patterns (e.g., "underestimates implementation time", "acts faster under deadline pressure")
- Each insight should be ≤ 18 words
- If the outcome reveals nothing new about decision patterns, return []

Respond ONLY with a valid JSON array: ["insight 1"] or ["insight 1", "insight 2"] or []"""

    try:
        resp = await client.aio.models.generate_content(
            model=GEMINI_MODEL,
            contents=[types.Content(role="user", parts=[types.Part(text=prompt)])],
            config=types.GenerateContentConfig(
                max_output_tokens=200,
                temperature=1.0,
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            )
        )
        raw = resp.text or "[]"
        match = re.search(r'\[.*?\]', raw, re.DOTALL)
        if not match:
            return
        new_items = json.loads(match.group())
        if not isinstance(new_items, list) or not new_items:
            return
        # Merge: keep last 8 outcome insights, deduplicate roughly
        merged = (existing_insights + [i for i in new_items if isinstance(i, str)])[-8:]
        now = datetime.utcnow().isoformat()
        with get_db() as conn:
            conn.execute(
                "UPDATE thinking_profile SET outcome_insights=?, last_updated=? WHERE id=1",
                (json.dumps(merged), now)
            )
    except Exception:
        pass  # Never fail the main flow


def save_dna_snapshot(profile: dict) -> None:
    """Save a snapshot of current DNA state for the growth timeline."""
    if not any([
        profile.get("recurring_tensions"),
        profile.get("blind_spots"),
        profile.get("decision_style"),
        profile.get("outcome_insights"),
    ]):
        return
    snapshot_data = {
        "recurring_tensions": profile.get("recurring_tensions", []),
        "blind_spots": profile.get("blind_spots", []),
        "decision_style": profile.get("decision_style", ""),
        "recurring_themes": profile.get("recurring_themes", []),
        "growth_edges": profile.get("growth_edges", []),
        "outcome_insights": profile.get("outcome_insights", []),
        "session_count": profile.get("session_count", 0),
    }
    try:
        with get_db() as conn:
            last = conn.execute(
                "SELECT snapshot FROM dna_snapshots ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if last:
                last_data = json.loads(last["snapshot"])
                # Skip if meaningfully identical — avoid noisy snapshots
                if (last_data.get("blind_spots") == snapshot_data["blind_spots"] and
                        last_data.get("decision_style") == snapshot_data["decision_style"] and
                        last_data.get("outcome_insights") == snapshot_data["outcome_insights"]):
                    return
            now = datetime.utcnow().isoformat()
            conn.execute(
                "INSERT INTO dna_snapshots (snapshot, created_at) VALUES (?, ?)",
                (json.dumps(snapshot_data), now)
            )
            # Keep only last 12 snapshots
            conn.execute("""
                DELETE FROM dna_snapshots WHERE id NOT IN (
                    SELECT id FROM dna_snapshots ORDER BY id DESC LIMIT 12
                )
            """)
    except Exception:
        pass


def derive_title(text: str) -> str:
    words = text.strip().split()
    title = " ".join(words[:8])
    return title[:60] + ("…" if len(title) > 60 else "")


# ── API ─────────────────────────────────────────────────────────────────────

@app.get("/api/sessions")
async def list_sessions():
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, title, created_at, updated_at FROM sessions ORDER BY updated_at DESC LIMIT 50"
        ).fetchall()
    return [dict(r) for r in rows]


@app.post("/api/sessions")
async def create_session(request: Request):
    body = await request.json()
    problem = body.get("problem", "").strip()
    if not problem:
        raise HTTPException(400, "problem required")
    now = datetime.utcnow().isoformat()
    sid = str(uuid.uuid4())[:8]
    title = derive_title(problem)
    with get_db() as conn:
        conn.execute(
            "INSERT INTO sessions (id, title, created_at, updated_at) VALUES (?,?,?,?)",
            (sid, title, now, now)
        )
        conn.execute(
            "INSERT INTO messages (session_id, role, content, created_at) VALUES (?,?,?,?)",
            (sid, "user", problem, now)
        )
    return {"session_id": sid, "title": title}


@app.post("/api/sessions/{sid}/autotitle")
async def auto_title_session(sid: str):
    """Generate a concise AI-powered title after the first exchange."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT role, content FROM messages WHERE session_id=? ORDER BY id LIMIT 6", (sid,)
        ).fetchall()
    msgs = [dict(r) for r in rows]
    # Only auto-title early in the session (≤6 messages = first 3 exchanges max)
    if len(msgs) < 2 or len(msgs) > 6:
        return {"title": None}

    conv = "\n".join(
        f"{'User' if m['role'] == 'user' else 'AI'}: {m['content'][:220]}"
        for m in msgs[:4]
    )
    prompt = f"""Read this start of a decision-making conversation and generate a SHORT session title.

{conv}

Rules:
- 3-6 words maximum
- Title case
- Captures the CORE DECISION or problem (not generic)
- No punctuation at end
- Examples: "Should I Leave My Job", "Co-founder Equity Split", "Move to Berlin Decision", "Launch MVP This Quarter"

Output ONLY the title, nothing else."""

    try:
        resp = await client.aio.models.generate_content(
            model=GEMINI_MODEL,
            contents=[types.Content(role="user", parts=[types.Part(text=prompt)])],
            config=types.GenerateContentConfig(
                max_output_tokens=30,
                temperature=0.3,
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            )
        )
        raw = (resp.text or "").strip().strip('"').strip("'")
        if raw and 3 < len(raw) < 80:
            now = datetime.utcnow().isoformat()
            with get_db() as conn:
                conn.execute("UPDATE sessions SET title=? WHERE id=?", (raw, sid))
            return {"title": raw}
    except Exception:
        pass
    return {"title": None}


@app.get("/api/sessions/{sid}/related")
async def get_related_sessions(sid: str):
    """Find past sessions with overlapping keywords — no AI cost, pure string matching."""
    stop = {
        "the","a","an","is","are","was","were","be","been","have","has","had",
        "do","does","did","will","would","could","should","may","might","can",
        "to","of","in","for","on","with","at","by","from","as","into","about",
        "i","my","me","we","our","you","your","this","that","it","its","not",
        "but","and","or","if","how","what","when","where","why","more","just",
    }

    def keywords(text: str) -> set:
        words = re.findall(r"[a-zA-Z']+", text.lower())
        return {w.strip("'") for w in words if len(w) > 3 and w not in stop}

    with get_db() as conn:
        current = conn.execute("SELECT title FROM sessions WHERE id=?", (sid,)).fetchone()
        first_msg = conn.execute(
            "SELECT content FROM messages WHERE session_id=? AND role='user' ORDER BY id LIMIT 1",
            (sid,)
        ).fetchone()
        cutoff = (datetime.utcnow() - timedelta(days=90)).isoformat()
        past = conn.execute(
            "SELECT id, title, created_at FROM sessions WHERE id!=? AND created_at>=? ORDER BY created_at DESC LIMIT 60",
            (sid, cutoff)
        ).fetchall()

    if not current or not past:
        return {"related": []}

    current_text = (current["title"] or "") + " " + (first_msg["content"][:400] if first_msg else "")
    current_kw = keywords(current_text)
    if not current_kw:
        return {"related": []}

    scored = []
    for row in past:
        row_kw = keywords(row["title"])
        overlap = len(current_kw & row_kw)
        if overlap >= 1:
            scored.append((overlap, dict(row)))

    scored.sort(key=lambda x: -x[0])
    top = [
        {"id": r["id"], "title": r["title"], "date": r["created_at"][:10]}
        for _, r in scored[:2]
    ]
    return {"related": top}


@app.get("/api/sessions/{sid}/messages")
async def get_messages(sid: str):
    with get_db() as conn:
        session = conn.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
        if not session:
            raise HTTPException(404, "not found")
        rows = conn.execute(
            "SELECT role, content, created_at FROM messages WHERE session_id=? ORDER BY id", (sid,)
        ).fetchall()
    return {"session": dict(session), "messages": [dict(r) for r in rows]}


@app.post("/api/sessions/{sid}/think")
async def think(sid: str, request: Request):
    uid = get_uid_from_request(request)

    # Usage limit check
    if not is_pro_user(uid):
        used = get_daily_usage(uid)
        if used >= FREE_DAILY_LIMIT:
            raise HTTPException(402, f"Daily limit reached ({FREE_DAILY_LIMIT} sessions). Upgrade to Pro for unlimited thinking.")

    body = await request.json()
    user_msg = body.get("message", "").strip()

    with get_db() as conn:
        session = conn.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
        if not session:
            raise HTTPException(404, "not found")
        rows = conn.execute(
            "SELECT role, content FROM messages WHERE session_id=? ORDER BY id", (sid,)
        ).fetchall()
        history = [dict(r) for r in rows]

    profile = get_profile()
    memories = get_user_memories(uid)
    is_followup = any(m["role"] == "assistant" for m in history)
    system = build_system_prompt(is_followup, profile, memories)

    gemini_contents = []
    for m in history:
        role = "user" if m["role"] == "user" else "model"
        gemini_contents.append(
            types.Content(role=role, parts=[types.Part(text=m["content"])])
        )
    if user_msg:
        gemini_contents.append(
            types.Content(role="user", parts=[types.Part(text=user_msg)])
        )

    full: list[str] = []
    is_first_reply = not is_followup

    async def stream():
        try:
            stream_resp = await client.aio.models.generate_content_stream(
                model=GEMINI_MODEL,
                contents=gemini_contents,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    max_output_tokens=1400,
                    temperature=1.0,
                )
            )
            async for chunk in stream_resp:
                if chunk.text:
                    full.append(chunk.text)
                    yield f"data: {json.dumps({'token': chunk.text})}\n\n"

            now = datetime.utcnow().isoformat()
            ai_text = "".join(full)
            with get_db() as conn:
                if user_msg:
                    conn.execute(
                        "INSERT INTO messages (session_id, role, content, created_at) VALUES (?,?,?,?)",
                        (sid, "user", user_msg, now)
                    )
                conn.execute(
                    "INSERT INTO messages (session_id, role, content, created_at) VALUES (?,?,?,?)",
                    (sid, "assistant", ai_text, now)
                )
                conn.execute("UPDATE sessions SET updated_at=? WHERE id=?", (now, sid))

            increment_usage(uid)
            yield "data: [DONE]\n\n"

            if is_first_reply:
                asyncio.create_task(analyze_and_update_profile(sid))
            asyncio.create_task(detect_and_schedule_followup(sid))
            # Only extract memories when user provides substantive input (saves API cost)
            user_text_len = len(user_msg) if user_msg else len(history[0]["content"]) if history else 0
            if user_text_len >= 40:
                conv_text = "\n".join(f"{m['role']}: {m['content'][:200]}" for m in history[-4:])
                if user_msg:
                    conv_text += f"\nuser: {user_msg[:200]}\nassistant: {ai_text[:300]}"
                asyncio.create_task(extract_and_store_memories(uid, conv_text))

        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")


@app.get("/api/memories")
async def get_memories_api(request: Request):
    uid = get_uid_from_request(request)
    memories = get_user_memories(uid)
    with get_db() as conn:
        rows = conn.execute(
            "SELECT fact, created_at FROM user_memory WHERE uid=? ORDER BY created_at DESC LIMIT 20",
            (uid,),
        ).fetchall()
    items = [{"fact": r["fact"], "created_at": r["created_at"]} for r in rows]
    return {"memories": memories, "items": items, "count": len(memories)}


@app.delete("/api/memories")
async def delete_memory_api(request: Request):
    uid = get_uid_from_request(request)
    body = await request.json()
    fact = body.get("fact", "").strip()
    if not fact:
        raise HTTPException(400, "fact required")
    with get_db() as conn:
        conn.execute("DELETE FROM user_memory WHERE uid=? AND fact=?", (uid, fact))
    return {"ok": True}


@app.get("/api/profile")
async def get_profile_api():
    return get_profile()


@app.get("/api/followups")
async def list_followups():
    with get_db() as conn:
        rows = conn.execute("""
            SELECT f.id, f.session_id, f.decision, f.followup_date,
                   f.status, f.outcome, f.insight, f.created_at, f.updated_at,
                   s.title as session_title
            FROM decision_followups f
            JOIN sessions s ON f.session_id = s.id
            ORDER BY f.followup_date ASC
        """).fetchall()
    return [dict(r) for r in rows]


@app.post("/api/followups/{fid}/respond")
async def respond_to_followup(fid: int, request: Request):
    body = await request.json()
    outcome = body.get("outcome", "").strip()
    if not outcome:
        raise HTTPException(400, "outcome required")

    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM decision_followups WHERE id=?", (fid,)
        ).fetchone()
        if not row:
            raise HTTPException(404, "not found")

    decision = row["decision"]
    created_at = row["created_at"]
    try:
        created_dt = datetime.fromisoformat(created_at)
        days_elapsed = (datetime.utcnow() - created_dt).days
    except Exception:
        days_elapsed = FOLLOWUP_DAYS

    profile = get_profile()
    insight = await generate_outcome_insight(decision, outcome, profile, days_elapsed)

    now = datetime.utcnow().isoformat()
    with get_db() as conn:
        conn.execute(
            "UPDATE decision_followups SET status='done', outcome=?, insight=?, updated_at=? WHERE id=?",
            (outcome, insight, now, fid)
        )

    # Background: extract decision-pattern learnings → update DNA
    asyncio.create_task(update_dna_from_outcome(decision, outcome, insight))

    return {"ok": True, "insight": insight}


@app.get("/api/sessions/{sid}/export")
async def export_session(sid: str):
    with get_db() as conn:
        session = conn.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
        if not session:
            raise HTTPException(404, "not found")
        rows = conn.execute(
            "SELECT role, content, created_at FROM messages WHERE session_id=? ORDER BY id", (sid,)
        ).fetchall()
    lines = [f"# {session['title']}", f"*Clarity · {session['created_at'][:10]}*", ""]
    for m in rows:
        lines += [f"## {'You' if m['role']=='user' else 'Clarity'}", m["content"], ""]
    return PlainTextResponse(
        "\n".join(lines),
        headers={"Content-Disposition": f'attachment; filename="clarity-{sid}.md"'}
    )


@app.delete("/api/sessions/{sid}")
async def delete_session(sid: str):
    with get_db() as conn:
        conn.execute("DELETE FROM messages WHERE session_id=?", (sid,))
        conn.execute("DELETE FROM decision_followups WHERE session_id=?", (sid,))
        conn.execute("DELETE FROM sessions WHERE id=?", (sid,))
    return {"ok": True}


@app.get("/api/usage")
async def get_usage(request: Request):
    uid = get_uid_from_request(request)
    used = get_daily_usage(uid)
    pro = is_pro_user(uid)
    return {
        "uid": uid,
        "used": used,
        "limit": FREE_DAILY_LIMIT,
        "pro": pro,
        "remaining": None if pro else max(0, FREE_DAILY_LIMIT - used),
        "stripe_url": STRIPE_PAYMENT_LINK,
    }


@app.post("/api/pro/unlock")
async def unlock_pro(request: Request):
    uid = get_uid_from_request(request)
    body = await request.json()
    code = body.get("code", "").strip().upper()
    if code not in VALID_PRO_CODES:
        raise HTTPException(400, "Invalid code")
    now = datetime.utcnow().isoformat()
    with get_db() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO pro_users (uid, unlocked_at, code) VALUES (?,?,?)",
            (uid, now, code)
        )
    return {"ok": True, "message": "Pro unlocked! Unlimited thinking sessions, no limits."}


@app.post("/api/sessions/{sid}/perspectives")
async def get_perspectives(sid: str):
    """Generate 4 decision lenses from the conversation: Stoic, Devil's Advocate, Entrepreneur, Analyst."""
    with get_db() as conn:
        session = conn.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
        if not session:
            raise HTTPException(404, "not found")
        rows = conn.execute(
            "SELECT role, content FROM messages WHERE session_id=? ORDER BY id", (sid,)
        ).fetchall()
    history = [dict(r) for r in rows]
    if not any(m["role"] == "assistant" for m in history):
        raise HTTPException(400, "No conversation to analyze yet")

    # Use last 12 messages to stay focused + within token budget
    conv_text = "\n".join(
        f"{'User' if m['role'] == 'user' else 'Clarity'}: {m['content'][:400]}"
        for m in history[-12:]
    )

    prompt = f"""Analyze this decision-making conversation and provide 4 distinct lenses. Each lens must be 2-3 sentences, grounded specifically in what was discussed — no generic advice.

CONVERSATION:
{conv_text}

Respond ONLY with valid JSON in this exact format:
{{
  "stoic": "The Stoic lens: what is truly within their control vs what must be accepted? What do they need to let go of?",
  "devil": "The Devil's Advocate lens: the strongest counterargument or hidden risk to their current direction?",
  "entrepreneur": "The Entrepreneur lens: from a bias-toward-action view — what's the fastest low-cost test they could run?",
  "analyst": "The Analyst lens: what specific data, evidence, or information is missing that would most change this decision?"
}}"""

    try:
        resp = await client.aio.models.generate_content(
            model=GEMINI_MODEL,
            contents=[types.Content(role="user", parts=[types.Part(text=prompt)])],
            config=types.GenerateContentConfig(
                max_output_tokens=700,
                temperature=1.0,
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            )
        )
        raw = resp.text or ""
        # Extract JSON robustly
        match = re.search(r'\{[\s\S]+\}', raw)
        if match:
            data = json.loads(match.group())
        else:
            data = json.loads(raw)
        return {
            "stoic": data.get("stoic", ""),
            "devil": data.get("devil", ""),
            "entrepreneur": data.get("entrepreneur", ""),
            "analyst": data.get("analyst", ""),
        }
    except json.JSONDecodeError:
        raise HTTPException(500, "Could not parse perspectives response")
    except Exception as e:
        raise HTTPException(500, str(e))


@app.post("/api/sessions/{sid}/pulse")
async def get_emotional_pulse(sid: str):
    """Analyze cognitive-emotional state during decision-making. Returns confidence, clarity, state, and signal."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT role, content FROM messages WHERE session_id=? ORDER BY id", (sid,)
        ).fetchall()
    msgs = [dict(r) for r in rows]
    if not any(m["role"] == "assistant" for m in msgs):
        return {"confidence": "medium", "state": "neutral", "clarity": 3, "signal": ""}

    recent = msgs[-6:]
    conv = "\n".join(
        f"{'User' if m['role'] == 'user' else 'Clarity'}: {m['content'][:350]}"
        for m in recent
    )
    prompt = f"""Analyze this thinking session. The user is working through a decision or problem with an AI thinking partner.

{conv}

Based on how the USER is thinking and writing, return ONLY valid JSON:
{{"confidence": "low|medium|high", "state": "anxious|conflicted|cautious|neutral|curious|energized", "clarity": 1, "signal": "one short insight about their cognitive-emotional state"}}

clarity is 1-5 (1=scattered thinking, 5=very clear structured thinking). No markdown, no explanation."""

    try:
        resp = await client.aio.models.generate_content(
            model=GEMINI_MODEL,
            contents=[types.Content(role="user", parts=[types.Part(text=prompt)])],
            config=types.GenerateContentConfig(
                max_output_tokens=120,
                temperature=0.3,
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            )
        )
        raw = (resp.text or "").strip()
        m = re.search(r'\{[\s\S]+?\}', raw)
        if m:
            data = json.loads(m.group())
            return {
                "confidence": data.get("confidence", "medium"),
                "state": data.get("state", "neutral"),
                "clarity": max(1, min(5, int(data.get("clarity", 3)))),
                "signal": str(data.get("signal", ""))[:140],
            }
    except Exception:
        pass
    return {"confidence": "medium", "state": "neutral", "clarity": 3, "signal": ""}


@app.post("/api/sessions/{sid}/contrast")
async def get_thought_contrast(sid: str):
    """Compare current session to past DNA snapshots — surfaces personal thinking evolution."""
    # Get DNA snapshots (need at least 2 for comparison)
    with get_db() as conn:
        snap_rows = conn.execute(
            "SELECT snapshot, created_at FROM dna_snapshots ORDER BY id DESC LIMIT 2"
        ).fetchall()
        msg_rows = conn.execute(
            "SELECT role, content FROM messages WHERE session_id=? ORDER BY id DESC LIMIT 6", (sid,)
        ).fetchall()

    if len(snap_rows) < 2:
        return {"has_insight": False}

    current_snap = json.loads(snap_rows[0]["snapshot"])
    old_snap = json.loads(snap_rows[1]["snapshot"])
    old_date = snap_rows[1]["created_at"][:10]

    msgs = list(reversed([dict(r) for r in msg_rows]))
    if not any(m["role"] == "assistant" for m in msgs):
        return {"has_insight": False}

    session_preview = "\n".join(
        f"{'User' if m['role'] == 'user' else 'Clarity'}: {m['content'][:250]}"
        for m in msgs[-4:]
    )

    def snap_summary(s: dict) -> str:
        parts = []
        if s.get("decision_style"): parts.append(f"Decision style: {s['decision_style'][:120]}")
        if s.get("recurring_tensions"):
            t = s["recurring_tensions"]
            tensions = json.loads(t) if isinstance(t, str) else t
            if tensions: parts.append(f"Tensions: {tensions[0][:100]}")
        if s.get("blind_spots"): parts.append(f"Blind spots: {str(s['blind_spots'])[:100]}")
        return " | ".join(parts) if parts else "general thinking patterns"

    old_summary = snap_summary(old_snap)
    new_summary = snap_summary(current_snap)

    prompt = f"""You are analyzing how a person's decision-making has evolved over time.

PAST THINKING PATTERN (from {old_date}):
{old_summary}

CURRENT THINKING PATTERN (most recent):
{new_summary}

CURRENT SESSION (what they're working on now):
{session_preview}

Write ONE concise sentence (max 20 words) that highlights a specific, genuine shift in how this person approaches decisions.
Be specific, not generic. Reference the actual patterns above. Start with "Your" or "You're" or "You've".
If there's no meaningful difference, return exactly: NO_CONTRAST
Only output the sentence, nothing else."""

    try:
        resp = await client.aio.models.generate_content(
            model=GEMINI_MODEL,
            contents=[types.Content(role="user", parts=[types.Part(text=prompt)])],
            config=types.GenerateContentConfig(
                max_output_tokens=60,
                temperature=0.4,
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            )
        )
        raw = (resp.text or "").strip().strip('"')
        if raw and raw != "NO_CONTRAST" and len(raw) > 10:
            # Calculate relative time
            try:
                from datetime import datetime as dt
                old_dt = dt.fromisoformat(old_date)
                delta = dt.utcnow() - old_dt
                days = delta.days
                if days < 14:
                    since = f"{days}d ago"
                elif days < 60:
                    since = f"{days // 7}w ago"
                else:
                    since = f"{days // 30}mo ago"
            except Exception:
                since = "earlier"
            return {"has_insight": True, "growth": raw, "since": since}
    except Exception:
        pass
    return {"has_insight": False}


@app.get("/api/profile/timeline")
async def get_profile_timeline():
    """Return DNA snapshots for the growth timeline (newest first)."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, snapshot, created_at FROM dna_snapshots ORDER BY id DESC LIMIT 8"
        ).fetchall()
    snapshots = []
    for r in rows:
        try:
            data = json.loads(r["snapshot"])
            data["created_at"] = r["created_at"]
            snapshots.append(data)
        except Exception:
            pass
    return {"snapshots": snapshots}


@app.get("/api/stats")
async def get_stats():
    """Aggregate decision stats for the sidebar stats widget."""
    with get_db() as conn:
        total = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
        cutoff = (datetime.utcnow() - timedelta(days=30)).isoformat()
        this_month = conn.execute(
            "SELECT COUNT(*) FROM sessions WHERE created_at >= ?", (cutoff,)
        ).fetchone()[0]
        tracked = conn.execute("SELECT COUNT(*) FROM decision_followups").fetchone()[0]
        resolved = conn.execute(
            "SELECT COUNT(*) FROM decision_followups WHERE status='completed'"
        ).fetchone()[0]
    return {"total": total, "this_month": this_month, "tracked": tracked, "resolved": resolved}


@app.get("/api/streak")
async def get_streak() -> dict:
    """Return current consecutive daily session streak and all-time best."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT DISTINCT DATE(created_at) as day FROM sessions ORDER BY day DESC LIMIT 60"
        ).fetchall()
    if not rows:
        return {"streak": 0, "best": 0}

    days = [row["day"] for row in rows]
    today = datetime.utcnow().date()
    yesterday = (today - timedelta(days=1)).date()

    last = datetime.strptime(days[0], "%Y-%m-%d").date()
    if last < yesterday:
        return {"streak": 0, "best": 0}

    # Current streak
    streak = 1
    for i in range(1, len(days)):
        a = datetime.strptime(days[i - 1], "%Y-%m-%d").date()
        b = datetime.strptime(days[i], "%Y-%m-%d").date()
        if (a - b).days == 1:
            streak += 1
        else:
            break

    # All-time best streak
    best = run = 1
    for i in range(1, len(days)):
        a = datetime.strptime(days[i - 1], "%Y-%m-%d").date()
        b = datetime.strptime(days[i], "%Y-%m-%d").date()
        if (a - b).days == 1:
            run += 1
            best = max(best, run)
        else:
            run = 1

    return {"streak": streak, "best": best}


@app.get("/api/activity")
async def get_activity() -> dict:
    """Return daily session counts for last 91 days — powers the activity heatmap."""
    cutoff = (datetime.utcnow() - timedelta(days=91)).date().isoformat()
    with get_db() as conn:
        rows = conn.execute(
            "SELECT DATE(created_at) as day, COUNT(*) as cnt FROM sessions "
            "WHERE created_at >= ? GROUP BY day",
            (cutoff,),
        ).fetchall()
    return {"days": {row["day"]: row["cnt"] for row in rows}}


@app.get("/api/search")
async def search_sessions(q: str = ""):
    """Full-text search across session titles and message content."""
    q = q.strip()
    if len(q) < 2:
        return {"results": []}
    pattern = f"%{q}%"
    with get_db() as conn:
        rows = conn.execute("""
            SELECT DISTINCT s.id, s.title, s.created_at, s.updated_at
            FROM sessions s
            LEFT JOIN messages m ON m.session_id = s.id
            WHERE s.title LIKE ? OR m.content LIKE ?
            ORDER BY s.updated_at DESC
            LIMIT 15
        """, (pattern, pattern)).fetchall()
        results = []
        for r in rows:
            match_msg = conn.execute(
                "SELECT content FROM messages WHERE session_id=? AND content LIKE ? ORDER BY id LIMIT 1",
                (r["id"], pattern)
            ).fetchone()
            snippet = ""
            if match_msg:
                content = match_msg["content"]
                idx = content.lower().find(q.lower())
                if idx >= 0:
                    start = max(0, idx - 30)
                    end = min(len(content), idx + 100)
                    snippet = ("…" if start > 0 else "") + content[start:end] + ("…" if end < len(content) else "")
                else:
                    snippet = content[:130]
            results.append({
                "id": r["id"],
                "title": r["title"],
                "created_at": r["created_at"],
                "snippet": snippet,
            })
    return {"results": results}


@app.post("/api/subscribe")
async def subscribe_digest(request: Request):
    """Subscribe a UID to weekly email digest."""
    uid = get_uid_from_request(request)
    body = await request.json()
    email = body.get("email", "").strip().lower()
    if not email or "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(400, "Valid email required")
    now = datetime.utcnow().isoformat()
    with get_db() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO user_emails (uid, email, subscribed_at) VALUES (?,?,?)",
            (uid, email, now)
        )
    return {"ok": True, "message": "Subscribed! You'll get your weekly decision digest every Monday."}


WEEKLY_DIGEST_PROMPT = """You are Clarity — an AI thinking partner. Generate a personalized weekly digest for this user.

## Their recent thinking sessions (last 14 days):
{sessions}

## Unresolved decisions awaiting check-in:
{followups}

## Their Thinking DNA profile:
{dna}

Write a concise, personal weekly digest (150-200 words) with this structure:

**This Week's Thinking**
[2-3 sentences summarizing the main decisions/themes they explored]

**Still Open**
[1-2 sentences about unresolved decisions they should revisit]

**What Clarity Sees**
[1-2 sentences about a pattern in their thinking this week, connected to their DNA profile]

**One Question to Sit With**
[A single powerful question for the week ahead]

Be specific, not generic. Reference actual content from their sessions. No platitudes."""


@app.post("/api/weekly-digest")
async def generate_weekly_digest(request: Request):
    """Generate a personalized weekly digest using Gemini."""
    uid = get_uid_from_request(request)
    cutoff = (datetime.utcnow() - timedelta(days=14)).isoformat()

    with get_db() as conn:
        recent_sessions = conn.execute(
            "SELECT id, title, created_at FROM sessions WHERE created_at >= ? ORDER BY created_at DESC LIMIT 10",
            (cutoff,)
        ).fetchall()
        pending_followups = conn.execute(
            "SELECT decision, followup_date FROM decision_followups WHERE status='pending' ORDER BY followup_date ASC LIMIT 5"
        ).fetchall()
        email_row = conn.execute("SELECT email FROM user_emails WHERE uid=?", (uid,)).fetchone()

    profile = get_profile()

    if not recent_sessions and profile.get("session_count", 0) == 0:
        return {
            "digest": "Start a few thinking sessions with Clarity this week, and I'll have a personalized digest ready for you.",
            "subscribed_email": None,
            "has_content": False,
        }

    sessions_text = "\n".join(
        f"- {s['title']} ({s['created_at'][:10]})" for s in recent_sessions
    ) or "No sessions in the last 14 days."

    followups_text = "\n".join(
        f"- {f['decision']} (due {f['followup_date']})" for f in pending_followups
    ) or "No pending check-ins."

    dna_parts = []
    if profile.get("decision_style"):
        dna_parts.append(f"Decision style: {profile['decision_style']}")
    if profile.get("recurring_tensions"):
        dna_parts.append(f"Recurring tensions: {'; '.join(profile['recurring_tensions'][:2])}")
    if profile.get("outcome_insights"):
        dna_parts.append(f"Past decisions revealed: {'; '.join(profile['outcome_insights'][:2])}")
    dna_text = "\n".join(dna_parts) or "Profile still building (need 2+ sessions)."

    prompt = WEEKLY_DIGEST_PROMPT.format(
        sessions=sessions_text,
        followups=followups_text,
        dna=dna_text,
    )

    try:
        resp = await client.aio.models.generate_content(
            model=GEMINI_MODEL,
            contents=[types.Content(role="user", parts=[types.Part(text=prompt)])],
            config=types.GenerateContentConfig(
                max_output_tokens=500,
                temperature=1.0,
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            )
        )
        digest_text = (resp.text or "").strip()
    except Exception as e:
        digest_text = f"Could not generate digest: {e}"

    return {
        "digest": digest_text,
        "subscribed_email": email_row["email"] if email_row else None,
        "has_content": bool(recent_sessions),
        "session_count": len(recent_sessions),
        "pending_checkins": len(pending_followups),
    }


# ── Share helpers ────────────────────────────────────────────────────────────

def html_escape(text: str) -> str:
    return (str(text)
        .replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        .replace('"', "&quot;").replace("'", "&#x27;"))


def extract_map_section(text: str, start: str, ends: list) -> str:
    i = text.find(start)
    if i == -1:
        return ""
    from_idx = i + len(start)
    to_idx = len(text)
    for e in ends:
        j = text.find(e, from_idx)
        if j != -1 and j < to_idx:
            to_idx = j
    return text[from_idx:to_idx].strip()


EMOJI_ENDS = ["🎯 CORE TENSION", "🔍 HIDDEN ASSUMPTION", "❓ THE KEY QUESTION",
              "🗺️ UNEXPLORED ANGLES", "💡 NEXT MOVE"]


def build_share_page(session: dict, messages: list[dict]) -> str:
    title = session.get("title", "A Thinking Session")
    date = session.get("created_at", "")[:10]

    ai_msgs = [m["content"] for m in messages if m["role"] == "assistant"]
    last_ai = ai_msgs[-1] if ai_msgs else ""

    tension = extract_map_section(last_ai, "🎯 CORE TENSION",
        [s for s in EMOJI_ENDS if s != "🎯 CORE TENSION"])
    assumption = extract_map_section(last_ai, "🔍 HIDDEN ASSUMPTION",
        [s for s in EMOJI_ENDS if s != "🔍 HIDDEN ASSUMPTION"])
    question = extract_map_section(last_ai, "❓ THE KEY QUESTION",
        [s for s in EMOJI_ENDS if s != "❓ THE KEY QUESTION"])
    move = extract_map_section(last_ai, "💡 NEXT MOVE",
        [s for s in EMOJI_ENDS if s != "💡 NEXT MOVE"])

    map_cards = ""
    if tension:
        map_cards += f'<div class="map-card card-tension"><div class="card-label">⚡ Core Tension</div><div class="card-body">{html_escape(tension)}</div></div>'
    if assumption:
        map_cards += f'<div class="map-card card-assumption"><div class="card-label">⚠ Hidden Assumption</div><div class="card-body">{html_escape(assumption)}</div></div>'
    if question:
        map_cards += f'<div class="map-card card-question"><div class="card-label">❓ Key Question</div><div class="card-body">{html_escape(question)}</div></div>'
    if move:
        map_cards += f'<div class="map-card card-move"><div class="card-label">→ Next Move</div><div class="card-body">{html_escape(move)}</div></div>'

    map_section = f'<div class="map-section"><div class="map-grid">{map_cards}</div></div>' if map_cards else ""

    conv_html = ""
    for m in messages:
        role_label = "You" if m["role"] == "user" else "Clarity"
        css = "msg-user" if m["role"] == "user" else "msg-clarity"
        conv_html += f'<div class="msg {css}"><div class="msg-role">{role_label}</div><div class="msg-content">{html_escape(m["content"])}</div></div>'

    return SHARE_PAGE_TEMPLATE.format(
        title=html_escape(title),
        date=date,
        map_section=map_section,
        conv_html=conv_html,
    )


def share_not_found_html() -> str:
    return """<!DOCTYPE html><html><head><title>Not Found · Clarity</title>
<style>*{margin:0;padding:0;box-sizing:border-box}body{font-family:system-ui;display:flex;align-items:center;justify-content:center;height:100vh;background:#f7f7f5;color:#1a1a18}.box{text-align:center;padding:0 24px}.icon{font-size:32px;margin-bottom:16px;color:#e5e5e2}.h{font-size:22px;font-weight:700;margin-bottom:8px}.p{font-size:14px;color:#9b9b93;margin-bottom:24px}a{background:#2563eb;color:#fff;padding:10px 20px;border-radius:8px;text-decoration:none;font-size:14px;font-weight:600}</style>
</head><body><div class="box"><div class="icon">◇</div><div class="h">Session not found</div><div class="p">This link may have expired or been made private.</div><a href="/">Start your own thinking session →</a></div></body></html>"""


SHARE_PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title} · Clarity</title>
<meta property="og:title" content="{title}">
<meta property="og:description" content="A structured thinking session with Clarity — AI thinking partner">
<meta property="og:type" content="article">
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
:root{{--bg:#f7f7f5;--surface:#fff;--border:#e5e5e2;--text:#1a1a18;--muted:#9b9b93;--accent:#2563eb;--accent-bg:#eff6ff;--accent-border:#bfdbfe;--red:#dc2626;--amber:#d97706}}
body{{font-family:-apple-system,BlinkMacSystemFont,'Inter',sans-serif;background:var(--bg);color:var(--text);line-height:1.6}}
nav{{position:sticky;top:0;background:rgba(255,255,255,.92);backdrop-filter:blur(12px);border-bottom:1px solid var(--border);padding:0 24px;height:52px;display:flex;align-items:center;justify-content:space-between;z-index:10}}
.logo{{display:flex;align-items:center;gap:7px;font-size:16px;font-weight:700;color:var(--text);text-decoration:none}}
.logo-icon{{color:var(--accent)}}
.nav-cta{{background:var(--text);color:#fff;padding:7px 16px;border-radius:7px;font-size:13px;font-weight:600;text-decoration:none}}
.nav-cta:hover{{opacity:.85}}
.hero{{max-width:680px;margin:0 auto;padding:48px 24px 28px}}
.share-badge{{display:inline-flex;align-items:center;gap:6px;background:var(--accent-bg);border:1px solid var(--accent-border);border-radius:20px;padding:4px 12px;font-size:11px;font-weight:700;color:var(--accent);text-transform:uppercase;letter-spacing:.5px;margin-bottom:16px}}
.session-title{{font-size:clamp(20px,4vw,32px);font-weight:700;letter-spacing:-.4px;line-height:1.3;margin-bottom:8px}}
.session-date{{font-size:13px;color:var(--muted)}}
.map-section{{max-width:680px;margin:0 auto;padding:0 24px 28px}}
.map-grid{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}
@media(max-width:560px){{.map-grid{{grid-template-columns:1fr}}}}
.map-card{{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:18px;position:relative;overflow:hidden}}
.map-card::before{{content:'';position:absolute;top:0;left:0;right:0;height:3px;border-radius:12px 12px 0 0}}
.card-tension::before{{background:var(--red)}}
.card-assumption::before{{background:var(--amber)}}
.card-question::before{{background:var(--accent)}}
.card-move{{background:var(--text);color:#fff;border-color:transparent}}
.card-move::before{{display:none}}
.card-label{{font-size:10px;font-weight:800;text-transform:uppercase;letter-spacing:.6px;margin-bottom:8px;opacity:.55}}
.card-body{{font-size:14px;line-height:1.6}}
.card-question .card-body{{color:var(--accent);font-weight:500}}
.conv-section{{max-width:680px;margin:0 auto;padding:0 24px 28px}}
.conv-label{{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.6px;color:var(--muted);margin-bottom:14px}}
.msg{{margin-bottom:14px;border-radius:10px;padding:16px 18px}}
.msg-role{{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.5px;margin-bottom:6px}}
.msg-user{{background:var(--accent-bg);border:1px solid var(--accent-border)}}
.msg-user .msg-role{{color:var(--accent)}}
.msg-clarity{{background:var(--surface);border:1px solid var(--border)}}
.msg-clarity .msg-role{{color:var(--muted)}}
.msg-content{{font-size:15px;line-height:1.7;white-space:pre-wrap}}
.cta-section{{background:var(--text);color:#fff;padding:60px 24px;margin-top:12px}}
.cta-inner{{max-width:520px;margin:0 auto;text-align:center}}
.cta-eyebrow{{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.8px;opacity:.45;margin-bottom:12px}}
.cta-headline{{font-size:clamp(20px,4vw,32px);font-weight:700;letter-spacing:-.4px;margin-bottom:12px}}
.cta-sub{{font-size:15px;opacity:.6;margin-bottom:28px;line-height:1.65}}
.cta-btn{{display:inline-block;background:#fff;color:var(--text);padding:14px 28px;border-radius:10px;font-size:15px;font-weight:700;text-decoration:none}}
.cta-btn:hover{{opacity:.9}}
.cta-fine{{font-size:12px;opacity:.35;margin-top:16px}}
</style>
</head>
<body>
<nav>
  <a href="/" class="logo"><span class="logo-icon">◇</span> Clarity</a>
  <a href="/" class="nav-cta">Start thinking →</a>
</nav>
<div class="hero">
  <div class="share-badge">◇ Thinking Session</div>
  <h1 class="session-title">{title}</h1>
  <div class="session-date">{date} · shared via Clarity</div>
</div>
{map_section}
<div class="conv-section">
  <div class="conv-label">Full Conversation</div>
  {conv_html}
</div>
<div class="cta-section">
  <div class="cta-inner">
    <div class="cta-eyebrow">Ready to think clearly?</div>
    <div class="cta-headline">Think before you decide.</div>
    <div class="cta-sub">Every important decision deserves structured thinking. Clarity asks the questions your advisors would — free to start.</div>
    <a href="/" class="cta-btn">Start your own session →</a>
    <div class="cta-fine">Free · No credit card needed</div>
  </div>
</div>
</body>
</html>"""


# ── Share endpoints ───────────────────────────────────────────────────────────

@app.post("/api/sessions/{sid}/share")
async def share_session(sid: str, request: Request):
    """Make a session publicly shareable, return the share URL."""
    with get_db() as conn:
        session = conn.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
        if not session:
            raise HTTPException(404, "not found")
        share_id = session["share_id"] or str(uuid.uuid4()).replace("-", "")[:12]
        conn.execute(
            "UPDATE sessions SET share_id=?, is_public=1 WHERE id=?",
            (share_id, sid)
        )

    host = request.headers.get("host", "localhost:8765")
    scheme = request.headers.get("x-forwarded-proto", "http")
    share_url = f"{scheme}://{host}/s/{share_id}"
    return {"share_url": share_url, "share_id": share_id}


@app.delete("/api/sessions/{sid}/share")
async def unshare_session(sid: str):
    """Make a session private again."""
    with get_db() as conn:
        conn.execute("UPDATE sessions SET is_public=0 WHERE id=?", (sid,))
    return {"ok": True}


@app.get("/s/{share_id}", response_class=HTMLResponse)
async def shared_session(share_id: str):
    """Public read-only view of a shared session."""
    with get_db() as conn:
        session = conn.execute(
            "SELECT * FROM sessions WHERE share_id=? AND is_public=1", (share_id,)
        ).fetchone()
        if not session:
            return HTMLResponse(content=share_not_found_html(), status_code=404)
        rows = conn.execute(
            "SELECT role, content FROM messages WHERE session_id=? ORDER BY id",
            (session["id"],)
        ).fetchall()
        messages = [dict(r) for r in rows]
    return HTMLResponse(content=build_share_page(dict(session), messages))


@app.get("/landing", response_class=HTMLResponse)
async def landing():
    """Serve the marketing landing page."""
    landing_path = os.path.join(os.path.dirname(__file__), "..", "clarity-landing", "index.html")
    try:
        with open(landing_path) as f:
            return HTMLResponse(content=f.read())
    except FileNotFoundError:
        return HTMLResponse(content="<h1>Landing page not found</h1>", status_code=404)


@app.get("/", response_class=HTMLResponse)
async def index():
    return HTMLResponse(content=HTML_APP)


# ── Frontend ─────────────────────────────────────────────────────────────────
HTML_APP = r"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<script>
(function(){var t=localStorage.getItem('clarity_theme');if(t)document.documentElement.setAttribute('data-theme',t);})();
</script>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
<title>Clarity — Think Clearly</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
:root{
  --bg:#f7f7f5;--surface:#fff;--border:#e5e5e2;--text:#1a1a18;--muted:#9b9b93;
  --accent:#2563eb;--accent-bg:#eff6ff;--accent-border:#bfdbfe;
  --red:#dc2626;--amber:#d97706;--green:#16a34a;--purple:#7c3aed;
  --r:10px;--sh:0 1px 3px rgba(0,0,0,.06),0 4px 16px rgba(0,0,0,.04);
}
[data-theme="dark"]{
  --bg:#111110;--surface:#1c1c1a;--border:rgba(255,255,255,.1);
  --text:#e8e8e0;--muted:rgba(255,255,255,.38);
  --accent:#4f8df7;--accent-bg:rgba(79,141,247,.12);--accent-border:rgba(79,141,247,.28);
  --red:#f87171;--amber:#fbbf24;--green:#4ade80;--purple:#a78bfa;
  --sh:0 1px 3px rgba(0,0,0,.4),0 4px 16px rgba(0,0,0,.25);
}
[data-theme="dark"] .onboarding-card{background:#1c1c1a;color:var(--text)}
[data-theme="dark"] .onboarding-chip{background:#111110;color:var(--text);border-color:var(--border)}
[data-theme="dark"] .onboarding-input{background:#111110}
[data-theme="dark"] .plan.pro{background:rgba(79,141,247,.08);border-color:rgba(79,141,247,.3)}
[data-theme="dark"] .timeline-diff{background:rgba(74,222,128,.05);border-color:rgba(74,222,128,.2)}
[data-theme="dark"] .hint-bar{background:rgba(79,141,247,.12);border-color:rgba(79,141,247,.25);color:#93c5fd}
[data-theme="dark"] mark.hl{background:rgba(250,204,21,.2);color:var(--text)}
body{font-family:-apple-system,BlinkMacSystemFont,'Inter',sans-serif;background:var(--bg);color:var(--text);height:100vh;display:flex;flex-direction:column;overflow:hidden;font-size:15px;line-height:1.7;-webkit-font-smoothing:antialiased;-moz-osx-font-smoothing:grayscale;text-rendering:optimizeLegibility;font-feature-settings:'cv01','cv09'}
header{display:flex;align-items:center;justify-content:space-between;padding:0 20px;height:52px;background:var(--surface);border-bottom:1px solid var(--border);flex-shrink:0;gap:12px}
.logo{display:flex;align-items:center;gap:8px;font-size:15.5px;font-weight:800;letter-spacing:-.4px}
.logo-diamond{color:var(--accent)}
.tagline{font-size:12px;color:var(--muted)}
.badge{font-size:11px;background:var(--bg);border:1px solid var(--border);border-radius:20px;padding:3px 10px;color:var(--muted)}

.app{display:flex;flex:1;overflow:hidden}

/* Sidebar */
aside{width:240px;flex-shrink:0;background:var(--surface);border-right:1px solid var(--border);display:flex;flex-direction:column;overflow:hidden}
.sidebar-tabs{display:flex;border-bottom:1px solid var(--border);flex-shrink:0}
.sidebar-tab{flex:1;padding:10px 0;text-align:center;font-size:11.5px;font-weight:600;color:var(--muted);cursor:pointer;border-bottom:2px solid transparent;transition:color .12s,border-color .12s;position:relative}
.sidebar-tab.active{color:var(--accent);border-bottom-color:var(--accent)}
.sidebar-tab:hover:not(.active){color:var(--text)}
.sidebar-pane{flex:1;overflow-y:auto;display:none}
.sidebar-pane.active{display:flex;flex-direction:column;animation:paneIn .14s ease}
@keyframes paneIn{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:translateY(0)}}

/* Sessions tab */
.sessions-header{padding:12px 12px 8px;display:flex;align-items:center;justify-content:space-between;flex-shrink:0}
.sessions-label{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.6px;color:var(--muted)}
.btn-new{background:var(--text);color:#fff;border:none;padding:4px 10px;border-radius:5px;font-size:11px;font-weight:500;cursor:pointer}
.btn-new:hover{background:#333}
.btn-new:active{transform:scale(.95)}
.session-list{flex:1;overflow-y:auto;padding:0 8px 12px}
.session-item{padding:9px 10px 9px 12px;border-radius:7px;cursor:pointer;margin-bottom:2px;transition:background .1s,border-left-color .12s;position:relative;border-left:2px solid transparent}
.session-item:hover{background:var(--bg);border-left-color:var(--border)}
.session-item.active{background:var(--accent-bg);border-left-color:var(--accent)}
.session-item-title{font-size:13px;font-weight:600;line-height:1.4;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;padding-right:18px;letter-spacing:-.1px}
.session-item.active .session-item-title{color:var(--accent)}
.session-item-date{font-size:10px;color:var(--muted);margin-top:2px}
.stats-bar{padding:10px 12px 12px;border-top:1px solid var(--border);display:flex;gap:0;flex-shrink:0;background:var(--surface)}
.stat-item{flex:1;text-align:center;padding:4px 0}
.stat-num{font-size:16px;font-weight:700;color:var(--text);line-height:1.2;letter-spacing:-.3px}
.stat-label{font-size:9px;color:var(--muted);text-transform:uppercase;letter-spacing:.4px;margin-top:2px}
.stat-item:not(:last-child){border-right:1px solid var(--border)}
.session-delete{position:absolute;top:7px;right:7px;opacity:0;background:none;border:none;cursor:pointer;color:var(--muted);font-size:13px;padding:2px 4px;border-radius:3px}
.session-item:hover .session-delete{opacity:1}
.session-delete:hover{background:var(--border);color:var(--red)}
.sidebar-empty{padding:20px 16px;text-align:center;color:var(--muted);font-size:12px;line-height:1.6}

/* Profile tab */
.profile-pane{padding:16px;gap:14px}
.profile-empty{text-align:center;padding:24px 12px;color:var(--muted);font-size:12px;line-height:1.6}
.profile-section{margin-bottom:14px}
.profile-section-label{font-size:10px;font-weight:800;text-transform:uppercase;letter-spacing:.6px;margin-bottom:6px}
.profile-tag{display:inline-block;background:var(--bg);border:1px solid var(--border);border-radius:20px;padding:3px 10px;font-size:11px;color:#444;margin:2px 2px}
.profile-text{font-size:12.5px;line-height:1.6;color:#444}
.profile-updated{font-size:10px;color:var(--muted);margin-top:8px;text-align:right}
.label-tension{color:var(--red)}.label-blind{color:var(--amber)}.label-style{color:var(--accent)}.label-theme{color:var(--green)}.label-growth{color:var(--purple)}
.memory-section{padding:0 0 14px}
.memory-label{font-size:9px;font-weight:800;text-transform:uppercase;letter-spacing:.6px;color:var(--muted);margin-bottom:8px;display:flex;align-items:center;gap:5px}
.memory-list{display:flex;flex-direction:column;gap:4px}
.memory-item{font-size:12px;color:var(--text);padding:5px 9px;background:var(--surface);border:1px solid var(--border);border-radius:6px;line-height:1.45;display:flex;align-items:center;gap:6px}
.memory-item::before{content:'🧠';font-size:10px;flex-shrink:0}
.memory-item .mem-text{flex:1}
.memory-del{background:none;border:none;color:var(--muted);font-size:13px;cursor:pointer;padding:0 2px;opacity:0;transition:opacity .15s}
.memory-item:hover .memory-del{opacity:1}
.memory-del:hover{color:var(--red,#ef4444)}
.memory-empty{font-size:11px;color:var(--muted);font-style:italic}
.activity-section{padding:0 0 14px}
.activity-label{font-size:9px;font-weight:800;text-transform:uppercase;letter-spacing:.6px;color:var(--muted);margin-bottom:8px;display:flex;align-items:center;gap:5px}
.activity-grid{display:grid;grid-template-rows:repeat(7,10px);grid-auto-flow:column;grid-auto-columns:10px;gap:2px;width:fit-content}
.activity-cell{border-radius:2px;background:var(--border);cursor:default;transition:transform .1s}
.activity-cell:hover{transform:scale(1.4);z-index:1;position:relative}
.activity-cell.l1{background:rgba(37,99,235,.22)}
.activity-cell.l2{background:rgba(37,99,235,.48)}
.activity-cell.l3{background:rgba(37,99,235,.74)}
.activity-cell.l4{background:var(--accent)}
.activity-cell.future{opacity:.07}
.activity-meta{font-size:10px;color:var(--muted);margin-top:6px}

/* Check-ins tab */
.checkins-header{padding:12px 12px 8px;flex-shrink:0;border-bottom:1px solid var(--border)}
.checkins-label{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.6px;color:var(--muted)}
.checkins-sublabel{font-size:10px;color:var(--muted);margin-top:2px;line-height:1.4}
.checkin-list{flex:1;overflow-y:auto;padding:8px}
.checkin-item{background:var(--bg);border:1px solid var(--border);border-radius:8px;padding:11px 12px;margin-bottom:8px;transition:border-color .15s}
.checkin-item.pending{border-color:var(--accent-border);background:var(--accent-bg)}
.checkin-item.done{opacity:.7}
.checkin-decision{font-size:12.5px;font-weight:500;line-height:1.45;color:var(--text);margin-bottom:5px}
.checkin-meta{display:flex;align-items:center;gap:6px;margin-bottom:8px}
.checkin-date{font-size:10px;color:var(--muted)}
.checkin-date.overdue{color:var(--red);font-weight:600}
.checkin-date.upcoming{color:var(--amber)}
.checkin-date.ready{color:var(--green);font-weight:600}
.checkin-from{font-size:10px;color:var(--muted)}
.checkin-dot{width:3px;height:3px;border-radius:50%;background:var(--border);flex-shrink:0}
.btn-respond{background:var(--accent);color:#fff;border:none;padding:5px 11px;border-radius:5px;font-size:11px;cursor:pointer;font-weight:600;width:100%;transition:all .12s}
.btn-respond:hover{background:#1d4ed8;transform:translateY(-1px)}
.btn-respond:active{transform:scale(.97)}
.checkin-form{margin-top:8px;display:none}
.checkin-textarea{width:100%;padding:8px 10px;font-size:12.5px;border:1px solid var(--border);border-radius:6px;resize:vertical;min-height:64px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;transition:border-color .15s}
.checkin-textarea:focus{border-color:#93c5fd}
.btn-submit-checkin{background:var(--text);color:#fff;border:none;padding:6px 12px;border-radius:5px;font-size:11px;cursor:pointer;font-weight:500;margin-top:6px;width:100%;transition:background .12s}
.btn-submit-checkin:hover{background:#333}
.checkin-outcome{font-size:12px;color:var(--muted);margin-top:6px;font-style:italic;line-height:1.5}
.checkin-insight{background:linear-gradient(135deg,#faf5ff,#eff6ff);border:1px solid #ddd6fe;border-radius:7px;padding:10px 12px;margin-top:8px;font-size:12px;line-height:1.6;color:#3d3d3d}
.checkin-insight-label{font-size:9px;font-weight:800;text-transform:uppercase;letter-spacing:.5px;color:var(--purple);margin-bottom:4px}
.tab-badge{background:var(--red);color:#fff;border-radius:9px;padding:1px 5px;font-size:9px;font-weight:700;margin-left:3px;display:none;vertical-align:middle}
.tab-badge.show{display:inline}

/* DNA banner — shows on new session when profile exists */
.dna-banner{background:linear-gradient(135deg,#faf5ff,#eff6ff);border:1px solid #ddd6fe;border-radius:var(--r);padding:14px 16px;margin-bottom:16px;animation:fadeIn .3s ease}
.dna-banner-label{font-size:10px;font-weight:800;text-transform:uppercase;letter-spacing:.5px;color:var(--purple);margin-bottom:6px;display:flex;align-items:center;gap:5px}
.dna-banner-text{font-size:13px;color:#4c4c4c;line-height:1.6}

/* Main */
.main{flex:1;display:flex;overflow:hidden}
.chat-panel{flex:1;display:flex;flex-direction:column;overflow:hidden}
.messages{flex:1;overflow-y:auto;padding:24px;display:flex;flex-direction:column;gap:16px}
.msg{animation:fadeIn .25s ease}
@keyframes fadeIn{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:translateY(0)}}
.msg-user{background:var(--accent-bg);border:1px solid var(--accent-border);border-radius:var(--r);padding:14px 18px}
.msg-label{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.5px;margin-bottom:6px}
.msg-user .msg-label{color:var(--accent)}
.msg-clarity .msg-label{color:var(--muted);display:flex;align-items:center;gap:6px}
.msg-text{font-size:15px;line-height:1.75;letter-spacing:.01em}
.msg-text p{margin-bottom:10px;line-height:1.78}
.msg-text p:last-child{margin-bottom:0}
.msg-text ul{margin:4px 0 10px 0;list-style:none;padding-left:0}
.msg-text li{position:relative;padding-left:16px;margin-bottom:5px;line-height:1.72}
.msg-text li::before{content:'·';position:absolute;left:2px;color:var(--accent);font-weight:800;font-size:16px;line-height:1.5}
.msg-text strong{font-weight:700}
.msg-text em{font-style:italic;opacity:.88}
.msg-clarity{background:var(--surface);border:1px solid var(--border);border-radius:var(--r);padding:20px 22px;box-shadow:var(--sh);transition:box-shadow .15s;position:relative}
.msg-clarity:hover{box-shadow:var(--sh),0 4px 22px rgba(0,0,0,.07)}
.msg-copy-btn{position:absolute;top:12px;right:14px;opacity:0;transition:opacity .12s,color .12s,border-color .12s;background:var(--bg);border:1px solid var(--border);border-radius:5px;padding:3px 8px;font-size:10px;font-weight:600;color:var(--muted);cursor:pointer;letter-spacing:.3px;line-height:1.4;font-family:inherit}
.msg-clarity:hover .msg-copy-btn{opacity:1}
.msg-copy-btn.copied{color:var(--green);border-color:var(--green)}
.dot{width:6px;height:6px;border-radius:50%;background:var(--accent);animation:pulse 1s infinite}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.3}}
.welcome{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:40px;text-align:center;gap:14px}
.welcome-icon{font-size:36px;color:var(--accent);opacity:.5}
.welcome-title{font-size:26px;font-weight:800;letter-spacing:-.7px;line-height:1.2}
.welcome-sub{font-size:14.5px;color:var(--muted);max-width:360px;line-height:1.7}

.input-bar{border-top:1px solid var(--border);background:var(--surface);padding:14px 20px;display:flex;gap:10px;align-items:flex-end;flex-shrink:0}
.input-wrap{flex:1;background:var(--bg);border:1px solid var(--border);border-radius:var(--r);overflow:hidden;transition:border-color .15s,box-shadow .15s}
.input-wrap:focus-within{border-color:var(--accent);box-shadow:0 0 0 3px var(--accent-bg)}
textarea.main-input{width:100%;padding:10px 13px;font-size:15px;line-height:1.6;background:transparent;border:none;outline:none;resize:none;font-family:inherit;color:var(--text);min-height:42px;max-height:140px}
textarea.main-input::placeholder{color:var(--muted)}
.input-hint{padding:0 13px 8px;display:flex;align-items:center;gap:10px;opacity:0;transition:opacity .18s;pointer-events:none}
.input-wrap:focus-within .input-hint{opacity:1;pointer-events:auto}
.hint-item{display:inline-flex;align-items:center;gap:3px;font-size:10.5px;color:var(--muted);white-space:nowrap}
.hint-key{display:inline-flex;align-items:center;justify-content:center;background:var(--surface);border:1px solid var(--border);border-bottom-width:2px;border-radius:3px;padding:0px 5px;font-size:9.5px;font-weight:600;color:var(--muted);letter-spacing:.1px;line-height:1.6;font-family:inherit;min-width:18px}
.hint-dot{color:var(--border);font-size:10px;margin:0 1px}
.btn-send{background:var(--accent);color:#fff;border:none;padding:10px 18px;border-radius:8px;font-size:14px;font-weight:600;cursor:pointer;height:42px;white-space:nowrap;transition:all .14s;letter-spacing:-.1px}
.btn-send:hover:not(:disabled){background:#1d4ed8;transform:translateY(-1px);box-shadow:0 3px 12px rgba(37,99,235,.28)}
.btn-send:active:not(:disabled){transform:translateY(0) scale(.97);box-shadow:none}
.btn-send:disabled{opacity:.38;cursor:not-allowed}
.btn-mic{background:none;border:1.5px solid var(--border);color:var(--muted);border-radius:8px;width:42px;height:42px;cursor:pointer;font-size:17px;display:flex;align-items:center;justify-content:center;flex-shrink:0;transition:all .15s}
.btn-mic:hover{border-color:#93c5fd;color:var(--accent);background:var(--accent-bg)}
.btn-mic.active{border-color:#ef4444;color:#ef4444;background:#fff1f2;animation:mic-pulse 1.2s ease-in-out infinite}
.btn-mic:disabled{opacity:.35;cursor:not-allowed}
@keyframes mic-pulse{0%,100%{box-shadow:0 0 0 0 rgba(239,68,68,.3)}50%{box-shadow:0 0 0 6px rgba(239,68,68,0)}}

/* Map panel */
.map-panel{width:296px;flex-shrink:0;border-left:1px solid var(--border);background:var(--surface);display:flex;flex-direction:column;overflow:hidden}
.map-header{padding:13px 15px 9px;border-bottom:1px solid var(--border);display:flex;align-items:center;justify-content:space-between;flex-shrink:0}
.map-title{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.6px;color:var(--muted)}
.btn-export{background:none;border:1px solid var(--border);padding:3px 9px;border-radius:5px;font-size:11px;color:var(--muted);cursor:pointer;font-weight:500}
.btn-export:hover{background:var(--bg);color:var(--text)}
.btn-share{background:var(--accent);color:#fff;border:none;padding:3px 9px;border-radius:5px;font-size:11px;cursor:pointer;font-weight:600;transition:background .12s}
.btn-share:hover{background:#1d4ed8}
/* Share modal */
.share-modal{position:fixed;inset:0;background:rgba(0,0,0,.45);display:flex;align-items:center;justify-content:center;z-index:200;animation:fadeIn .15s ease}
.share-modal-box{background:var(--surface);border-radius:14px;padding:24px;width:400px;max-width:90vw;position:relative;box-shadow:0 20px 60px rgba(0,0,0,.25)}
.share-modal-close{position:absolute;top:12px;right:14px;background:none;border:none;font-size:20px;cursor:pointer;color:var(--muted);line-height:1}
.share-modal-close:hover{color:var(--text)}
.share-modal-title{font-size:15px;font-weight:700;margin-bottom:4px}
.share-modal-sub{font-size:12px;color:var(--muted);margin-bottom:16px;line-height:1.5}
.share-url-row{display:flex;gap:8px}
.share-url-input{flex:1;background:var(--bg);border:1px solid var(--border);border-radius:7px;padding:9px 11px;font-size:12px;color:var(--text);outline:none;font-family:monospace;min-width:0}
.btn-copy{background:var(--accent);color:#fff;border:none;padding:9px 14px;border-radius:7px;font-size:12px;font-weight:600;cursor:pointer;white-space:nowrap}
.btn-copy:hover{background:#1d4ed8}
.share-view-link{display:block;margin-top:10px;font-size:12px;color:var(--accent);text-decoration:none}
.share-view-link:hover{text-decoration:underline}
.map-body{flex:1;overflow-y:auto;padding:14px}
.map-empty{padding:16px 14px 20px;color:var(--muted);font-size:12px;line-height:1.6}
.map-empty-text{text-align:center;margin-bottom:14px}
.map-ghost{opacity:.35;pointer-events:none}
.map-ghost-block{border-radius:7px;background:var(--surface);border:1px solid var(--border);padding:10px 12px;margin-bottom:8px}
.map-ghost-label{height:8px;width:40%;border-radius:3px;background:var(--border);margin-bottom:8px}
.map-ghost-line{height:9px;border-radius:3px;background:var(--border);margin-bottom:5px}
.map-ghost-line.gl2{width:82%}.map-ghost-line.gl3{width:60%}
.map-block{margin-bottom:14px;padding-bottom:14px;border-bottom:1px solid var(--border)}
.map-block:last-child{border-bottom:none;margin-bottom:0}
.map-block-label{font-size:10px;font-weight:800;text-transform:uppercase;letter-spacing:.5px;margin-bottom:5px}
.map-block-text{font-size:13px;line-height:1.65;color:var(--text);opacity:.8}
.angle-row{display:flex;gap:7px;margin-bottom:4px;font-size:12px;line-height:1.5;color:#555}
.angle-dot{width:4px;height:4px;border-radius:50%;background:var(--green);margin-top:6px;flex-shrink:0}
.move-box{background:var(--text);color:#fff;padding:11px 13px;border-radius:7px;font-size:12.5px;line-height:1.5}
.related-section{padding:10px 0 4px;border-top:1px solid var(--border);margin-top:6px}
.related-label{font-size:9px;font-weight:800;text-transform:uppercase;letter-spacing:.6px;color:var(--muted);margin-bottom:7px;display:flex;align-items:center;gap:4px}
.related-item{display:block;padding:6px 8px;border-radius:5px;cursor:pointer;transition:background .12s;margin-bottom:3px;border:1px solid transparent}
.related-item:hover{background:var(--bg);border-color:var(--border)}
.related-item-title{font-size:12px;font-weight:500;color:var(--accent);line-height:1.35}
.related-item-date{font-size:10px;color:var(--muted);margin-top:1px}

@media(max-width:900px){aside{display:none}.map-panel{display:none}}

/* ── Mobile Nav ─────────────────────────────────────────── */
.mobile-nav{display:none;position:fixed;bottom:0;left:0;right:0;z-index:150;
  background:var(--surface);border-top:1px solid var(--border);
  padding-bottom:env(safe-area-inset-bottom,0px);}
.mobile-nav-inner{display:flex}
.mnav-btn{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;
  padding:8px 4px;gap:3px;background:none;border:none;cursor:pointer;color:var(--muted);
  font-size:18px;min-height:52px;transition:color .12s;-webkit-tap-highlight-color:transparent}
.mnav-btn span{font-size:9px;font-weight:700;text-transform:uppercase;letter-spacing:.5px;font-family:inherit}
.mnav-btn.active{color:var(--accent)}
@media(max-width:680px){
  .mobile-nav{display:block}
  body{height:100dvh;padding-bottom:calc(52px + env(safe-area-inset-bottom,0px))}
  .app{height:calc(100dvh - 52px - 52px - env(safe-area-inset-bottom,0px))}
  aside{display:none!important;position:absolute;top:0;left:0;right:0;bottom:0;
    width:100%!important;z-index:10;flex-direction:column!important;background:var(--surface)}
  aside.mob-show{display:flex!important}
  .map-panel{display:none!important;position:absolute;top:0;left:0;right:0;bottom:0;
    width:100%!important;border-left:none!important;z-index:10}
  .map-panel.mob-show{display:flex!important}
  .chat-panel.mob-hide{display:none!important}
  .main{position:relative;flex:1;overflow:hidden}
  .input-bar{padding-bottom:max(14px, env(safe-area-inset-bottom))}
  .messages{padding:16px 14px}
  .btn-send{height:48px;padding:12px 16px;font-size:14px}
  .btn-mic{width:48px;height:48px}
  .map-panel .map-header .btn-lenses,.map-panel .map-header .btn-share,.map-panel .map-header .btn-export{font-size:12px;padding:5px 10px}
  header{padding:0 14px}
  .cmd-badge{font-size:12px;padding:4px 8px}
}

/* Emotional Pulse */
.pulse-section{padding:11px 14px 10px;border-bottom:1px solid var(--border);background:var(--surface)}
.pulse-label{font-size:9px;font-weight:800;text-transform:uppercase;letter-spacing:.6px;color:var(--muted);margin-bottom:8px;display:flex;align-items:center;gap:5px}
.pulse-row{display:flex;align-items:center;gap:7px;margin-bottom:5px}
.pulse-dim{font-size:10px;color:var(--muted);width:58px;flex-shrink:0}
.pulse-track{flex:1;height:3px;background:var(--border);border-radius:2px;overflow:hidden}
.pulse-fill{height:100%;border-radius:2px;transition:width .5s ease}
.pulse-fill.low{width:25%;background:var(--red)}
.pulse-fill.medium{width:55%;background:var(--amber)}
.pulse-fill.high{width:88%;background:var(--green)}
.pulse-fill.c1{width:18%;background:var(--red)}
.pulse-fill.c2{width:36%;background:var(--amber)}
.pulse-fill.c3{width:55%;background:var(--amber)}
.pulse-fill.c4{width:74%;background:var(--green)}
.pulse-fill.c5{width:92%;background:var(--green)}
.pulse-state-row{display:flex;align-items:center;gap:7px;margin-top:2px}
.pulse-state{font-size:10px;font-weight:700;padding:2px 8px;border-radius:10px;letter-spacing:.1px}
.pulse-state.anxious{background:rgba(239,68,68,.12);color:var(--red)}
.pulse-state.conflicted{background:rgba(251,191,36,.12);color:var(--amber)}
.pulse-state.cautious{background:rgba(251,191,36,.1);color:var(--amber)}
.pulse-state.neutral{background:var(--bg);color:var(--muted);border:1px solid var(--border)}
.pulse-state.curious{background:var(--accent-bg);color:var(--accent)}
.pulse-state.energized{background:rgba(74,222,128,.12);color:var(--green)}
.pulse-signal{font-size:11px;color:var(--muted);line-height:1.5;margin-top:6px;font-style:italic;padding-top:6px;border-top:1px solid var(--border)}

/* Thought Contrast / Growth Signal */
.contrast-section{padding:10px 14px 11px;border-bottom:1px solid var(--border);background:var(--surface)}
.contrast-label{font-size:9px;font-weight:800;text-transform:uppercase;letter-spacing:.6px;color:var(--green);margin-bottom:6px;display:flex;align-items:center;gap:5px}
.contrast-since{font-size:9px;color:var(--muted);font-weight:400;text-transform:none;letter-spacing:0;margin-left:auto}
.contrast-text{font-size:12px;color:var(--text);line-height:1.55;opacity:.9}
.contrast-bar{height:2px;width:32px;background:var(--green);border-radius:1px;opacity:.5;margin-bottom:7px}
[data-theme="dark"] .contrast-section{background:rgba(74,222,128,.04);border-bottom-color:rgba(74,222,128,.15)}
[data-theme="dark"] .contrast-label{color:#4ade80}
[data-theme="dark"] .contrast-bar{background:#4ade80}

/* 4 Lenses / Perspectives */
.btn-lenses{background:none;border:1px solid var(--border);padding:3px 9px;border-radius:5px;font-size:11px;color:var(--muted);cursor:pointer;font-weight:500;transition:all .12s}
.btn-lenses:hover{background:var(--accent-bg);border-color:var(--accent);color:var(--accent)}
.btn-lenses:disabled{opacity:.4;cursor:not-allowed}
.lenses-section{margin-top:14px;padding-top:14px;border-top:1px solid var(--border)}
.lenses-label{font-size:10px;font-weight:800;text-transform:uppercase;letter-spacing:.5px;color:var(--purple);margin-bottom:10px;display:flex;align-items:center;gap:5px}
.lenses-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.lens-card{background:var(--bg);border:1px solid var(--border);border-radius:7px;padding:10px 11px}
.lens-card-label{font-size:9px;font-weight:800;text-transform:uppercase;letter-spacing:.5px;margin-bottom:5px}
.lens-card-text{font-size:11.5px;line-height:1.6;color:#444}
.lens-stoic .lens-card-label{color:#0369a1}
.lens-devil .lens-card-label{color:var(--red)}
.lens-entrepreneur .lens-card-label{color:var(--green)}
.lens-analyst .lens-card-label{color:var(--amber)}
.lenses-loading{text-align:center;padding:16px;color:var(--muted);font-size:12px}

/* Usage badge */
.usage-badge{font-size:11px;background:var(--bg);border:1px solid var(--border);border-radius:20px;padding:3px 10px;color:var(--muted);cursor:pointer;transition:border-color .15s,color .15s;display:inline-flex;align-items:center;gap:0}
.usage-badge:hover{border-color:var(--accent);color:var(--accent)}
.usage-badge.pro{background:linear-gradient(135deg,#f5f3ff,#eff6ff);border-color:#ddd6fe;color:#7c3aed}
.usage-badge.mid{border-color:var(--amber);color:var(--amber)}
.usage-badge.low{border-color:var(--red);color:var(--red);animation:pulseBadge .9s ease infinite}
@keyframes pulseBadge{0%,100%{opacity:1}50%{opacity:.65}}
.usage-dots{display:inline-flex;gap:3px;align-items:center;margin-right:5px}
.usage-dot{width:5px;height:5px;border-radius:50%;background:var(--border);transition:background .2s,transform .15s}
.usage-dot.used{background:var(--accent)}
.usage-dot.mid{background:var(--amber)}
.usage-dot.low{background:var(--red);transform:scale(1.15)}
[data-theme="dark"] .usage-badge.pro{background:rgba(124,58,237,.12);border-color:rgba(124,58,237,.4);color:#a78bfa}

/* Weekly Digest Modal */
.digest-modal{position:fixed;inset:0;background:rgba(0,0,0,.5);display:flex;align-items:center;justify-content:center;z-index:250;animation:fadeIn .15s ease}
.digest-box{background:var(--surface);border-radius:16px;padding:28px;width:500px;max-width:94vw;max-height:88vh;overflow-y:auto;position:relative;box-shadow:0 24px 80px rgba(0,0,0,.28)}
.digest-close{position:absolute;top:12px;right:14px;background:none;border:none;font-size:20px;cursor:pointer;color:var(--muted)}
.digest-close:hover{color:var(--text)}
.digest-eyebrow{font-size:10px;font-weight:800;text-transform:uppercase;letter-spacing:.6px;color:var(--purple);margin-bottom:6px}
.digest-title{font-size:18px;font-weight:800;letter-spacing:-.3px;margin-bottom:16px}
.digest-loading{text-align:center;padding:32px;color:var(--muted);font-size:13px}
.digest-body{font-size:13.5px;line-height:1.75;color:#333;white-space:pre-wrap}
.digest-body strong{color:var(--text);font-weight:700}
.digest-divider{border:none;border-top:1px solid var(--border);margin:20px 0}
.digest-email-label{font-size:12px;font-weight:600;margin-bottom:8px;color:var(--text)}
.digest-email-sub{font-size:11px;color:var(--muted);margin-bottom:10px;line-height:1.5}
.digest-email-row{display:flex;gap:8px}
.digest-email-input{flex:1;padding:8px 11px;border:1px solid var(--border);border-radius:7px;font-size:13px;background:var(--bg);color:var(--text);outline:none;transition:border-color .15s;min-width:0}
.digest-email-input:focus{border-color:#93c5fd}
.btn-subscribe{background:var(--text);color:#fff;border:none;padding:8px 14px;border-radius:7px;font-size:12px;font-weight:600;cursor:pointer;white-space:nowrap}
.btn-subscribe:hover{background:#333}
.digest-sub-msg{font-size:12px;margin-top:8px;min-height:18px;color:var(--green)}
.digest-stats{display:flex;gap:12px;margin-bottom:16px}
.digest-stat{background:var(--bg);border:1px solid var(--border);border-radius:8px;padding:10px 14px;flex:1;text-align:center}
.digest-stat-n{font-size:22px;font-weight:800;letter-spacing:-.5px;color:var(--accent)}
.digest-stat-l{font-size:10px;color:var(--muted);text-transform:uppercase;letter-spacing:.4px;margin-top:2px}
.streak-badge{display:none;align-items:center;gap:3px;font-size:12px;font-weight:700;color:var(--amber);padding:3px 9px;border:1.5px solid rgba(245,158,11,.28);border-radius:20px;cursor:default;letter-spacing:-.1px;transition:border-color .2s}
.streak-badge.active{display:flex}
.streak-badge.hot{border-color:rgba(245,158,11,.55);animation:streakPulse 2.5s ease infinite}
@keyframes streakPulse{0%,100%{box-shadow:0 0 0 0 rgba(245,158,11,.15)}60%{box-shadow:0 0 0 5px rgba(245,158,11,.0)}}
.btn-weekly{background:none;border:1px solid var(--border);padding:3px 9px;border-radius:5px;font-size:11px;color:var(--muted);cursor:pointer;font-weight:500;transition:all .12s}
.btn-weekly:hover{background:var(--accent-bg);border-color:var(--accent);color:var(--accent)}

/* Theme toggle */
.btn-theme{background:none;border:1px solid var(--border);width:30px;height:30px;border-radius:7px;cursor:pointer;font-size:13px;display:flex;align-items:center;justify-content:center;color:var(--muted);transition:all .15s;flex-shrink:0}
.btn-theme:hover{border-color:var(--accent);color:var(--accent)}

/* Cmd+K badge in header */
.cmd-badge{font-size:10px;border:1px solid var(--border);border-radius:5px;padding:2px 7px;color:var(--muted);cursor:pointer;font-family:monospace;transition:all .12s;white-space:nowrap}
.cmd-badge:hover{border-color:var(--accent);color:var(--accent)}

/* Command palette */
.cmd-overlay{position:fixed;inset:0;background:rgba(0,0,0,.65);z-index:600;display:flex;align-items:flex-start;justify-content:center;padding-top:16vh;animation:fadeIn .12s ease}
.cmd-box{background:var(--surface);border:1px solid var(--border);border-radius:14px;width:560px;max-width:92vw;box-shadow:0 32px 80px rgba(0,0,0,.4);overflow:hidden;max-height:70vh;display:flex;flex-direction:column}
.cmd-input-row{display:flex;align-items:center;gap:10px;padding:14px 16px;border-bottom:1px solid var(--border);flex-shrink:0}
.cmd-search-icon{font-size:16px;color:var(--muted)}
.cmd-input{flex:1;font-size:16px;border:none;background:transparent;color:var(--text);outline:none;font-family:inherit}
.cmd-input::placeholder{color:var(--muted)}
.cmd-esc{font-size:10px;border:1px solid var(--border);border-radius:4px;padding:2px 6px;color:var(--muted);font-family:monospace}
.cmd-results{overflow-y:auto;padding:6px 0}
.cmd-section-label{font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.5px;color:var(--muted);padding:8px 16px 4px}
.cmd-item{display:flex;align-items:center;gap:10px;padding:9px 16px;cursor:pointer;transition:background .07s}
.cmd-item:hover,.cmd-item.cmd-sel{background:var(--accent-bg)}
.cmd-icon{font-size:14px;color:var(--muted);width:18px;text-align:center;flex-shrink:0}
.cmd-item-text{font-size:14px;color:var(--text);flex:1}
.cmd-item-sub{font-size:11px;color:var(--muted);margin-left:auto;padding-left:10px}
.cmd-divider{height:1px;background:var(--border);margin:4px 0}
.cmd-empty{padding:24px;text-align:center;color:var(--muted);font-size:13px}

/* Message entry animation */
@keyframes msgIn{from{opacity:0;transform:translateY(5px)}to{opacity:1;transform:translateY(0)}}
.msg{animation:msgIn .16s ease}

/* Streaming cursor */
.stream-cursor{display:inline-block;width:2px;height:13px;background:var(--accent);vertical-align:middle;margin-left:1px;animation:cursorBlink .85s ease infinite}
@keyframes cursorBlink{0%,100%{opacity:1}50%{opacity:0}}

/* Skeleton loader */
.skel-lines{display:flex;flex-direction:column;gap:9px;padding:2px 0}
.skel-line{height:13px;border-radius:4px;background:linear-gradient(90deg,var(--border) 25%,var(--surface) 50%,var(--border) 75%);background-size:200% 100%;animation:shimmer 1.4s infinite}
.skel-line.s1{width:100%}.skel-line.s2{width:76%}.skel-line.s3{width:52%}
@keyframes shimmer{0%{background-position:200% 0}100%{background-position:-200% 0}}

/* Session Search */
.search-wrap{padding:0 8px 8px;flex-shrink:0}
.search-input{width:100%;padding:7px 10px;font-size:12.5px;border:1px solid var(--border);border-radius:6px;background:var(--bg);color:var(--text);outline:none;transition:border-color .15s;font-family:inherit}
.search-input:focus{border-color:#93c5fd}
.search-input::placeholder{color:var(--muted)}
.search-result-snippet{font-size:11px;color:var(--muted);margin-top:2px;line-height:1.4;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
mark.hl{background:#fef9c3;border-radius:2px;color:var(--text);padding:0 1px}

/* DNA Growth Timeline */
.timeline-section{margin-top:14px;padding-top:14px;border-top:1px solid var(--border)}
.timeline-section-label{font-size:10px;font-weight:800;text-transform:uppercase;letter-spacing:.5px;color:var(--purple);margin-bottom:10px}
.timeline-diff{background:linear-gradient(135deg,#f0fdf4,#f0f9ff);border:1px solid #bbf7d0;border-radius:8px;padding:12px;margin-bottom:10px}
.timeline-diff-head{font-size:10px;font-weight:800;text-transform:uppercase;letter-spacing:.5px;color:#059669;margin-bottom:8px}
.timeline-entry{display:flex;gap:8px;margin-bottom:8px;align-items:flex-start}
.timeline-dot{width:6px;height:6px;border-radius:50%;background:var(--accent);margin-top:4px;flex-shrink:0}
.timeline-entry-date{font-size:10px;color:var(--muted);margin-bottom:2px}
.timeline-entry-text{font-size:11.5px;color:#444;line-height:1.5}

/* Onboarding overlay */
.onboarding-overlay{position:fixed;inset:0;background:rgba(10,10,10,.72);display:flex;align-items:center;justify-content:center;z-index:400;animation:fadeIn .2s ease}
.onboarding-card{background:#fff;border-radius:20px;padding:40px 36px;width:480px;max-width:92vw;box-shadow:0 32px 100px rgba(0,0,0,.28);text-align:center}
.onboarding-diamond{font-size:32px;color:var(--accent);margin-bottom:16px;display:block}
.onboarding-title{font-size:26px;font-weight:800;letter-spacing:-.6px;margin:0 0 10px;color:#0f0f0e}
.onboarding-sub{font-size:14.5px;color:#666;line-height:1.65;margin:0 0 28px}
.onboarding-label{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.5px;color:var(--muted);margin-bottom:12px}
.onboarding-starters{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:20px}
.onboarding-chip{padding:11px 12px;border:1.5px solid var(--border);border-radius:9px;background:#fff;font-size:13px;color:#333;cursor:pointer;transition:border-color .12s,background .12s;font-family:inherit;font-weight:500;text-align:left}
.onboarding-chip:hover{border-color:var(--accent);background:#eff6ff;color:var(--accent)}
.onboarding-divider{font-size:11px;color:var(--muted);margin:0 0 16px;position:relative}
.onboarding-divider::before,.onboarding-divider::after{content:'';position:absolute;top:50%;width:42%;height:1px;background:var(--border)}
.onboarding-divider::before{left:0}.onboarding-divider::after{right:0}
.onboarding-custom{display:flex;gap:8px}
.onboarding-input{flex:1;padding:10px 13px;border:1.5px solid var(--border);border-radius:9px;font-size:13.5px;background:#fff;color:var(--text);outline:none;transition:border-color .15s;font-family:inherit}
.onboarding-input:focus{border-color:var(--accent)}
.onboarding-go{background:var(--accent);color:#fff;border:none;padding:10px 16px;border-radius:9px;font-size:13px;font-weight:700;cursor:pointer;white-space:nowrap;transition:background .12s}
.onboarding-go:hover{background:#1d4ed8}
.onboarding-skip{font-size:11px;color:var(--muted);margin-top:18px;cursor:pointer;display:block}
.onboarding-skip:hover{color:var(--text)}

/* Hint bar */
.hint-bar{display:flex;align-items:center;gap:10px;padding:9px 14px;background:#eff6ff;border-bottom:1px solid #bfdbfe;font-size:12.5px;color:#1e40af;flex-shrink:0;animation:slideDown .2s ease}
@keyframes slideDown{from{transform:translateY(-100%);opacity:0}to{transform:translateY(0);opacity:1}}
.hint-text{flex:1}
.hint-close{background:none;border:none;cursor:pointer;color:#60a5fa;font-size:16px;line-height:1;padding:0 2px}
.hint-close:hover{color:#1e40af}

/* Paywall modal */
.paywall-modal{position:fixed;inset:0;background:rgba(0,0,0,.55);display:flex;align-items:center;justify-content:center;z-index:300;animation:fadeIn .15s ease}
.paywall-box{background:var(--surface);border-radius:18px;padding:28px 26px;width:420px;max-width:94vw;position:relative;box-shadow:0 32px 80px rgba(0,0,0,.35)}
.paywall-close{position:absolute;top:14px;right:16px;background:none;border:none;font-size:20px;cursor:pointer;color:var(--muted);line-height:1}
.paywall-close:hover{color:var(--text)}
.paywall-eyebrow{font-size:10px;font-weight:800;text-transform:uppercase;letter-spacing:1px;color:var(--accent);margin-bottom:8px}
.paywall-title{font-size:22px;font-weight:800;letter-spacing:-.5px;margin-bottom:6px;line-height:1.25}
.paywall-sub{font-size:13px;color:var(--muted);line-height:1.65;margin-bottom:20px}
/* Pro plan card — dominant, first */
.plan-pro-card{border:1.5px solid var(--accent-border);border-radius:12px;padding:18px 18px 16px;margin-bottom:10px;position:relative;background:var(--accent-bg)}
.plan-pro-badge{position:absolute;top:-10px;left:16px;background:var(--accent);color:#fff;font-size:9px;font-weight:800;text-transform:uppercase;letter-spacing:.8px;padding:3px 8px;border-radius:20px}
.plan-pro-top{display:flex;align-items:baseline;justify-content:space-between;margin-bottom:10px}
.plan-pro-name{font-size:11px;font-weight:800;text-transform:uppercase;letter-spacing:.5px;color:var(--accent)}
.plan-pro-price{font-size:26px;font-weight:800;letter-spacing:-.8px;color:var(--text)}
.plan-pro-price em{font-size:12px;font-weight:400;font-style:normal;color:var(--muted)}
.plan-pro-features{list-style:none;font-size:12.5px;line-height:1.9;color:var(--text)}
.plan-pro-features li{padding-left:18px;position:relative}
.plan-pro-features li::before{content:'◇';position:absolute;left:0;color:var(--accent);font-size:10px;top:2px}
/* Free plan — compact, secondary */
.plan-free-card{display:flex;align-items:center;justify-content:space-between;border:1px solid var(--border);border-radius:10px;padding:11px 14px;margin-bottom:18px}
.plan-free-left{font-size:12px;color:var(--muted)}
.plan-free-left strong{color:var(--text);font-weight:700;margin-right:6px}
.plan-free-tag{font-size:10px;font-weight:700;background:var(--bg);border:1px solid var(--border);border-radius:20px;padding:2px 8px;color:var(--muted)}
/* CTA */
.btn-upgrade{display:block;width:100%;background:var(--accent);color:#fff;border:none;padding:14px;border-radius:10px;font-size:14px;font-weight:700;cursor:pointer;text-align:center;margin-bottom:8px;transition:all .15s;text-decoration:none;letter-spacing:-.1px}
.btn-upgrade:hover{background:#1d4ed8;transform:translateY(-1px);box-shadow:0 4px 16px rgba(37,99,235,.35)}
.paywall-social{display:flex;align-items:center;gap:7px;font-size:11.5px;color:var(--muted);margin-bottom:14px;justify-content:center}
.paywall-stars{color:#f59e0b;letter-spacing:1px;font-size:12px;line-height:1}
.paywall-annual{font-size:10.5px;color:var(--muted);text-align:center;margin-top:5px;margin-bottom:10px}
.paywall-annual strong{color:var(--green)}
.paywall-trust{display:flex;align-items:center;justify-content:center;gap:12px;margin-bottom:16px;font-size:10.5px;color:var(--muted)}
.paywall-trust span{display:flex;align-items:center;gap:3px}
.paywall-divider{display:flex;align-items:center;gap:10px;margin-bottom:10px;color:var(--muted);font-size:10px}
.paywall-divider::before,.paywall-divider::after{content:'';flex:1;border-top:1px solid var(--border)}
.pro-code-row{display:flex;gap:8px}
.pro-code-input{flex:1;padding:9px 11px;border:1px solid var(--border);border-radius:7px;font-size:13px;background:var(--bg);color:var(--text);outline:none;transition:border-color .15s;font-family:monospace}
.pro-code-input:focus{border-color:#93c5fd}
.btn-redeem{background:var(--accent);color:#fff;border:none;padding:9px 14px;border-radius:7px;font-size:12px;font-weight:600;cursor:pointer;white-space:nowrap}
.btn-redeem:hover{background:#1d4ed8}
.paywall-code-msg{font-size:12px;margin-top:8px;min-height:18px;text-align:center}
[data-theme="dark"] .plan-pro-card{background:rgba(79,141,247,.1);border-color:rgba(79,141,247,.35)}
[data-theme="dark"] .plan-free-card{background:rgba(255,255,255,.03)}
</style>
</head>
<body>

<header>
  <div class="logo"><span class="logo-diamond">◇</span> Clarity</div>
  <span class="cmd-badge" onclick="openCmd()" title="Command palette">⌘K</span>
  <div style="display:flex;align-items:center;gap:7px">
    <button class="btn-weekly" onclick="showWeeklyDigest()">◈ Weekly Review</button>
    <button class="btn-theme" id="themeBtn" onclick="toggleTheme()" title="Toggle theme">☾</button>
    <span class="streak-badge" id="streakBadge"></span>
    <button class="usage-badge" id="usageBadge" onclick="showPaywallModal(false)">v1.0</button>
  </div>
</header>

<div class="app">
  <aside>
    <div class="sidebar-tabs">
      <div class="sidebar-tab active" onclick="switchTab('sessions')">Sessions</div>
      <div class="sidebar-tab" onclick="switchTab('profile')">My DNA</div>
      <div class="sidebar-tab" onclick="switchTab('checkins')">
        Check-ins<span class="tab-badge" id="checkinBadge"></span>
      </div>
    </div>

    <!-- Sessions pane -->
    <div class="sidebar-pane active" id="pane-sessions">
      <div class="sessions-header">
        <span class="sessions-label">History</span>
        <button class="btn-new" onclick="newSession()">+ New</button>
      </div>
      <div class="search-wrap">
        <input class="search-input" id="searchInput" placeholder="Search decisions…"
          oninput="handleSearch(this.value)"
          onkeydown="if(event.key==='Escape'){this.value='';handleSearch('')}">
      </div>
      <div class="session-list" id="sessionList">
        <div class="sidebar-empty">No sessions yet.</div>
      </div>
      <div class="stats-bar" id="statsBar" style="display:none"></div>
    </div>

    <!-- Profile / DNA pane -->
    <div class="sidebar-pane profile-pane" id="pane-profile">
      <div id="activityContent" style="display:none;padding:0 16px 4px"></div>
      <div id="memoryContent" style="display:none;padding:0 16px 12px"></div>
      <div id="profileContent">
        <div class="profile-empty">
          Complete 2+ sessions and Clarity will start building your Thinking DNA profile.
        </div>
      </div>
      <div id="timelineContent" style="padding:0 16px 16px"></div>
    </div>

    <!-- Check-ins pane -->
    <div class="sidebar-pane" id="pane-checkins">
      <div class="checkins-header">
        <div class="checkins-label">Decision Follow-ups</div>
        <div class="checkins-sublabel">30 days after each decision session, Clarity checks in.</div>
      </div>
      <div class="checkin-list" id="checkinList">
        <div class="sidebar-empty">No decisions tracked yet.<br>Start a thinking session to begin.</div>
      </div>
    </div>
  </aside>

  <div class="main">
    <div class="chat-panel">
      <div class="hint-bar" id="hintBar" style="display:none">
        <span class="hint-text" id="hintText"></span>
        <button class="hint-close" onclick="dismissHint()">×</button>
      </div>
      <div class="messages" id="messages">
        <div class="welcome" id="welcome">
          <div class="welcome-icon">◇</div>
          <div class="welcome-title">What are you thinking through?</div>
          <div class="welcome-sub">Share a decision or problem. Clarity helps you think it through — not by giving answers, but by asking what actually matters.</div>
        </div>
      </div>
      <div class="input-bar">
        <div class="input-wrap">
          <textarea class="main-input" id="mainInput" rows="1"
            placeholder="Describe what's on your mind…"
            oninput="autoResize(this)" onkeydown="handleKey(event)"></textarea>
          <div class="input-hint" id="inputHint">
            <span class="hint-item"><span class="hint-key">⌘</span><span class="hint-key">↵</span>&thinsp;Send</span>
            <span class="hint-dot">·</span>
            <span class="hint-item"><span class="hint-key">⌘</span><span class="hint-key">K</span>&thinsp;Actions</span>
            <span class="hint-dot">·</span>
            <span class="hint-item" id="hintVoice" style="display:none"><span class="hint-key">⌥</span><span class="hint-key">V</span>&thinsp;Voice</span>
          </div>
        </div>
        <button class="btn-mic" id="micBtn" onclick="toggleVoice()" title="Speak your thoughts" style="display:none">◉</button>
        <button class="btn-send" id="sendBtn" onclick="sendMessage()">Think it through →</button>
      </div>
    </div>

    <div class="map-panel">
      <div class="map-header">
        <span class="map-title">Thinking Map</span>
        <div style="display:flex;gap:5px">
          <button class="btn-lenses" id="lensesBtn" onclick="loadPerspectives()" style="display:none">◈ Lenses</button>
          <button class="btn-share" id="shareBtn" onclick="shareSession()" style="display:none">↗ Share</button>
          <button class="btn-export" id="exportBtn" onclick="exportSession()" style="display:none">↓ MD</button>
        </div>
      </div>
      <div class="map-body">
        <div class="map-empty" id="mapEmpty"><div class="map-empty-text">Your thinking map will appear here.</div><div class="map-ghost"><div class="map-ghost-block"><div class="map-ghost-label"></div><div class="map-ghost-line"></div><div class="map-ghost-line gl2"></div><div class="map-ghost-line gl3"></div></div><div class="map-ghost-block"><div class="map-ghost-label"></div><div class="map-ghost-line"></div><div class="map-ghost-line gl2"></div></div></div></div>
        <div id="mapContent"></div>
      </div>
    </div>
  </div>
</div>

<!-- Mobile bottom nav (phones only) -->
<nav class="mobile-nav" id="mobileNav">
  <div class="mobile-nav-inner">
    <button class="mnav-btn" id="mnav-sessions" onclick="switchMobilePanel('sessions')">≡<span>Sessions</span></button>
    <button class="mnav-btn active" id="mnav-chat" onclick="switchMobilePanel('chat')">◇<span>Chat</span></button>
    <button class="mnav-btn" id="mnav-dna" onclick="switchMobilePanel('dna')">◎<span>DNA</span></button>
    <button class="mnav-btn" id="mnav-map" onclick="switchMobilePanel('map')">◈<span>Map</span></button>
  </div>
</nav>

<script>
let currentSessionId = null;
let isThinking = false;
let profileCache = null;
let usageCache = null;

// ── Mobile Panel Switching ────────────────────────────────────────────────
var _mobilePanel = 'chat';
function switchMobilePanel(panel) {
  if (window.innerWidth > 680) return;
  _mobilePanel = panel;
  var aside = document.querySelector('aside');
  var chatPanel = document.querySelector('.chat-panel');
  var mapPanel = document.querySelector('.map-panel');
  ['sessions','chat','dna','map'].forEach(function(p) {
    var btn = document.getElementById('mnav-' + p);
    if (btn) btn.classList.toggle('active', p === panel);
  });
  if (aside) aside.classList.toggle('mob-show', panel === 'sessions' || panel === 'dna');
  if (chatPanel) chatPanel.classList.toggle('mob-hide', panel !== 'chat');
  if (mapPanel) mapPanel.classList.toggle('mob-show', panel === 'map');
  if (panel === 'dna') switchTab('profile');
  else if (panel === 'sessions') switchTab('sessions');
}

// ── Mobile Swipe Navigation ───────────────────────────────────────────────
(function initSwipe() {
  var _swipeStartX = 0, _swipeStartY = 0;
  var _panels = ['sessions', 'chat', 'map', 'dna'];
  document.addEventListener('touchstart', function(e) {
    _swipeStartX = e.touches[0].clientX;
    _swipeStartY = e.touches[0].clientY;
  }, {passive: true});
  document.addEventListener('touchend', function(e) {
    if (window.innerWidth > 680) return;
    var dx = e.changedTouches[0].clientX - _swipeStartX;
    var dy = e.changedTouches[0].clientY - _swipeStartY;
    if (Math.abs(dx) < 55 || Math.abs(dy) > Math.abs(dx) * 0.8) return;
    var idx = _panels.indexOf(_mobilePanel);
    if (dx < 0 && idx < _panels.length - 1) switchMobilePanel(_panels[idx + 1]);
    if (dx > 0 && idx > 0) switchMobilePanel(_panels[idx - 1]);
  }, {passive: true});
})();

// ── UID ───────────────────────────────────────────────────────────────────
function getOrCreateUid() {
  let uid = localStorage.getItem('clarity_uid');
  if (!uid) {
    uid = 'u_' + Math.random().toString(36).slice(2) + Math.random().toString(36).slice(2);
    localStorage.setItem('clarity_uid', uid);
  }
  return uid;
}
const UID = getOrCreateUid();

function uidHeaders() {
  return { 'Content-Type': 'application/json', 'X-Clarity-UID': UID };
}

// ── Usage ─────────────────────────────────────────────────────────────────
async function loadUsage() {
  try {
    const res = await fetch('/api/usage', { headers: { 'X-Clarity-UID': UID } });
    usageCache = await res.json();
    renderUsageBadge(usageCache);
  } catch {}
}

function renderUsageBadge(u) {
  const el = document.getElementById('usageBadge');
  if (!el) return;
  if (u.pro) {
    el.innerHTML = '◇ Pro';
    el.className = 'usage-badge pro';
    return;
  }
  const limit = u.limit || 5;
  const used = u.used || 0;
  const left = u.remaining != null ? u.remaining : Math.max(0, limit - used);
  const isLow = left <= 1;
  const isMid = left === 2;

  // Build depletion dots
  var dots = '<span class="usage-dots">';
  for (var i = 0; i < limit; i++) {
    var cls = 'usage-dot';
    if (i < used) cls += isLow ? ' low' : isMid ? ' mid' : ' used';
    dots += '<span class="' + cls + '"></span>';
  }
  dots += '</span>';

  var label = isLow
    ? (left === 0 ? 'Limit reached · Upgrade' : left + ' left · Upgrade →')
    : isMid
      ? left + '/' + limit + ' left'
      : left + '/' + limit + ' free';

  el.innerHTML = dots + label;
  el.className = 'usage-badge' + (isLow ? ' low' : isMid ? ' mid' : '');
}

// ── Theme ─────────────────────────────────────────────────────────────────
function initTheme() {
  var t = localStorage.getItem('clarity_theme') || 'dark';
  document.documentElement.setAttribute('data-theme', t);
  document.getElementById('themeBtn').textContent = t === 'dark' ? '☀' : '☾';
}
function toggleTheme() {
  var cur = document.documentElement.getAttribute('data-theme') || 'dark';
  var next = cur === 'dark' ? 'light' : 'dark';
  document.documentElement.setAttribute('data-theme', next);
  localStorage.setItem('clarity_theme', next);
  document.getElementById('themeBtn').textContent = next === 'dark' ? '☀' : '☾';
}

// ── Command Palette ────────────────────────────────────────────────────────
var cmdOpen = false;
var cmdSelIdx = 0;
var cmdItemsArr = [];

var CMD_ACTIONS = [
  {icon:'◇', text:'New session', sub:'Start fresh', action:function(){newSession()}},
  {icon:'◈', text:'Weekly Review', sub:'See your digest', action:function(){showWeeklyDigest()}},
  {icon:'◎', text:'My DNA', sub:'Thinking patterns', action:function(){switchTab('profile')}},
  {icon:'○', text:'Check-ins', sub:'Decision follow-ups', action:function(){switchTab('checkins')}},
  {icon:'↗', text:'Share session', sub:'Current session', action:function(){shareSession()}}
];

function openCmd() {
  document.getElementById('cmdPalette').style.display = 'flex';
  setTimeout(function(){ document.getElementById('cmdInput').focus(); }, 50);
  cmdOpen = true;
  cmdSelIdx = 0;
  renderCmdDefault();
}
function closeCmd() {
  document.getElementById('cmdPalette').style.display = 'none';
  cmdOpen = false;
  cmdSelIdx = 0;
  document.getElementById('cmdInput').value = '';
}
function renderCmdDefault() {
  var html = '<div class="cmd-section-label">Actions</div>';
  CMD_ACTIONS.forEach(function(a, i) {
    html += '<div class="cmd-item' + (i===cmdSelIdx?' cmd-sel':'') + '" onclick="execCmdItem(' + i + ')">'
      + '<span class="cmd-icon">' + a.icon + '</span>'
      + '<span class="cmd-item-text">' + a.text + '</span>'
      + '<span class="cmd-item-sub">' + a.sub + '</span>'
      + '</div>';
  });
  cmdItemsArr = CMD_ACTIONS.map(function(a,i){return {type:'action',idx:i,action:a.action};});
  if (sessionsCache && sessionsCache.length) {
    html += '<div class="cmd-divider"></div><div class="cmd-section-label">Recent sessions</div>';
    var recent = sessionsCache.slice(0, 5);
    recent.forEach(function(s, i) {
      var ci = CMD_ACTIONS.length + i;
      html += '<div class="cmd-item' + (ci===cmdSelIdx?' cmd-sel':'') + '" onclick="execCmdItem(' + ci + ')">'
        + '<span class="cmd-icon">◦</span>'
        + '<span class="cmd-item-text">' + esc(s.title) + '</span>'
        + '<span class="cmd-item-sub">' + esc(s.updated_at.slice(0,10)) + '</span>'
        + '</div>';
      cmdItemsArr.push({type:'session',id:s.id});
    });
  }
  document.getElementById('cmdResults').innerHTML = html;
}
function renderCmdSearch(results, query) {
  cmdItemsArr = [];
  if (!results.length) {
    document.getElementById('cmdResults').innerHTML = '<div class="cmd-empty">No sessions found for "' + esc(query) + '"</div>';
    return;
  }
  var html = '<div class="cmd-section-label">Sessions</div>';
  results.forEach(function(s, i) {
    html += '<div class="cmd-item' + (i===cmdSelIdx?' cmd-sel':'') + '" onclick="execCmdItem(' + i + ')">'
      + '<span class="cmd-icon">◦</span>'
      + '<span class="cmd-item-text">' + hlMatch(s.title, query) + '</span>'
      + '<span class="cmd-item-sub">' + esc(s.created_at.slice(0,10)) + '</span>'
      + '</div>';
    cmdItemsArr.push({type:'session',id:s.id});
  });
  document.getElementById('cmdResults').innerHTML = html;
}
var cmdSearchTimer = null;
function handleCmdInput(val) {
  cmdSelIdx = 0;
  clearTimeout(cmdSearchTimer);
  if (!val.trim()) { renderCmdDefault(); return; }
  cmdSearchTimer = setTimeout(function() {
    fetch('/api/search?q=' + encodeURIComponent(val)).then(function(r){return r.json();}).then(function(d){
      renderCmdSearch(d.results, val);
    }).catch(function(){});
  }, 200);
}
function handleCmdKeydown(e) {
  var total = cmdItemsArr.length;
  if (e.key === 'ArrowDown') { e.preventDefault(); cmdSelIdx = Math.min(cmdSelIdx+1, total-1); refreshCmdSel(); }
  else if (e.key === 'ArrowUp') { e.preventDefault(); cmdSelIdx = Math.max(cmdSelIdx-1, 0); refreshCmdSel(); }
  else if (e.key === 'Enter') { e.preventDefault(); execCmdItem(cmdSelIdx); }
  else if (e.key === 'Escape') { e.preventDefault(); closeCmd(); }
}
function refreshCmdSel() {
  document.querySelectorAll('#cmdResults .cmd-item').forEach(function(el,i){
    el.classList.toggle('cmd-sel', i === cmdSelIdx);
  });
}
function execCmdItem(idx) {
  var item = cmdItemsArr[idx];
  if (!item) return;
  closeCmd();
  if (item.type === 'action') { item.action(); }
  else if (item.type === 'session') { switchTab('sessions'); openSession(item.id); }
}

var sessionsCache = [];

// ── Voice Input ────────────────────────────────────────────────────────────
var recognition = null;
var isRecording = false;

function initVoice() {
  var SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) return;
  document.getElementById('micBtn').style.display = 'flex';
  var hv = document.getElementById('hintVoice');
  if (hv) { hv.style.display = 'inline-flex'; hv.previousElementSibling.style.display = 'inline'; }
  recognition = new SpeechRecognition();
  recognition.continuous = true;
  recognition.interimResults = true;
  recognition.lang = 'en-US';
  recognition.onresult = function(event) {
    var transcript = '';
    for (var i = event.resultIndex; i < event.results.length; i++) {
      transcript += event.results[i][0].transcript;
    }
    var input = document.getElementById('mainInput');
    var existing = input.getAttribute('data-voice-base') || '';
    input.value = existing + transcript;
    autoResize(input);
  };
  recognition.onend = function() {
    if (isRecording) {
      // Store committed text as base for next segment
      var input = document.getElementById('mainInput');
      input.setAttribute('data-voice-base', input.value);
      recognition.start();
    } else {
      stopVoiceUI();
    }
  };
  recognition.onerror = function(e) {
    if (e.error !== 'no-speech') { stopVoiceUI(); }
  };
}

function toggleVoice() {
  if (!recognition) return;
  if (isRecording) {
    isRecording = false;
    recognition.stop();
    stopVoiceUI();
  } else {
    isRecording = true;
    var input = document.getElementById('mainInput');
    input.setAttribute('data-voice-base', input.value ? input.value + ' ' : '');
    recognition.start();
    var btn = document.getElementById('micBtn');
    btn.classList.add('active');
    btn.title = 'Click to stop recording';
    document.getElementById('inputHint').textContent = '🔴 Listening… click ◉ to stop';
    document.getElementById('inputHint').style.display = 'block';
  }
}

function stopVoiceUI() {
  isRecording = false;
  var btn = document.getElementById('micBtn');
  btn.classList.remove('active');
  btn.title = 'Speak your thoughts';
  document.getElementById('inputHint').textContent = '⌘↵ send · ◉ speak';
}

// ── Onboarding ─────────────────────────────────────────────────────────────
function checkOnboarding() {
  if (localStorage.getItem('onboarding_done')) return;
  fetch('/api/sessions').then(function(r){ return r.json(); }).then(function(sessions) {
    if (sessions.length === 0) {
      document.getElementById('onboardingOverlay').style.display = 'flex';
    }
  }).catch(function(){});
}

function dismissOnboarding() {
  document.getElementById('onboardingOverlay').style.display = 'none';
  localStorage.setItem('onboarding_done', '1');
}

function startWithPrompt(text) {
  dismissOnboarding();
  document.getElementById('mainInput').value = text;
  sendMessage();
}

function startWithCustom() {
  var val = document.getElementById('onboardingInput').value.trim();
  if (!val) return;
  dismissOnboarding();
  document.getElementById('mainInput').value = val;
  sendMessage();
}

// ── Hint bar ────────────────────────────────────────────────────────────────
function showHintBar(text) {
  document.getElementById('hintText').textContent = text;
  document.getElementById('hintBar').style.display = 'flex';
}

function dismissHint() {
  document.getElementById('hintBar').style.display = 'none';
}

document.addEventListener('keydown', function(e) {
  if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
    e.preventDefault();
    cmdOpen ? closeCmd() : openCmd();
  }
  if (e.altKey && e.key === 'v' && document.getElementById('micBtn').style.display !== 'none') {
    e.preventDefault();
    toggleVoice();
  }
});

async function init() {
  initTheme();
  await Promise.all([loadSessions(), loadProfile(), loadCheckins(), loadUsage(), loadTimeline(), loadStats(), loadActivity(), loadStreak(), loadMemories()]);
  document.getElementById('mainInput').focus();
  initVoice();
  checkOnboarding();
}

// ── Tabs ─────────────────────────────────────────────────────────────────
function switchTab(tab) {
  const names = ['sessions','profile','checkins'];
  document.querySelectorAll('.sidebar-tab').forEach((t,i) => {
    t.classList.toggle('active', names[i] === tab);
  });
  document.querySelectorAll('.sidebar-pane').forEach(p => p.classList.remove('active'));
  document.getElementById('pane-' + tab).classList.add('active');
  if (tab === 'sessions') {
    var si = document.getElementById('searchInput');
    if (si && si.value) { si.value = ''; loadSessions(); }
  }
  if (tab === 'profile') { loadProfile(); loadTimeline(); loadActivity(); loadMemories(); }
  if (tab === 'checkins') loadCheckins();
}

// ── Session Search ─────────────────────────────────────────────────────────
var searchTimer = null;

function handleSearch(query) {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(function() { doSearch(query); }, 280);
}

async function doSearch(query) {
  var q = query.trim();
  if (!q) { await loadSessions(); return; }
  try {
    var res = await fetch('/api/search?q=' + encodeURIComponent(q));
    var data = await res.json();
    renderSearchResults(data.results, q);
  } catch(e) {}
}

function hlMatch(text, query) {
  if (!query || !text) return esc(text || '');
  var lo = text.toLowerCase();
  var loQ = query.toLowerCase();
  var out = '';
  var last = 0;
  var idx;
  while ((idx = lo.indexOf(loQ, last)) !== -1) {
    out += esc(text.slice(last, idx));
    out += '<mark class="hl">' + esc(text.slice(idx, idx + query.length)) + '</mark>';
    last = idx + query.length;
  }
  out += esc(text.slice(last));
  return out;
}

function renderSearchResults(results, query) {
  var el = document.getElementById('sessionList');
  if (!results.length) {
    el.innerHTML = '<div class="sidebar-empty">No sessions found.<br><small style="color:var(--muted)">Try different keywords.</small></div>';
    return;
  }
  el.innerHTML = results.map(function(s) {
    var active = s.id === currentSessionId ? 'active' : '';
    var titleHtml = hlMatch(s.title, query);
    var snippetHtml = s.snippet ? hlMatch(s.snippet, query) : '';
    return '<div class="session-item ' + active + '" onclick="openSession(\'' + s.id + '\')">'
      + '<div class="session-item-title">' + titleHtml + '</div>'
      + (snippetHtml ? '<div class="search-result-snippet">' + snippetHtml + '</div>' : '')
      + '<div class="session-item-date">' + esc(s.created_at.slice(0,10)) + '</div>'
      + '</div>';
  }).join('');
}

// ── Stats Bar ──────────────────────────────────────────────────────────────
async function loadStats() {
  try {
    var res = await fetch('/api/stats');
    if (!res.ok) return;
    var d = await res.json();
    renderStats(d);
  } catch(e) {}
}

function renderStats(d) {
  var el = document.getElementById('statsBar');
  if (!el || d.total < 1) return;
  el.style.display = 'flex';
  el.innerHTML =
    '<div class="stat-item"><div class="stat-num">' + d.total + '</div><div class="stat-label">Decisions</div></div>' +
    '<div class="stat-item"><div class="stat-num">' + d.this_month + '</div><div class="stat-label">This Month</div></div>' +
    '<div class="stat-item"><div class="stat-num">' + d.tracked + '</div><div class="stat-label">Tracked</div></div>' +
    '<div class="stat-item"><div class="stat-num">' + d.resolved + '</div><div class="stat-label">Resolved</div></div>';
}

// ── Streak ────────────────────────────────────────────────────────────────
async function loadStreak() {
  try {
    var res = await fetch('/api/streak');
    if (!res.ok) return;
    var d = await res.json();
    renderStreak(d);
  } catch(e) {}
}
function renderStreak(d) {
  var el = document.getElementById('streakBadge');
  if (!el) return;
  if (!d.streak || d.streak < 1) { el.classList.remove('active','hot'); return; }
  el.classList.add('active');
  var isPB = d.streak >= d.best;
  el.title = d.streak + '-day thinking streak' + (isPB && d.streak > 1 ? ' · Personal best!' : d.best > 1 ? ' · Best: ' + d.best + ' days' : '');
  if (d.streak >= 7) el.classList.add('hot'); else el.classList.remove('hot');
  el.textContent = '🔥 ' + d.streak;
}

// ── Sessions ──────────────────────────────────────────────────────────────
async function loadSessions() {
  const res = await fetch('/api/sessions');
  const sessions = await res.json();
  sessionsCache = sessions;
  renderSessionList(sessions);
}

function renderSessionList(sessions) {
  const el = document.getElementById('sessionList');
  if (!sessions.length) {
    el.innerHTML = '<div class="sidebar-empty" style="text-align:center;padding:24px 16px">'
      + '<div style="font-size:24px;color:var(--accent);margin-bottom:10px">◇</div>'
      + '<div style="font-weight:600;margin-bottom:6px">Your decision history</div>'
      + '<div style="font-size:11.5px;color:var(--muted);line-height:1.6">Every session you think through<br>lives here — searchable forever.</div>'
      + '</div>';
    return;
  }
  el.innerHTML = sessions.map(s => `
    <div class="session-item ${s.id===currentSessionId?'active':''}" onclick="openSession('${s.id}')">
      <div class="session-item-title">${esc(s.title)}</div>
      <div class="session-item-date">${s.updated_at.slice(0,10)}</div>
      <button class="session-delete" onclick="deleteSession(event,'${s.id}')">×</button>
    </div>`).join('');
}

async function openSession(id) {
  currentSessionId = id;
  const res = await fetch(`/api/sessions/${id}/messages`);
  const data = await res.json();
  renderConversation(data.messages);
  await loadSessions();
  document.getElementById('exportBtn').style.display = 'block';
  document.getElementById('shareBtn').style.display = 'block';
  const hasAI = data.messages.some(m => m.role === 'assistant');
  document.getElementById('lensesBtn').style.display = hasAI ? 'block' : 'none';
  document.getElementById('welcome')?.remove();
  const last = [...data.messages].reverse().find(m => m.role === 'assistant');
  if (last) updateMap(last.content);
  if (hasAI) { setTimeout(loadPulse, 200); setTimeout(loadContrast, 900); setTimeout(loadRelated, 1500); }
  document.getElementById('mainInput').focus();
}

async function newSession() {
  currentSessionId = null;
  document.getElementById('messages').innerHTML = `
    <div class="welcome" id="welcome">
      <div class="welcome-icon">◇</div>
      <div class="welcome-title">What are you thinking through?</div>
      <div class="welcome-sub">Share a decision or problem. Clarity helps you think it through — not by giving answers, but by asking what actually matters.</div>
    </div>`;

  if (profileCache && profileCache.session_count >= 2) {
    const banner = buildDNABanner(profileCache);
    if (banner) {
      const msgs = document.getElementById('messages');
      msgs.insertAdjacentHTML('beforeend', banner);
    }
  }

  document.getElementById('mapContent').innerHTML = '';
  document.getElementById('mapEmpty').style.display = 'block';
  document.getElementById('exportBtn').style.display = 'none';
  document.getElementById('shareBtn').style.display = 'none';
  document.getElementById('lensesBtn').style.display = 'none';
  document.getElementById('mainInput').value = '';
  autoResize(document.getElementById('mainInput'));
  await loadSessions();
  document.getElementById('mainInput').focus();
}

function buildDNABanner(profile) {
  const lines = [];
  if (profile.recurring_tensions?.length)
    lines.push(`You tend to face: <strong>${profile.recurring_tensions.slice(0,2).join(' · ')}</strong>`);
  if (profile.blind_spots?.length)
    lines.push(`Watch for: <strong>${profile.blind_spots[0]}</strong>`);
  if (profile.outcome_insights?.length)
    lines.push(`Past outcomes show: <strong>${profile.outcome_insights[profile.outcome_insights.length - 1]}</strong>`);
  if (!lines.length) return '';
  return `<div class="dna-banner">
    <div class="dna-banner-label">◈ Clarity remembers</div>
    <div class="dna-banner-text">${lines.join('<br>')}</div>
  </div>`;
}

async function deleteSession(e, id) {
  e.stopPropagation();
  await fetch(`/api/sessions/${id}`, { method: 'DELETE' });
  if (currentSessionId === id) newSession();
  else loadSessions();
  loadCheckins(); loadStats();
}

// ── Check-ins ──────────────────────────────────────────────────────────────
async function loadCheckins() {
  try {
    const res = await fetch('/api/followups');
    const data = await res.json();
    renderCheckins(data);
    const pending = data.filter(f => f.status === 'pending').length;
    const badge = document.getElementById('checkinBadge');
    if (pending > 0) {
      badge.textContent = pending;
      badge.classList.add('show');
    } else {
      badge.classList.remove('show');
    }
  } catch(e) {}
}

function renderCheckins(items) {
  const el = document.getElementById('checkinList');
  if (!items.length) {
    el.innerHTML = '<div class="sidebar-empty">No decisions tracked yet.<br><br>When you explore a decision with Clarity, it will schedule a 30-day check-in to see what happened.</div>';
    return;
  }

  const today = new Date().toISOString().slice(0,10);
  el.innerHTML = items.map(f => {
    const isPending = f.status === 'pending';
    const isOverdue = isPending && f.followup_date <= today;
    const isReady = isPending && f.followup_date === today;
    let dateLabel, dateClass;
    if (isReady) { dateLabel = 'Ready for check-in today'; dateClass = 'ready'; }
    else if (isOverdue) { dateLabel = `Overdue — was due ${f.followup_date}`; dateClass = 'overdue'; }
    else if (isPending) { dateLabel = `Check-in on ${f.followup_date}`; dateClass = 'upcoming'; }
    else { dateLabel = `Completed ${f.updated_at ? f.updated_at.slice(0,10) : ''}`; dateClass = ''; }

    return `<div class="checkin-item ${isPending ? 'pending' : 'done'}" id="ci-${f.id}">
      <div class="checkin-decision">${esc(f.decision)}</div>
      <div class="checkin-meta">
        <div class="checkin-date ${dateClass}">${dateLabel}</div>
        <div class="checkin-dot"></div>
        <div class="checkin-from">${esc(f.session_title)}</div>
      </div>
      ${isPending ? `
        <button class="btn-respond" onclick="showCheckinForm(${f.id})">How did it go? →</button>
        <div class="checkin-form" id="cf-${f.id}">
          <textarea class="checkin-textarea" id="ct-${f.id}"
            placeholder="What happened? What did you decide in the end? What was the outcome?"></textarea>
          <button class="btn-submit-checkin" onclick="submitCheckin(${f.id})">Save outcome →</button>
        </div>
      ` : `
        <div class="checkin-outcome">"${esc(f.outcome)}"</div>
        ${f.insight ? `
          <div class="checkin-insight">
            <div class="checkin-insight-label">◇ Clarity's reflection</div>
            ${esc(f.insight)}
          </div>
        ` : ''}
      `}
    </div>`;
  }).join('');
}

function showCheckinForm(id) {
  const btn = document.querySelector(`#ci-${id} .btn-respond`);
  const form = document.getElementById(`cf-${id}`);
  if (form) {
    form.style.display = 'block';
    if (btn) btn.style.display = 'none';
    document.getElementById(`ct-${id}`)?.focus();
  }
}

async function submitCheckin(id) {
  const ta = document.getElementById(`ct-${id}`);
  const outcome = ta?.value?.trim();
  if (!outcome) return;

  const btn = document.querySelector(`#ci-${id} .btn-submit-checkin`);
  if (btn) { btn.disabled = true; btn.textContent = 'Saving…'; }

  try {
    const res = await fetch(`/api/followups/${id}/respond`, {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ outcome })
    });
    await loadCheckins();
    // Auto-scroll to the completed item
    setTimeout(() => {
      const el = document.getElementById(`ci-${id}`);
      el?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }, 100);
  } catch(e) {
    if (btn) { btn.disabled = false; btn.textContent = 'Save outcome →'; }
  }
}

// ── Messaging ─────────────────────────────────────────────────────────────
async function sendMessage() {
  const input = document.getElementById('mainInput');
  const text = input.value.trim();
  if (!text || isThinking) return;

  isThinking = true;
  document.getElementById('sendBtn').disabled = true;
  if (isRecording) { isRecording = false; recognition && recognition.stop(); stopVoiceUI(); }
  input.value = '';
  input.removeAttribute('data-voice-base');
  autoResize(input);
  document.getElementById('welcome')?.remove();

  if (!currentSessionId) {
    const res = await fetch('/api/sessions', {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ problem: text })
    });
    const data = await res.json();
    currentSessionId = data.session_id;
    await loadSessions(); loadStats(); loadStreak();
    document.getElementById('exportBtn').style.display = 'block';
    document.getElementById('shareBtn').style.display = 'block';
  }

  appendMessage('user', text);
  const cid = 'c' + Date.now();
  appendClarityPlaceholder(cid);

  let full = '';
  try {
    const res = await fetch(`/api/sessions/${currentSessionId}/think`, {
      method: 'POST',
      headers: uidHeaders(),
      body: JSON.stringify({ message: text })
    });

    if (res.status === 402) {
      const errData = await res.json();
      updateClarityMsg(cid, '');
      document.querySelector(`#${cid}`)?.closest('.msg')?.remove();
      showPaywallModal(true);
      isThinking = false;
      document.getElementById('sendBtn').disabled = false;
      input.focus();
      return;
    }

    const reader = res.body.getReader();
    const dec = new TextDecoder();
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      for (const line of dec.decode(value).split('\n')) {
        if (!line.startsWith('data: ')) continue;
        const raw = line.slice(6);
        if (raw === '[DONE]') {
          updateClarityMsg(cid, full, false); // remove streaming cursor
          await Promise.all([loadProfile(), loadUsage()]);
          setTimeout(loadPulse, 400); // async emotional pulse (non-blocking)
          setTimeout(loadContrast, 1400); // growth signal: fires after pulse settles
          setTimeout(loadRelated, 2000); // related past decisions, fires last
          if (document.querySelectorAll('.msg-clarity').length === 1) {
            setTimeout(autoTitleSession, 800); // auto-title on first AI response only
          }
          setTimeout(loadCheckins, 6000); // Check for new followups after detection delay
          document.getElementById('lensesBtn').style.display = 'block';
          localStorage.setItem('onboarding_done', '1');
          if (!localStorage.getItem('hint_lenses_shown')) {
            localStorage.setItem('hint_lenses_shown', '1');
            setTimeout(function() {
              showHintBar('Try ◈ Lenses for 4 perspectives on this decision (Stoic, Devil\'s Advocate, Entrepreneur, Analyst)');
            }, 1800);
          } else if (!localStorage.getItem('hint_dna_shown') && (document.querySelectorAll('.msg').length >= 4)) {
            localStorage.setItem('hint_dna_shown', '1');
            setTimeout(function() {
              showHintBar('After a few sessions, check "My DNA" to see the thinking patterns Clarity detects in you.');
            }, 1800);
          }
          break;
        }
        try {
          const d = JSON.parse(raw);
          if (d.token) { full += d.token; updateClarityMsg(cid, full, true); updateMap(full); }
          if (d.error) updateClarityMsg(cid, '⚠️ ' + d.error, false);
        } catch {}
      }
    }
  } catch (err) {
    updateClarityMsg(cid, '⚠️ ' + err.message);
  }

  isThinking = false;
  document.getElementById('sendBtn').disabled = false;
  input.focus();
}

function handleKey(e) {
  if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); sendMessage(); }
}

// ── Profile ───────────────────────────────────────────────────────────────
async function loadProfile() {
  try {
    const res = await fetch('/api/profile');
    profileCache = await res.json();
    renderProfile(profileCache);
  } catch {}
}

function renderProfile(p) {
  const el = document.getElementById('profileContent');
  if (!p || p.session_count < 2) {
    el.innerHTML = `<div class="profile-empty">Complete 2+ sessions and Clarity will build your Thinking DNA — your recurring tensions, blind spots, and decision style.</div>`;
    return;
  }

  let html = '';
  if (p.recurring_tensions?.length) {
    html += `<div class="profile-section">
      <div class="profile-section-label label-tension">Recurring Tensions</div>
      ${p.recurring_tensions.map(t=>`<span class="profile-tag">${esc(t)}</span>`).join('')}
    </div>`;
  }
  if (p.blind_spots?.length) {
    html += `<div class="profile-section">
      <div class="profile-section-label label-blind">Blind Spots</div>
      ${p.blind_spots.map(t=>`<div class="profile-text" style="margin-bottom:4px">· ${esc(t)}</div>`).join('')}
    </div>`;
  }
  if (p.decision_style) {
    html += `<div class="profile-section">
      <div class="profile-section-label label-style">Decision Style</div>
      <div class="profile-text">${esc(p.decision_style)}</div>
    </div>`;
  }
  if (p.recurring_themes?.length) {
    html += `<div class="profile-section">
      <div class="profile-section-label label-theme">Active Themes</div>
      ${p.recurring_themes.map(t=>`<span class="profile-tag">${esc(t)}</span>`).join('')}
    </div>`;
  }
  if (p.growth_edges?.length) {
    html += `<div class="profile-section">
      <div class="profile-section-label label-growth">Growth Edges</div>
      ${p.growth_edges.map(t=>`<div class="profile-text" style="margin-bottom:4px">↑ ${esc(t)}</div>`).join('')}
    </div>`;
  }
  if (p.outcome_insights?.length) {
    html += `<div class="profile-section">
      <div class="profile-section-label" style="color:#059669">◎ Learned from Outcomes</div>
      ${p.outcome_insights.map(t=>`<div class="profile-text" style="margin-bottom:4px;border-left:2px solid #6ee7b7;padding-left:8px">` + esc(t) + `</div>`).join('')}
    </div>`;
  }
  html += `<div class="profile-updated">Based on ${p.session_count} session${p.session_count!==1?'s':''}`;
  if (p.last_updated) html += ` · updated ${p.last_updated.slice(0,10)}`;
  html += `</div>`;
  el.innerHTML = html;
}

// ── User Memory ──────────────────────────────────────────────────────────
async function loadMemories() {
  try {
    var res = await fetch('/api/memories', {headers: uidHeaders()});
    if (!res.ok) return;
    var data = await res.json();
    renderMemories(data.memories || [], data.items || []);
  } catch(e) {}
}
function memoryAge(iso) {
  if (!iso) return '';
  var ms = Date.now() - new Date(iso + 'Z').getTime();
  var mins = Math.floor(ms / 60000);
  if (mins < 60) return mins + 'm ago';
  var hrs = Math.floor(mins / 60);
  if (hrs < 24) return hrs + 'h ago';
  var days = Math.floor(hrs / 24);
  return days + 'd ago';
}
var _memoriesRaw = [];
function renderMemories(memories, items) {
  _memoriesRaw = memories;
  var el = document.getElementById('memoryContent');
  if (!el) return;
  if (!memories.length) { el.style.display = 'none'; return; }
  el.style.display = 'block';
  var html = '<div class="memory-section"><div class="memory-label">🧠 What I Remember</div><div class="memory-list">';
  for (var i = 0; i < memories.length; i++) {
    var age = items[i] ? memoryAge(items[i].created_at) : '';
    var ageHtml = age ? '<span style="font-size:10px;color:var(--muted);margin-left:auto;white-space:nowrap">' + age + '</span>' : '';
    html += '<div class="memory-item" data-idx="' + i + '"><span class="mem-text">' + esc(memories[i]) + '</span>' + ageHtml + '<button class="memory-del" title="Forget this">×</button></div>';
  }
  html += '</div></div>';
  el.innerHTML = html;
  el.querySelectorAll('.memory-del').forEach(function(btn) {
    btn.addEventListener('click', function() {
      var item = btn.closest('.memory-item');
      var idx = parseInt(item.getAttribute('data-idx'), 10);
      var fact = _memoriesRaw[idx];
      if (!fact) return;
      btn.textContent = '…';
      fetch('/api/memories', {method:'DELETE', headers:uidHeaders(), body:JSON.stringify({fact:fact})})
        .then(function(res) { if (res.ok) { item.style.opacity='0'; setTimeout(function(){ item.remove(); }, 200); } else { btn.textContent='×'; } })
        .catch(function() { btn.textContent='×'; });
    });
  });
}

// ── Activity Heatmap ───────────────────────────────────────────────────────
async function loadActivity() {
  try {
    var res = await fetch('/api/activity');
    if (!res.ok) return;
    var data = await res.json();
    renderActivity(data.days || {});
  } catch(e) {}
}

function renderActivity(days) {
  var el = document.getElementById('activityContent');
  if (!el) return;
  var today = new Date(); today.setHours(0,0,0,0);
  // Start on the Sunday 12 full weeks before this week's Sunday
  var startDate = new Date(today);
  startDate.setDate(startDate.getDate() - today.getDay() - 12 * 7);
  var cells = ''; var activeDays = 0; var totalCount = 0;
  for (var w = 0; w < 13; w++) {
    for (var d = 0; d < 7; d++) {
      var date = new Date(startDate);
      date.setDate(startDate.getDate() + w * 7 + d);
      var dateStr = date.toISOString().slice(0, 10);
      var count = days[dateStr] || 0;
      var isFuture = date > today;
      var cls = 'activity-cell';
      if (isFuture) { cls += ' future'; }
      else if (count >= 4) { cls += ' l4'; }
      else if (count === 3) { cls += ' l3'; }
      else if (count === 2) { cls += ' l2'; }
      else if (count === 1) { cls += ' l1'; }
      if (!isFuture && count > 0) { activeDays++; totalCount += count; }
      var tip = isFuture ? '' : (dateStr + (count ? ': ' + count + ' session' + (count > 1 ? 's' : '') : ''));
      cells += '<div class="' + cls + '" title="' + tip + '"></div>';
    }
  }
  var meta = activeDays > 0
    ? '<div class="activity-meta">' + activeDays + ' active day' + (activeDays !== 1 ? 's' : '') + ' · ' + totalCount + ' session' + (totalCount !== 1 ? 's' : '') + ' in 13 weeks</div>'
    : '';
  el.innerHTML = '<div class="activity-section"><div class="activity-label">◈ Decision Activity</div><div class="activity-grid">' + cells + '</div>' + meta + '</div>';
  el.style.display = 'block';
}

// ── Growth Timeline ────────────────────────────────────────────────────────
async function loadTimeline() {
  try {
    const res = await fetch('/api/profile/timeline');
    const data = await res.json();
    renderTimeline(data.snapshots);
  } catch(e) {}
}

function renderTimeline(snapshots) {
  const el = document.getElementById('timelineContent');
  if (!el) return;
  if (!snapshots || snapshots.length < 2) {
    el.innerHTML = '';
    return;
  }

  const newest = snapshots[0];
  const oldest = snapshots[snapshots.length - 1];
  const fromDate = oldest.created_at ? oldest.created_at.slice(0,10) : '';
  const toDate = newest.created_at ? newest.created_at.slice(0,10) : '';

  let diffHtml = '';

  // Decision style change
  if (oldest.decision_style && newest.decision_style && oldest.decision_style !== newest.decision_style) {
    diffHtml += '<div style="margin-bottom:7px">'
      + '<div style="font-size:9px;font-weight:700;text-transform:uppercase;letter-spacing:.4px;color:#6b7280;margin-bottom:3px">Decision Style</div>'
      + '<div style="font-size:11px;color:#9ca3af;text-decoration:line-through;line-height:1.4">' + esc(oldest.decision_style.slice(0,90)) + '</div>'
      + '<div style="font-size:11px;color:#065f46;line-height:1.4">' + esc(newest.decision_style.slice(0,90)) + '</div>'
      + '</div>';
  }

  // New blind spots acquired
  const newBlinds = (newest.blind_spots || []).filter(function(b) { return (oldest.blind_spots || []).indexOf(b) === -1; });
  if (newBlinds.length) {
    diffHtml += '<div style="margin-bottom:7px">'
      + '<div style="font-size:9px;font-weight:700;text-transform:uppercase;letter-spacing:.4px;color:#d97706;margin-bottom:3px">Newly Aware Of</div>'
      + newBlinds.map(function(b) { return '<span style="display:inline-block;background:#fef3c7;color:#92400e;border-radius:4px;padding:1px 6px;font-size:10.5px;margin:1px 2px 1px 0">' + esc(b.slice(0,55)) + '</span>'; }).join('')
      + '</div>';
  }

  // Blind spots resolved (in oldest but not newest)
  const resolvedBlinds = (oldest.blind_spots || []).filter(function(b) { return (newest.blind_spots || []).indexOf(b) === -1; });
  if (resolvedBlinds.length) {
    diffHtml += '<div style="margin-bottom:7px">'
      + '<div style="font-size:9px;font-weight:700;text-transform:uppercase;letter-spacing:.4px;color:#059669;margin-bottom:3px">Grown Past</div>'
      + resolvedBlinds.map(function(b) { return '<span style="display:inline-block;background:#d1fae5;color:#065f46;border-radius:4px;padding:1px 6px;font-size:10.5px;margin:1px 2px 1px 0;text-decoration:line-through">' + esc(b.slice(0,55)) + '</span>'; }).join('')
      + '</div>';
  }

  // New outcome learnings
  const newInsights = (newest.outcome_insights || []).filter(function(i) { return (oldest.outcome_insights || []).indexOf(i) === -1; });
  if (newInsights.length) {
    diffHtml += '<div style="margin-bottom:4px">'
      + '<div style="font-size:9px;font-weight:700;text-transform:uppercase;letter-spacing:.4px;color:#059669;margin-bottom:3px">New Learnings</div>'
      + newInsights.map(function(i) { return '<div style="font-size:11px;color:#065f46;line-height:1.5;border-left:2px solid #6ee7b7;padding-left:6px;margin-bottom:3px">' + esc(i) + '</div>'; }).join('')
      + '</div>';
  }

  var html = '<div class="timeline-section">'
    + '<div class="timeline-section-label">◈ Your Growth</div>';

  if (diffHtml) {
    html += '<div class="timeline-diff">'
      + '<div class="timeline-diff-head">◎ ' + esc(fromDate) + ' → ' + esc(toDate) + '</div>'
      + diffHtml
      + '</div>';
  }

  // Chronological entries (up to 4, newest first)
  var entries = snapshots.slice(0, 4);
  html += entries.map(function(s, i) {
    var date = s.created_at ? s.created_at.slice(0,10) : '';
    var keyText = '';
    if (s.decision_style) keyText = s.decision_style.slice(0,72);
    else if (s.blind_spots && s.blind_spots.length) keyText = s.blind_spots[0].slice(0,72);
    else if (s.recurring_tensions && s.recurring_tensions.length) keyText = s.recurring_tensions[0].slice(0,72);
    var dotColor = (i === 0) ? 'var(--accent)' : '#d1d5db';
    return '<div class="timeline-entry">'
      + '<div class="timeline-dot" style="background:' + dotColor + '"></div>'
      + '<div>'
      + '<div class="timeline-entry-date">' + esc(date) + (i === 0 ? ' · now' : '') + '</div>'
      + '<div class="timeline-entry-text">' + esc(keyText || 'DNA snapshot') + '</div>'
      + '</div></div>';
  }).join('');

  html += '</div>';
  el.innerHTML = html;
}

// ── Render helpers ─────────────────────────────────────────────────────────
function renderConversation(msgs) {
  const el = document.getElementById('messages');
  el.innerHTML = '';
  for (const m of msgs) {
    if (m.role === 'user') appendMessage('user', m.content);
    else appendClarityMessage(m.content);
  }
}
// ── Markdown renderer (lightweight, XSS-safe) ──────────────────────────────
function inlineMd(text) {
  return text
    .replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>')
    .replace(/\*([^*\n]+)\*/g, '<em>$1</em>');
}
function renderMarkdown(raw) {
  var escaped = esc(raw);
  var blocks = escaped.split(/\n\n+/);
  var html = '';
  for (var i = 0; i < blocks.length; i++) {
    var block = blocks[i].trim();
    if (!block) continue;
    var lines = block.split('\n');
    var listItems = lines.filter(function(l){ return /^[-*•]\s/.test(l.trim()); });
    if (listItems.length > 0 && listItems.length === lines.filter(function(l){ return l.trim(); }).length) {
      html += '<ul>' + lines.map(function(l){
        var item = l.replace(/^[-*•]\s+/, '').trim();
        return item ? '<li>' + inlineMd(item) + '</li>' : '';
      }).join('') + '</ul>';
    } else {
      html += '<p>' + inlineMd(block.replace(/\n/g, '<br>')) + '</p>';
    }
  }
  return html || '<p>' + escaped + '</p>';
}

function appendMessage(role, text) {
  const el = document.getElementById('messages');
  const div = document.createElement('div');
  div.className = `msg msg-${role}`;
  div.innerHTML = `<div class="msg-label">${role==='user'?'You':'Clarity'}</div><div class="msg-text">${esc(text)}</div>`;
  el.appendChild(div);
  div.scrollIntoView({behavior:'smooth',block:'nearest'});
}
function appendClarityMessage(text) {
  const el = document.getElementById('messages');
  const div = document.createElement('div');
  div.className = 'msg msg-clarity';
  div.innerHTML = `<div class="msg-label">Clarity</div><div class="msg-text">${renderMarkdown(text)}</div><button class="msg-copy-btn" onclick="copyMsg(this)">Copy</button>`;
  el.appendChild(div);
}
function appendClarityPlaceholder(id) {
  const el = document.getElementById('messages');
  const div = document.createElement('div');
  div.className = 'msg msg-clarity';
  div.innerHTML = `<div class="msg-label"><div class="dot"></div> Thinking…</div><div class="msg-text" id="${id}"><div class="skel-lines"><div class="skel-line s1"></div><div class="skel-line s2"></div><div class="skel-line s3"></div></div></div>`;
  el.appendChild(div);
  div.scrollIntoView({behavior:'smooth',block:'nearest'});
}
function updateClarityMsg(id, text, streaming) {
  const el = document.getElementById(id);
  if (!el) return;
  if (streaming) {
    el.innerHTML = esc(text) + '<span class="stream-cursor"></span>';
  } else {
    el.innerHTML = renderMarkdown(text);
    const msgDiv = el.closest('.msg-clarity');
    if (msgDiv && !msgDiv.querySelector('.msg-copy-btn')) {
      const btn = document.createElement('button');
      btn.className = 'msg-copy-btn';
      btn.textContent = 'Copy';
      btn.setAttribute('onclick', 'copyMsg(this)');
      msgDiv.appendChild(btn);
    }
  }
  const lbl = el.previousElementSibling;
  if (lbl?.querySelector('.dot')) lbl.textContent = 'Clarity';
  el.scrollIntoView({behavior:'smooth',block:'nearest'});
}

function copyMsg(btn) {
  const msgDiv = btn.closest('.msg-clarity');
  const text = msgDiv?.querySelector('.msg-text')?.textContent || '';
  navigator.clipboard.writeText(text).then(function() {
    btn.textContent = '✓ Copied';
    btn.classList.add('copied');
    setTimeout(function() {
      btn.textContent = 'Copy';
      btn.classList.remove('copied');
    }, 1500);
  }).catch(function() {});
}

// ── Auto-title ─────────────────────────────────────────────────────────────
async function autoTitleSession() {
  if (!currentSessionId) return;
  var key = 'titled_' + currentSessionId;
  if (localStorage.getItem(key)) return;
  localStorage.setItem(key, '1');
  try {
    var res = await fetch('/api/sessions/' + currentSessionId + '/autotitle', {
      method: 'POST', headers: uidHeaders()
    });
    if (!res.ok) return;
    var d = await res.json();
    if (d.title) {
      var el = document.querySelector('.session-item.active .session-item-title');
      if (el) {
        el.textContent = d.title;
        el.style.transition = 'color .4s';
        el.style.color = 'var(--accent)';
        setTimeout(function() { el.style.color = ''; }, 700);
      }
    }
  } catch(e) {}
}

// ── Related Past Decisions ─────────────────────────────────────────────────
async function loadRelated() {
  if (!currentSessionId) return;
  try {
    var res = await fetch('/api/sessions/' + currentSessionId + '/related');
    if (!res.ok) return;
    var d = await res.json();
    if (d.related && d.related.length > 0) renderRelated(d.related);
  } catch(e) {}
}

function renderRelated(items) {
  var mapContent = document.getElementById('mapContent');
  if (!mapContent || !items || items.length === 0) return;
  var el = document.getElementById('relatedSection');
  if (!el) {
    el = document.createElement('div');
    el.id = 'relatedSection';
    el.className = 'related-section';
    mapContent.appendChild(el);
    document.getElementById('mapEmpty').style.display = 'none';
  }
  el.innerHTML = '<div class="related-label">🔗 Related Thinking</div>'
    + items.map(function(item) {
        return '<div class="related-item" onclick="openSession(\'' + esc(item.id) + '\')">'
          + '<div class="related-item-title">' + esc(item.title) + '</div>'
          + '<div class="related-item-date">' + esc(item.date) + '</div>'
          + '</div>';
      }).join('');
}

// ── Map ────────────────────────────────────────────────────────────────────
function updateMap(text) {
  const s = {
    tension:    extract(text,'🎯 CORE TENSION',['🔍','❓','🗺️','💡']),
    assumption: extract(text,'🔍 HIDDEN ASSUMPTION',['🎯','❓','🗺️','💡']),
    question:   extract(text,'❓ THE KEY QUESTION',['🎯','🔍','🗺️','💡']),
    angles:     extract(text,'🗺️ UNEXPLORED ANGLES',['🎯','🔍','❓','💡']),
    move:       extract(text,'💡 NEXT MOVE',['🎯','🔍','❓','🗺️']),
  };
  if (!Object.values(s).some(v=>v?.trim())) return;
  document.getElementById('mapEmpty').style.display = 'none';
  let html = '';
  if (s.tension)    html += blk('label-tension','⚡ Core Tension',`<div class="map-block-text">${esc(s.tension.trim())}</div>`);
  if (s.assumption) html += blk('label-blind','⚠ Hidden Assumption',`<div class="map-block-text">${esc(s.assumption.trim())}</div>`);
  if (s.question)   html += blk('label-style','❓ Key Question',`<div class="map-block-text" style="color:var(--accent);font-weight:500">${esc(s.question.trim())}</div>`);
  if (s.angles) {
    const rows = s.angles.trim().split('\n').filter(l=>l.trim())
      .map(l=>`<div class="angle-row"><div class="angle-dot"></div><div>${esc(l.replace(/^[•\-\*]\s*/,''))}</div></div>`).join('');
    html += blk('label-theme','🗺 Unexplored Angles', rows);
  }
  if (s.move) html += blk('label-tension','→ Next Move',`<div class="move-box">${esc(s.move.trim())}</div>`);
  document.getElementById('mapContent').innerHTML = html;
}
function blk(lc, title, inner) {
  return `<div class="map-block"><div class="map-block-label ${lc}">${title}</div>${inner}</div>`;
}
function extract(text, start, ends) {
  const i = text.indexOf(start);
  if (i===-1) return '';
  const from = i+start.length;
  let to = text.length;
  for (const e of ends) { const j=text.indexOf(e,from); if(j!==-1&&j<to) to=j; }
  return text.slice(from,to).replace(/^[\n\r]+/,'').replace(/[\n\r]+$/,'');
}

// ── Emotional Pulse ────────────────────────────────────────────────────────
async function loadPulse() {
  if (!currentSessionId) return;
  try {
    const res = await fetch('/api/sessions/' + currentSessionId + '/pulse', {
      method: 'POST', headers: uidHeaders()
    });
    if (!res.ok) return;
    const p = await res.json();
    renderPulse(p);
  } catch {}
}

function renderPulse(p) {
  const mapBody = document.querySelector('.map-body');
  if (!mapBody) return;
  let el = document.getElementById('pulseSection');
  if (!el) {
    el = document.createElement('div');
    el.id = 'pulseSection';
    el.className = 'pulse-section';
    mapBody.insertBefore(el, mapBody.firstChild);
    document.getElementById('mapEmpty').style.display = 'none';
  }
  const conf = p.confidence || 'medium';
  const state = (p.state || 'neutral').toLowerCase().replace(/[^a-z]/g,'');
  const clarityClass = 'c' + Math.min(5, Math.max(1, parseInt(p.clarity) || 3));
  el.innerHTML = '<div class="pulse-label">◉ Thinking Pulse</div>'
    + '<div class="pulse-row"><span class="pulse-dim">Confidence</span><div class="pulse-track"><div class="pulse-fill ' + conf + '"></div></div></div>'
    + '<div class="pulse-row"><span class="pulse-dim">Clarity</span><div class="pulse-track"><div class="pulse-fill ' + clarityClass + '"></div></div></div>'
    + '<div class="pulse-state-row"><span class="pulse-dim">State</span><span class="pulse-state ' + state + '">' + state + '</span></div>'
    + (p.signal ? '<div class="pulse-signal">"' + esc(p.signal) + '"</div>' : '');
}

// ── Thought Contrast (Growth Signal) ──────────────────────────────────────
async function loadContrast() {
  if (!currentSessionId) return;
  try {
    const res = await fetch('/api/sessions/' + currentSessionId + '/contrast', {
      method: 'POST', headers: uidHeaders()
    });
    if (!res.ok) return;
    const d = await res.json();
    if (d.has_insight) renderContrast(d);
  } catch {}
}

function renderContrast(d) {
  const mapBody = document.querySelector('.map-body');
  if (!mapBody) return;
  let el = document.getElementById('contrastSection');
  if (!el) {
    el = document.createElement('div');
    el.id = 'contrastSection';
    el.className = 'contrast-section';
    // Insert after pulseSection if it exists, else at top
    const pulse = document.getElementById('pulseSection');
    if (pulse && pulse.nextSibling) {
      mapBody.insertBefore(el, pulse.nextSibling);
    } else if (pulse) {
      mapBody.appendChild(el);
    } else {
      mapBody.insertBefore(el, mapBody.firstChild);
    }
  }
  el.innerHTML = '<div class="contrast-label">◎ Growth Signal'
    + '<span class="contrast-since">vs ' + esc(d.since || 'before') + '</span></div>'
    + '<div class="contrast-bar"></div>'
    + '<div class="contrast-text">' + esc(d.growth) + '</div>';
}

async function exportSession() {
  if (!currentSessionId) return;
  const a = document.createElement('a');
  a.href = `/api/sessions/${currentSessionId}/export`;
  a.download = `clarity-${currentSessionId}.md`;
  a.click();
}

// ── 4 Lenses (Perspectives) ────────────────────────────────────────────────
async function loadPerspectives() {
  if (!currentSessionId) return;
  const btn = document.getElementById('lensesBtn');
  btn.disabled = true;
  btn.textContent = '◈ …';

  // Show loading in map
  let lensEl = document.getElementById('lensesSection');
  if (!lensEl) {
    lensEl = document.createElement('div');
    lensEl.id = 'lensesSection';
    lensEl.className = 'lenses-section';
    document.getElementById('mapContent').appendChild(lensEl);
    document.getElementById('mapEmpty').style.display = 'none';
  }
  lensEl.innerHTML = '<div class="lenses-loading">◈ Generating 4 lenses…</div>';

  try {
    const res = await fetch('/api/sessions/' + currentSessionId + '/perspectives', { method: 'POST' });
    if (!res.ok) {
      const e = await res.json();
      lensEl.innerHTML = '<div class="lenses-loading">⚠ ' + esc(e.detail || 'Error') + '</div>';
      btn.disabled = false;
      btn.textContent = '◈ Lenses';
      return;
    }
    const d = await res.json();
    renderLenses(lensEl, d);
  } catch (err) {
    lensEl.innerHTML = '<div class="lenses-loading">⚠ ' + esc(err.message) + '</div>';
  }
  btn.disabled = false;
  btn.textContent = '◈ Lenses';
}

function renderLenses(el, d) {
  const cards = [
    { key: 'stoic',        cls: 'lens-stoic',        label: '⚖ The Stoic' },
    { key: 'devil',        cls: 'lens-devil',        label: '☠ Devil\'s Advocate' },
    { key: 'entrepreneur', cls: 'lens-entrepreneur', label: '🚀 The Entrepreneur' },
    { key: 'analyst',      cls: 'lens-analyst',      label: '📊 The Analyst' },
  ];
  const html = '<div class="lenses-label">◈ 4 Lenses</div>'
    + '<div class="lenses-grid">'
    + cards.map(c => '<div class="lens-card ' + c.cls + '">'
        + '<div class="lens-card-label">' + c.label + '</div>'
        + '<div class="lens-card-text">' + esc(d[c.key] || '') + '</div>'
        + '</div>').join('')
    + '</div>';
  el.innerHTML = html;
}

async function shareSession() {
  if (!currentSessionId) return;
  const btn = document.getElementById('shareBtn');
  const orig = btn.textContent;
  btn.textContent = '…';
  btn.disabled = true;
  try {
    const res = await fetch(`/api/sessions/${currentSessionId}/share`, { method: 'POST' });
    const data = await res.json();
    showShareModal(data.share_url);
  } catch(e) {}
  btn.textContent = orig;
  btn.disabled = false;
}

function showShareModal(url) {
  document.getElementById('shareModal')?.remove();
  const modal = document.createElement('div');
  modal.className = 'share-modal';
  modal.id = 'shareModal';
  modal.innerHTML = `
    <div class="share-modal-box">
      <button class="share-modal-close" onclick="document.getElementById('shareModal').remove()">×</button>
      <div class="share-modal-title">Share this thinking session</div>
      <div class="share-modal-sub">Anyone with this link can read the session — no login needed.</div>
      <div class="share-url-row">
        <input class="share-url-input" id="shareUrlInput" value="${esc(url)}" readonly onclick="this.select()">
        <button class="btn-copy" id="copyBtn" onclick="copyShareUrl('${esc(url)}')">Copy</button>
      </div>
      <a class="share-view-link" href="${esc(url)}" target="_blank">↗ Preview the shared page</a>
    </div>`;
  modal.addEventListener('click', e => { if (e.target === modal) modal.remove(); });
  document.body.appendChild(modal);
  document.getElementById('shareUrlInput')?.select();
}

function copyShareUrl(url) {
  navigator.clipboard.writeText(url).then(() => {
    const btn = document.getElementById('copyBtn');
    if (btn) { btn.textContent = 'Copied!'; setTimeout(() => { btn.textContent = 'Copy'; }, 2000); }
  });
}

// ── Paywall ───────────────────────────────────────────────────────────────
function showPaywallModal(limitHit) {
  document.getElementById('paywallModal')?.remove();
  const modal = document.createElement('div');
  modal.className = 'paywall-modal';
  modal.id = 'paywallModal';
  const u = usageCache || {};
  const stripeLink = (u.stripe_url && u.stripe_url !== '#upgrade') ? u.stripe_url : '#upgrade';
  const subText = limitHit
    ? 'You\'ve used all ' + (u.limit || 5) + ' free sessions for today. Your best thinking often happens in the follow-up — go Pro to keep going.'
    : 'Join founders, PMs, and executives who use Clarity to make better decisions — without the $300/hr coach.';
  const titleText = limitHit ? 'Don\'t stop here — keep thinking' : 'Think without limits';
  modal.innerHTML = '<div class="paywall-box">'
    + '<button class="paywall-close" onclick="document.getElementById(\'paywallModal\').remove()">×</button>'
    + '<div class="paywall-eyebrow">Clarity Pro</div>'
    + '<div class="paywall-title">' + titleText + '</div>'
    + '<div class="paywall-sub">' + esc(subText) + '</div>'
    + '<div class="paywall-social"><span class="paywall-stars">★★★★★</span><span>Trusted by founders, PMs &amp; executives</span></div>'
    + '<div class="plan-pro-card">'
    + '<div class="plan-pro-badge">Most Popular</div>'
    + '<div class="plan-pro-top"><span class="plan-pro-name">Pro</span><div><span class="plan-pro-price">$9<em>/month</em></span></div></div>'
    + '<ul class="plan-pro-features">'
    + '<li>Never hit a limit when clarity matters most</li>'
    + '<li>Clarity remembers you — every pattern, every insight</li>'
    + '<li>Weekly digest surfaces what you\'re avoiding</li>'
    + '<li>Track decisions. Own your growth over time.</li>'
    + '<li>Every new feature, the moment it ships</li>'
    + '</ul></div>'
    + '<a class="btn-upgrade" href="' + esc(stripeLink) + '" target="_blank" rel="noopener">Unlock Unlimited Thinking →</a>'
    + '<div class="paywall-annual">or <strong>save 20%</strong> with annual billing · $7/mo</div>'
    + '<div class="paywall-trust"><span>✓ Cancel anytime</span><span>✓ Secure via Stripe</span><span>✓ Instant access</span></div>'
    + '<div class="plan-free-card"><div class="plan-free-left"><strong>Free</strong>5 sessions/day · Thinking Map · DNA · Share</div><span class="plan-free-tag">Current plan</span></div>'
    + '<div class="paywall-divider">have a pro code?</div>'
    + '<div class="pro-code-row"><input class="pro-code-input" id="proCodeInput" placeholder="CLARITYPRO2026" />'
    + '<button class="btn-redeem" onclick="redeemProCode()">Redeem</button></div>'
    + '<div class="paywall-code-msg" id="proCodeMsg"></div>'
    + '</div>';
  modal.addEventListener('click', e => { if (e.target === modal) modal.remove(); });
  document.body.appendChild(modal);
  document.getElementById('proCodeInput')?.focus();
}

async function redeemProCode() {
  const input = document.getElementById('proCodeInput');
  const msg = document.getElementById('proCodeMsg');
  const code = input?.value?.trim();
  if (!code) return;
  msg.style.color = 'var(--muted)';
  msg.textContent = 'Checking…';
  try {
    const res = await fetch('/api/pro/unlock', {
      method: 'POST',
      headers: uidHeaders(),
      body: JSON.stringify({ code })
    });
    const data = await res.json();
    if (res.ok) {
      msg.style.color = 'var(--green)';
      msg.textContent = '✓ ' + data.message;
      await loadUsage();
      setTimeout(() => document.getElementById('paywallModal')?.remove(), 1500);
    } else {
      msg.style.color = 'var(--red)';
      msg.textContent = '✗ ' + (data.detail || 'Invalid code');
    }
  } catch {
    msg.style.color = 'var(--red)';
    msg.textContent = '✗ Network error';
  }
}

// ── Weekly Digest ─────────────────────────────────────────────────────────
async function showWeeklyDigest() {
  document.getElementById('digestModal')?.remove();
  var modal = document.createElement('div');
  modal.className = 'digest-modal';
  modal.id = 'digestModal';
  modal.innerHTML = '<div class="digest-box">'
    + '<button class="digest-close" onclick="document.getElementById(\'digestModal\').remove()">×</button>'
    + '<div class="digest-eyebrow">◈ Weekly Review</div>'
    + '<div class="digest-title">Your Decision Digest</div>'
    + '<div class="digest-loading" id="digestLoading">Generating your digest…</div>'
    + '<div id="digestContent" style="display:none"></div>'
    + '</div>';
  modal.addEventListener('click', function(e) { if (e.target === modal) modal.remove(); });
  document.body.appendChild(modal);

  try {
    var res = await fetch('/api/weekly-digest', {
      method: 'POST',
      headers: uidHeaders(),
      body: JSON.stringify({})
    });
    var data = await res.json();
    renderDigest(data);
  } catch(e) {
    document.getElementById('digestLoading').textContent = 'Could not load digest. Try again later.';
  }
}

function renderDigest(data) {
  var loadEl = document.getElementById('digestLoading');
  var contentEl = document.getElementById('digestContent');
  if (loadEl) loadEl.style.display = 'none';
  if (!contentEl) return;

  var statsHtml = '';
  if (data.has_content) {
    statsHtml = '<div class="digest-stats">'
      + '<div class="digest-stat"><div class="digest-stat-n">' + (data.session_count || 0) + '</div><div class="digest-stat-l">Sessions</div></div>'
      + '<div class="digest-stat"><div class="digest-stat-n">' + (data.pending_checkins || 0) + '</div><div class="digest-stat-l">Open Decisions</div></div>'
      + '</div>';
  }

  var digestText = data.digest || '';
  // Render **bold** markdown inline
  var rendered = esc(digestText).replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');

  var emailSection = '';
  if (data.subscribed_email) {
    emailSection = '<div style="margin-top:16px;font-size:12px;color:var(--green)">✓ Weekly digest will be sent to ' + esc(data.subscribed_email) + '</div>';
  } else {
    emailSection = '<hr class="digest-divider">'
      + '<div class="digest-email-label">Get this every Monday</div>'
      + '<div class="digest-email-sub">Subscribe to receive your weekly decision digest by email.</div>'
      + '<div class="digest-email-row">'
      + '<input class="digest-email-input" id="digestEmailInput" type="email" placeholder="your@email.com">'
      + '<button class="btn-subscribe" onclick="subscribeDigest()">Subscribe</button>'
      + '</div>'
      + '<div class="digest-sub-msg" id="digestSubMsg"></div>';
  }

  contentEl.innerHTML = statsHtml
    + '<div class="digest-body">' + rendered + '</div>'
    + emailSection;
  contentEl.style.display = 'block';
}

async function subscribeDigest() {
  var input = document.getElementById('digestEmailInput');
  var msg = document.getElementById('digestSubMsg');
  var email = input?.value?.trim();
  if (!email) return;
  msg.style.color = 'var(--muted)';
  msg.textContent = 'Subscribing…';
  try {
    var res = await fetch('/api/subscribe', {
      method: 'POST',
      headers: uidHeaders(),
      body: JSON.stringify({ email: email })
    });
    var d = await res.json();
    if (res.ok) {
      msg.style.color = 'var(--green)';
      msg.textContent = '✓ ' + d.message;
      if (input) input.disabled = true;
    } else {
      msg.style.color = 'var(--red)';
      msg.textContent = '✗ ' + (d.detail || 'Error');
    }
  } catch {
    msg.style.color = 'var(--red)';
    msg.textContent = '✗ Network error';
  }
}

function esc(t) {
  return String(t).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
function autoResize(el) {
  el.style.height='auto';
  el.style.height=Math.min(el.scrollHeight,140)+'px';
}

init();
</script>

<div class="cmd-overlay" id="cmdPalette" style="display:none" onclick="if(event.target===this)closeCmd()">
  <div class="cmd-box">
    <div class="cmd-input-row">
      <span class="cmd-search-icon">◈</span>
      <input class="cmd-input" id="cmdInput" placeholder="Search sessions or run a command…"
        oninput="handleCmdInput(this.value)"
        onkeydown="handleCmdKeydown(event)">
      <span class="cmd-esc">ESC</span>
    </div>
    <div class="cmd-results" id="cmdResults"></div>
  </div>
</div>

<div class="onboarding-overlay" id="onboardingOverlay" style="display:none">
  <div class="onboarding-card">
    <span class="onboarding-diamond">◇</span>
    <h2 class="onboarding-title">Think before you decide.</h2>
    <p class="onboarding-sub">Clarity doesn't give you answers.<br>It asks the questions that actually matter.</p>
    <div class="onboarding-label">Pick a decision you've been delaying</div>
    <div class="onboarding-starters">
      <button class="onboarding-chip" onclick="startWithPrompt('I\'m considering a career change and not sure if now is the right time')">Career change</button>
      <button class="onboarding-chip" onclick="startWithPrompt('I\'m deciding whether to move to a new city')">Big move</button>
      <button class="onboarding-chip" onclick="startWithPrompt('I\'m thinking about starting a new project or business')">New project</button>
      <button class="onboarding-chip" onclick="startWithPrompt('I have a relationship decision I\'ve been avoiding')">Relationship</button>
    </div>
    <div class="onboarding-divider">or type your own</div>
    <div class="onboarding-custom">
      <input class="onboarding-input" id="onboardingInput" placeholder="What's on your mind?"
        onkeydown="if(event.key==='Enter'){startWithCustom()}">
      <button class="onboarding-go" onclick="startWithCustom()">Start →</button>
    </div>
    <span class="onboarding-skip" onclick="dismissOnboarding()">Skip for now</span>
  </div>
</div>

</body>
</html>"""


if __name__ == "__main__":
    print("◇ Clarity v1.0 — Session Search")
    print("  http://localhost:8765")
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="warning")

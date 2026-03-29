"""
User profile DB layer — Postgres via psycopg2.

Table: user_profiles
  id            SERIAL PRIMARY KEY
  session_id    TEXT UNIQUE NOT NULL
  name          TEXT
  age           INT
  address       TEXT
  address_area  TEXT
  conditions    TEXT[]          -- e.g. ['diabetes', 'hypertension']
  allergies     TEXT[]
  medications   JSONB           -- [{"name": "Metformin", "dose": "500mg"}]
  baseline_bp   TEXT            -- e.g. "120/80"
  baseline_hr   INT
  music_prefs   TEXT
  created_at    TIMESTAMPTZ DEFAULT NOW()
  updated_at    TIMESTAMPTZ DEFAULT NOW()
"""
import os
import logging
from typing import Optional, Dict, Any

import psycopg2
import psycopg2.extras

logger = logging.getLogger(__name__)

_conn = None


def _get_conn():
    global _conn
    if _conn is None or _conn.closed:
        _conn = psycopg2.connect(os.environ["DATABASE_URL"])
        _conn.autocommit = True
    return _conn


def init_db():
    """Create all required tables if they don't exist."""
    sql = """
    CREATE TABLE IF NOT EXISTS user_profiles (
        id            SERIAL PRIMARY KEY,
        session_id    TEXT UNIQUE NOT NULL,
        name          TEXT,
        age           INT,
        address       TEXT,
        address_area  TEXT,
        conditions    TEXT[]          DEFAULT '{}',
        allergies     TEXT[]          DEFAULT '{}',
        medications   JSONB           DEFAULT '[]',
        baseline_bp   TEXT,
        baseline_hr   INT,
        music_prefs   TEXT,
        created_at    TIMESTAMPTZ     DEFAULT NOW(),
        updated_at    TIMESTAMPTZ     DEFAULT NOW()
    );

    CREATE TABLE IF NOT EXISTS conversations (
        id         SERIAL PRIMARY KEY,
        session_id TEXT NOT NULL,
        role       TEXT NOT NULL,
        content    TEXT NOT NULL,
        agent      TEXT,
        created_at TIMESTAMPTZ DEFAULT NOW()
    );
    CREATE INDEX IF NOT EXISTS idx_conversations_session
        ON conversations (session_id, created_at);
    """
    try:
        with _get_conn().cursor() as cur:
            cur.execute(sql)
        logger.info("DB tables ready")
    except Exception as e:
        logger.error(f"init_db failed: {e}")
        raise


def get_profile(session_id: str) -> Optional[Dict[str, Any]]:
    """Load profile for a session. Returns None if not found."""
    try:
        with _get_conn().cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                "SELECT * FROM user_profiles WHERE session_id = %s",
                (session_id,)
            )
            row = cur.fetchone()
        if not row:
            return None
        return _row_to_profile(dict(row))
    except Exception as e:
        logger.error(f"get_profile failed: {e}")
        return None


def upsert_profile(session_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
    """Create or update a profile. Returns the saved profile."""
    sql = """
    INSERT INTO user_profiles (
        session_id, name, age, address, address_area,
        conditions, allergies, medications,
        baseline_bp, baseline_hr, music_prefs, updated_at
    ) VALUES (
        %(session_id)s, %(name)s, %(age)s, %(address)s, %(address_area)s,
        %(conditions)s, %(allergies)s, %(medications)s,
        %(baseline_bp)s, %(baseline_hr)s, %(music_prefs)s, NOW()
    )
    ON CONFLICT (session_id) DO UPDATE SET
        name         = EXCLUDED.name,
        age          = EXCLUDED.age,
        address      = EXCLUDED.address,
        address_area = EXCLUDED.address_area,
        conditions   = EXCLUDED.conditions,
        allergies    = EXCLUDED.allergies,
        medications  = EXCLUDED.medications,
        baseline_bp  = EXCLUDED.baseline_bp,
        baseline_hr  = EXCLUDED.baseline_hr,
        music_prefs  = EXCLUDED.music_prefs,
        updated_at   = NOW()
    RETURNING *;
    """
    params = {
        "session_id":   session_id,
        "name":         data.get("name"),
        "age":          data.get("age"),
        "address":      data.get("address"),
        "address_area": data.get("address_area"),
        "conditions":   data.get("conditions", []),
        "allergies":    data.get("allergies", []),
        "medications":  psycopg2.extras.Json(data.get("medications", [])),
        "baseline_bp":  data.get("baseline_bp") or data.get("baseline_vitals", {}).get("bp"),
        "baseline_hr":  data.get("baseline_hr") or data.get("baseline_vitals", {}).get("hr"),
        "music_prefs":  data.get("music_preferences") or data.get("music_prefs"),
    }
    try:
        with _get_conn().cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params)
            row = cur.fetchone()
        return _row_to_profile(dict(row))
    except Exception as e:
        logger.error(f"upsert_profile failed: {e}")
        raise


def _row_to_profile(row: Dict[str, Any]) -> Dict[str, Any]:
    """Convert a DB row to the profile dict shape agents expect."""
    return {
        "session_id":        row["session_id"],
        "name":              row.get("name") or "User",
        "age":               row.get("age") or 0,
        "address":           row.get("address") or "",
        "address_area":      row.get("address_area") or "",
        "conditions":        row.get("conditions") or [],
        "allergies":         row.get("allergies") or [],
        "medications":       row.get("medications") or [],
        "baseline_vitals": {
            "bp": row.get("baseline_bp") or "Unknown",
            "hr": row.get("baseline_hr") or "Unknown",
        },
        "music_preferences": row.get("music_prefs") or "",
    }


# ---------------------------------------------------------------------------
# Conversation history — replaces session_conversations.json
# ---------------------------------------------------------------------------

def get_history(session_id: str, limit: int = 40) -> list:
    """Return the last `limit` messages for a session as a list of dicts."""
    try:
        with _get_conn().cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                """
                SELECT role, content, agent
                FROM conversations
                WHERE session_id = %s
                ORDER BY created_at DESC
                LIMIT %s
                """,
                (session_id, limit)
            )
            rows = cur.fetchall()
        # Reverse so oldest-first (chronological order for LLM context)
        return [dict(r) for r in reversed(rows)]
    except Exception as e:
        logger.error(f"get_history failed: {e}")
        return []


def append_messages(session_id: str, messages: list):
    """
    Append a list of message dicts to the conversation history.
    Each dict must have 'role' and 'content'; 'agent' is optional.
    """
    if not messages:
        return
    try:
        with _get_conn().cursor() as cur:
            psycopg2.extras.execute_values(
                cur,
                """
                INSERT INTO conversations (session_id, role, content, agent)
                VALUES %s
                """,
                [
                    (session_id, m["role"], m["content"], m.get("agent"))
                    for m in messages
                ]
            )
        logger.debug(f"Appended {len(messages)} messages for session {session_id}")
    except Exception as e:
        logger.error(f"append_messages failed: {e}")


def clear_history(session_id: str):
    """Delete all conversation history for a session."""
    try:
        with _get_conn().cursor() as cur:
            cur.execute("DELETE FROM conversations WHERE session_id = %s", (session_id,))
        logger.info(f"Cleared history for session {session_id}")
    except Exception as e:
        logger.error(f"clear_history failed: {e}")

import sqlite3
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple, Union

# Configure logging
logger = logging.getLogger("chess_coach_db")

# Database Path Configuration
DB_DIR = Path(__file__).resolve().parent
DB_PATH = DB_DIR / "chess_coach.db"

# TTL Configuration in Days
ENGINE_CACHE_TTL_DAYS = 180
GENERAL_CACHE_TTL_DAYS = 365
PERSONALIZED_CACHE_TTL_DAYS = 30


def get_connection() -> sqlite3.Connection:
    """Returns a SQLite connection object with Row factory enabled."""
    conn = sqlite3.connect(str(DB_PATH), timeout=10.0)
    conn.row_factory = sqlite3.Row
    return conn


def create_database() -> None:
    """
    Initializes backend/chess_coach.db and creates all required tables
    if they do not already exist.
    """
    logger.info(f"Initializing SQLite database at {DB_PATH}")
    with get_connection() as conn:
        cursor = conn.cursor()
        
        # 1. Engine Cache Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS engine_cache (
                hash_key TEXT PRIMARY KEY,
                fen TEXT NOT NULL,
                depth INTEGER NOT NULL,
                multipv INTEGER NOT NULL,
                engine_version TEXT NOT NULL,
                eval_data TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                expires_at TIMESTAMP NOT NULL,
                last_used TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                hit_count INTEGER DEFAULT 0
            )
        """)

        # 2. General Explanation Cache Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS general_cache (
                hash_key TEXT PRIMARY KEY,
                fen TEXT NOT NULL,
                played_move TEXT NOT NULL,
                best_move TEXT NOT NULL,
                evaluation_difference INTEGER NOT NULL,
                difficulty TEXT NOT NULL,
                language TEXT NOT NULL DEFAULT 'en',
                response TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                expires_at TIMESTAMP NOT NULL,
                last_used TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                hit_count INTEGER DEFAULT 0
            )
        """)

        # 3. Personalized Coaching Cache Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS personalized_cache (
                hash_key TEXT PRIMARY KEY,
                general_key TEXT NOT NULL,
                player_style TEXT NOT NULL,
                learning_level TEXT NOT NULL,
                difficulty TEXT NOT NULL,
                language TEXT NOT NULL DEFAULT 'en',
                response TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                expires_at TIMESTAMP NOT NULL,
                last_used TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                hit_count INTEGER DEFAULT 0
            )
        """)

        # 4. Player Profiles Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS player_profiles (
                user_id TEXT PRIMARY KEY,
                rating INTEGER DEFAULT 1200,
                games_played INTEGER DEFAULT 0,
                learning_level TEXT DEFAULT 'Intermediate',
                difficulty TEXT DEFAULT 'intermediate',
                overall_accuracy REAL DEFAULT 0.0,
                average_accuracy REAL DEFAULT 0.0,
                average_acpl REAL DEFAULT 0.0,
                opening_accuracy REAL DEFAULT 0.0,
                middlegame_accuracy REAL DEFAULT 0.0,
                endgame_accuracy REAL DEFAULT 0.0,
                aggression_score REAL DEFAULT 0.5,
                piece_safety REAL DEFAULT 0.5,
                king_safety REAL DEFAULT 0.5,
                queen_safety REAL DEFAULT 0.5,
                opening_rating INTEGER DEFAULT 1200,
                middlegame_rating INTEGER DEFAULT 1200,
                endgame_rating INTEGER DEFAULT 1200,
                tactical_rating INTEGER DEFAULT 1200,
                strategic_rating INTEGER DEFAULT 1200,
                preferred_openings TEXT DEFAULT '[]',
                preferred_piece_trades TEXT DEFAULT '[]',
                strengths TEXT DEFAULT '[]',
                weaknesses TEXT DEFAULT '[]',
                coach_notes TEXT DEFAULT '',
                last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Add missing columns safely if upgrading existing table
        existing_cols = [info[1] for info in cursor.execute("PRAGMA table_info(player_profiles)").fetchall()]
        columns_to_add = [
            ("overall_accuracy", "REAL DEFAULT 0.0"),
            ("piece_safety", "REAL DEFAULT 0.5"),
            ("king_safety", "REAL DEFAULT 0.5"),
            ("queen_safety", "REAL DEFAULT 0.5"),
            ("opening_rating", "INTEGER DEFAULT 1200"),
            ("middlegame_rating", "INTEGER DEFAULT 1200"),
            ("endgame_rating", "INTEGER DEFAULT 1200"),
            ("tactical_rating", "INTEGER DEFAULT 1200"),
            ("strategic_rating", "INTEGER DEFAULT 1200")
        ]
        for col_name, col_def in columns_to_add:
            if col_name not in existing_cols:
                try:
                    cursor.execute(f"ALTER TABLE player_profiles ADD COLUMN {col_name} {col_def}")
                except Exception:
                    pass


        # 5. Coach Memories Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS coach_memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                memory_text TEXT NOT NULL,
                category TEXT DEFAULT 'Strength',
                memory_category TEXT DEFAULT 'Strength',
                importance_score REAL DEFAULT 0.5,
                occurrence_count INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES player_profiles (user_id) ON DELETE CASCADE
            )
        """)

        # Add missing columns safely if upgrading existing coach_memories table
        mem_cols = [info[1] for info in cursor.execute("PRAGMA table_info(coach_memories)").fetchall()]
        mem_cols_to_add = [
            ("category", "TEXT DEFAULT 'Strength'"),
            ("occurrence_count", "INTEGER DEFAULT 1"),
            ("last_updated", "TIMESTAMP DEFAULT CURRENT_TIMESTAMP")
        ]
        for col_name, col_def in mem_cols_to_add:
            if col_name not in mem_cols:
                try:
                    cursor.execute(f"ALTER TABLE coach_memories ADD COLUMN {col_name} {col_def}")
                except Exception:
                    pass

        # 6. Player DNA Traits Table (Model 1 & 2)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS player_dna_traits (
                user_id TEXT NOT NULL,
                trait_name TEXT NOT NULL,
                value REAL DEFAULT 50.0,
                confidence REAL DEFAULT 30.0,
                evidence_count INTEGER DEFAULT 0,
                trend TEXT DEFAULT 'stable',
                last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (user_id, trait_name)
            )
        """)

        # 7. Player Coaching Goals Table (Model 4)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS player_coaching_goals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                goal_text TEXT NOT NULL,
                exit_condition TEXT NOT NULL,
                status TEXT DEFAULT 'active',
                start_game_num INTEGER DEFAULT 1,
                target_window INTEGER DEFAULT 5,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                closed_at TIMESTAMP
            )
        """)

        # 8. Causal Hypotheses Table (Model 5)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS causal_hypotheses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                trait_name TEXT NOT NULL,
                hypothesis_name TEXT NOT NULL,
                confidence REAL DEFAULT 40.0,
                evidence_for INTEGER DEFAULT 0,
                evidence_against INTEGER DEFAULT 0,
                intervention TEXT DEFAULT '',
                status TEXT DEFAULT 'active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 9. Opportunity Tracking Table (Model 6)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS opportunity_tracks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                concept_name TEXT NOT NULL,
                opportunities_total INTEGER DEFAULT 0,
                opportunities_recognized INTEGER DEFAULT 0,
                game_id TEXT DEFAULT '',
                recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 10. Meta-Learning Profiles Table (Model 8)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS meta_learning_profiles (
                user_id TEXT PRIMARY KEY,
                learning_velocity REAL DEFAULT 1.0,
                preferred_teaching_mode TEXT DEFAULT 'Question',
                forgetting_curve_days INTEGER DEFAULT 14,
                frustration_tolerance TEXT DEFAULT 'medium',
                last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 11. Game History & Performance Trend Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS game_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                pgn TEXT NOT NULL,
                accuracy REAL DEFAULT 0.0,
                average_acpl REAL DEFAULT 0.0,
                move_count INTEGER DEFAULT 0,
                played_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 12. Player Skills Table (Phase 2 Skill Engine)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS player_skills (
                player_id TEXT NOT NULL,
                skill_id TEXT NOT NULL,
                confidence REAL DEFAULT 0.5,
                mastery REAL DEFAULT 0.0,
                evidence_count INTEGER DEFAULT 0,
                status TEXT DEFAULT 'NEW',
                last_evidence_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (player_id, skill_id)
            )
        """)

        # 13. Skill Evidence Log Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS skill_evidence (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                player_id TEXT NOT NULL,
                skill_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                move TEXT DEFAULT '',
                severity TEXT DEFAULT 'LOW',
                confidence REAL DEFAULT 1.0,
                evaluation_loss REAL DEFAULT 0.0,
                is_positive INTEGER DEFAULT 0,
                relevance TEXT DEFAULT 'primary',
                recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 14. Phase 14 Coaching Sessions History Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS coaching_sessions_history (
                session_id TEXT PRIMARY KEY,
                player_id TEXT NOT NULL,
                status TEXT DEFAULT 'CREATED',
                game_mode TEXT DEFAULT 'GUIDED_TRAINING',
                started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP,
                session_summary TEXT DEFAULT '{}'
            )
        """)

        # 15. Phase 14 Coaching History Events Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS coaching_history_events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                player_id TEXT NOT NULL,
                session_id TEXT NOT NULL,
                mode TEXT NOT NULL,
                event_type TEXT NOT NULL,
                skill_id TEXT DEFAULT '',
                related_entity_id TEXT DEFAULT '',
                summary TEXT DEFAULT '',
                payload TEXT NOT NULL
            )
        """)
        
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_history_player ON coaching_history_events (player_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_history_session ON coaching_history_events (session_id)")

        conn.commit()
    logger.info("Database schema verification and table creation complete.")




def execute(query: str, params: Tuple[Any, ...] = ()) -> int:
    """Executes a DML query (INSERT, UPDATE, DELETE) and returns affected row count."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        conn.commit()
        return cursor.rowcount


def query_one(query: str, params: Tuple[Any, ...] = ()) -> Optional[Dict[str, Any]]:
    """Executes a SELECT query and returns the first result as a dictionary, or None."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        row = cursor.fetchone()
        return dict(row) if row else None


def query_all(query: str, params: Tuple[Any, ...] = ()) -> List[Dict[str, Any]]:
    """Executes a SELECT query and returns all matching results as a list of dictionaries."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]


def insert(table: str, data: Dict[str, Any], overwrite: bool = True) -> bool:
    """
    Inserts a dictionary record into the specified table.
    Supports INSERT OR REPLACE if overwrite is True.
    """
    columns = list(data.keys())
    placeholders = ", ".join(["?"] * len(columns))
    cols_formatted = ", ".join(columns)
    
    cmd = "INSERT OR REPLACE" if overwrite else "INSERT OR IGNORE"
    query = f"{cmd} INTO {table} ({cols_formatted}) VALUES ({placeholders})"
    
    affected = execute(query, tuple(data.values()))
    return affected > 0


def update(table: str, data: Dict[str, Any], where_clause: str, where_params: Tuple[Any, ...] = ()) -> int:
    """Updates specified table records based on where_clause condition."""
    set_clause = ", ".join([f"{col} = ?" for col in data.keys()])
    query = f"UPDATE {table} SET {set_clause} WHERE {where_clause}"
    params = tuple(data.values()) + tuple(where_params)
    return execute(query, params)


def delete(table: str, where_clause: str, where_params: Tuple[Any, ...] = ()) -> int:
    """Deletes matching records from table based on where_clause."""
    query = f"DELETE FROM {table} WHERE {where_clause}"
    return execute(query, where_params)


def compute_ttl(days: int) -> str:
    """Computes ISO timestamp string for specified days in the future."""
    future = datetime.utcnow() + timedelta(days=days)
    return future.strftime("%Y-%m-%d %H:%M:%S")


def cleanup_expired_cache() -> Dict[str, int]:
    """
    Removes expired entries across all 3 cache tables.
    Returns dictionary with counts of deleted entries per cache level.
    """
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    
    engine_deleted = delete("engine_cache", "expires_at <= ?", (now_str,))
    general_deleted = delete("general_cache", "expires_at <= ?", (now_str,))
    personalized_deleted = delete("personalized_cache", "expires_at <= ?", (now_str,))
    
    logger.info(
        f"Cache Cleanup Complete - Engine: {engine_deleted}, General: {general_deleted}, Personal: {personalized_deleted}"
    )
    return {
        "engine_deleted": engine_deleted,
        "general_deleted": general_deleted,
        "personalized_deleted": personalized_deleted
    }


# Auto-initialize database on module import
create_database()

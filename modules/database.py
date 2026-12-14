"""
ForestWatch AI - SQLite Database Module
Manages persistent local storage for analyses and alerts using parameterized SQL.
"""

import sqlite3
import os
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional

logger = logging.getLogger("ForestWatch.Database")

DEFAULT_DB_PATH = os.environ.get("DATABASE_PATH", "forestwatch.db")


def get_db_connection(db_path: Optional[str] = None) -> sqlite3.Connection:
    """Creates and returns a connection to the SQLite database with Row factory."""
    path = db_path or DEFAULT_DB_PATH
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Optional[str] = None) -> None:
    """
    Initializes the SQLite database tables if they do not exist.
    Safe to call multiple times (idempotent).
    """
    path = db_path or DEFAULT_DB_PATH
    try:
        with get_db_connection(path) as conn:
            cursor = conn.cursor()
            
            # Analyses table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS analyses (
                    analysis_id TEXT PRIMARY KEY,
                    region_name TEXT NOT NULL,
                    date_earlier TEXT NOT NULL,
                    date_later TEXT NOT NULL,
                    comparison_period TEXT NOT NULL,
                    method TEXT NOT NULL,
                    threshold REAL NOT NULL,
                    change_percentage REAL NOT NULL,
                    affected_pixels INTEGER NOT NULL,
                    total_pixels INTEGER NOT NULL,
                    affected_area_ha REAL,
                    affected_area_sqkm REAL,
                    is_georeferenced INTEGER NOT NULL DEFAULT 0,
                    data_source TEXT NOT NULL,
                    processing_duration_sec REAL NOT NULL,
                    change_mask_path TEXT,
                    created_at TEXT NOT NULL
                )
            """)
            
            # Alerts table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS alerts (
                    alert_id TEXT PRIMARY KEY,
                    analysis_id TEXT NOT NULL,
                    region_name TEXT NOT NULL,
                    detection_date TEXT NOT NULL,
                    comparison_period TEXT NOT NULL,
                    change_percentage REAL NOT NULL,
                    affected_area_ha REAL,
                    severity TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    recommended_action TEXT NOT NULL,
                    verification_status TEXT NOT NULL DEFAULT 'PENDING',
                    illegality_score REAL,
                    legality_status TEXT DEFAULT 'UNSCREENED',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (analysis_id) REFERENCES analyses (analysis_id)
                )
            """)

            # Safe migration for existing databases lacking legality columns
            cursor.execute("PRAGMA table_info(alerts)")
            existing_cols = {row[1] for row in cursor.fetchall()}
            if "illegality_score" not in existing_cols:
                cursor.execute("ALTER TABLE alerts ADD COLUMN illegality_score REAL")
            if "legality_status" not in existing_cols:
                cursor.execute("ALTER TABLE alerts ADD COLUMN legality_status TEXT DEFAULT 'UNSCREENED'")

            # Users table for Login / Register authentication
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    full_name TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    role TEXT NOT NULL DEFAULT 'Forest Analyst',
                    password_hash TEXT NOT NULL,
                    preferred_theme TEXT DEFAULT 'Light',
                    created_at TEXT NOT NULL
                )
            """)

            # Global persistent application settings (e.g., global UI theme across all modules)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            conn.commit()
            logger.info("Database initialized successfully at %s", path)
    except sqlite3.Error as e:
        logger.error("Failed to initialize database at %s: %s", path, str(e))
        raise


def save_analysis(data: Dict[str, Any], db_path: Optional[str] = None) -> bool:
    """Inserts a new analysis record using parameterized SQL."""
    path = db_path or DEFAULT_DB_PATH
    sql = """
        INSERT OR REPLACE INTO analyses (
            analysis_id, region_name, date_earlier, date_later,
            comparison_period, method, threshold, change_percentage,
            affected_pixels, total_pixels, affected_area_ha, affected_area_sqkm,
            is_georeferenced, data_source, processing_duration_sec,
            change_mask_path, created_at
        ) VALUES (
            :analysis_id, :region_name, :date_earlier, :date_later,
            :comparison_period, :method, :threshold, :change_percentage,
            :affected_pixels, :total_pixels, :affected_area_ha, :affected_area_sqkm,
            :is_georeferenced, :data_source, :processing_duration_sec,
            :change_mask_path, :created_at
        )
    """
    try:
        if "created_at" not in data or not data["created_at"]:
            data["created_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
        with get_db_connection(path) as conn:
            cursor = conn.cursor()
            cursor.execute(sql, data)
            conn.commit()
        return True
    except sqlite3.Error as e:
        logger.error("Error saving analysis %s: %s", data.get("analysis_id"), str(e))
        return False


def get_all_analyses(limit: int = 50, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retrieves recent analyses ordered by timestamp descending."""
    path = db_path or DEFAULT_DB_PATH
    init_db(path)
    sql = "SELECT * FROM analyses ORDER BY created_at DESC LIMIT ?"
    try:
        with get_db_connection(path) as conn:
            cursor = conn.cursor()
            cursor.execute(sql, (limit,))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    except sqlite3.Error as e:
        logger.error("Error fetching analyses: %s", str(e))
        return []


def get_analysis_by_id(analysis_id: str, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Fetches a specific analysis record by ID."""
    path = db_path or DEFAULT_DB_PATH
    sql = "SELECT * FROM analyses WHERE analysis_id = ?"
    try:
        with get_db_connection(path) as conn:
            cursor = conn.cursor()
            cursor.execute(sql, (analysis_id,))
            row = cursor.fetchone()
            return dict(row) if row else None
    except sqlite3.Error as e:
        logger.error("Error fetching analysis %s: %s", analysis_id, str(e))
        return None


def save_alert(data: Dict[str, Any], db_path: Optional[str] = None) -> bool:
    """Inserts a new alert record using parameterized SQL."""
    path = db_path or DEFAULT_DB_PATH
    init_db(path)
    sql = """
        INSERT OR REPLACE INTO alerts (
            alert_id, analysis_id, region_name, detection_date,
            comparison_period, change_percentage, affected_area_ha,
            severity, reason, recommended_action, verification_status,
            illegality_score, legality_status, created_at
        ) VALUES (
            :alert_id, :analysis_id, :region_name, :detection_date,
            :comparison_period, :change_percentage, :affected_area_ha,
            :severity, :reason, :recommended_action, :verification_status,
            :illegality_score, :legality_status, :created_at
        )
    """
    try:
        payload = dict(data)
        if not payload.get("created_at"):
            payload["created_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
        if not payload.get("verification_status"):
            payload["verification_status"] = "PENDING"
        payload.setdefault("illegality_score", None)
        payload.setdefault("legality_status", "UNSCREENED")
        with get_db_connection(path) as conn:
            cursor = conn.cursor()
            cursor.execute(sql, payload)
            conn.commit()
        return True
    except sqlite3.Error as e:
        logger.error("Error saving alert %s: %s", data.get("alert_id"), str(e))
        return False


def get_all_alerts(
    severity_filter: Optional[str] = None,
    status_filter: Optional[str] = None,
    limit: int = 100,
    db_path: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Retrieves alerts with optional severity and status filters."""
    path = db_path or DEFAULT_DB_PATH
    init_db(path)
    conditions = []
    params = []
    
    if severity_filter and severity_filter.upper() != "ALL":
        conditions.append("severity = ?")
        params.append(severity_filter.upper())
    
    if status_filter and status_filter.upper() != "ALL":
        conditions.append("verification_status = ?")
        params.append(status_filter.upper())
        
    where_clause = (" WHERE " + " AND ".join(conditions)) if conditions else ""
    sql = f"SELECT * FROM alerts{where_clause} ORDER BY created_at DESC LIMIT ?"
    params.append(limit)
    
    try:
        with get_db_connection(path) as conn:
            cursor = conn.cursor()
            cursor.execute(sql, tuple(params))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    except sqlite3.Error as e:
        logger.error("Error fetching alerts: %s", str(e))
        return []


def update_alert_status(alert_id: str, new_status: str, db_path: Optional[str] = None) -> bool:
    """Updates verification status for a specific alert."""
    path = db_path or DEFAULT_DB_PATH
    sql = "UPDATE alerts SET verification_status = ? WHERE alert_id = ?"
    try:
        with get_db_connection(path) as conn:
            cursor = conn.cursor()
            cursor.execute(sql, (new_status, alert_id))
            conn.commit()
            return cursor.rowcount > 0
    except sqlite3.Error as e:
        logger.error("Error updating alert %s status: %s", alert_id, str(e))
        return False


def get_summary_stats(db_path: Optional[str] = None) -> Dict[str, Any]:
    """Calculates aggregate dashboard metrics from SQLite database."""
    path = db_path or DEFAULT_DB_PATH
    init_db(path)
    stats = {
        "total_analyses": 0,
        "total_alerts": 0,
        "active_alerts": 0,
        "total_area_analyzed_ha": 0.0,
        "total_forest_loss_ha": 0.0,
        "high_severity_count": 0,
        "medium_severity_count": 0,
        "low_severity_count": 0,
        "has_georeferenced_data": False
    }
    try:
        with get_db_connection(path) as conn:
            cursor = conn.cursor()
            
            cursor.execute("SELECT COUNT(*) FROM analyses")
            stats["total_analyses"] = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM alerts")
            stats["total_alerts"] = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM alerts WHERE verification_status IN ('PENDING', 'UNDER_REVIEW')")
            stats["active_alerts"] = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM alerts WHERE severity = 'HIGH'")
            stats["high_severity_count"] = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM alerts WHERE severity = 'MEDIUM'")
            stats["medium_severity_count"] = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM alerts WHERE severity = 'LOW'")
            stats["low_severity_count"] = cursor.fetchone()[0]
            
            cursor.execute("SELECT SUM(affected_area_ha) FROM analyses WHERE affected_area_ha IS NOT NULL")
            val = cursor.fetchone()[0]
            if val is not None:
                stats["total_forest_loss_ha"] = round(float(val), 2)
                stats["has_georeferenced_data"] = True
                
        return stats
    except sqlite3.Error as e:
        logger.error("Error calculating summary stats: %s", str(e))
        return stats


def get_app_setting(key: str, default: Optional[str] = None, db_path: Optional[str] = None) -> Optional[str]:
    """Retrieves a persisted global application setting from SQLite."""
    path = db_path or DEFAULT_DB_PATH
    try:
        init_db(path)
        with get_db_connection(path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT value FROM app_settings WHERE key = ?", (key,))
            row = cursor.fetchone()
            return row[0] if row else default
    except sqlite3.Error as e:
        logger.warning("Error reading app_setting '%s': %s", key, str(e))
        return default


def set_app_setting(key: str, value: str, db_path: Optional[str] = None) -> bool:
    """Persists a global application setting in SQLite."""
    path = db_path or DEFAULT_DB_PATH
    try:
        init_db(path)
        now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
        with get_db_connection(path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO app_settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (key, value, now_str)
            )
            conn.commit()
        return True
    except sqlite3.Error as e:
        logger.error("Error saving app_setting '%s': %s", key, str(e))
        return False


def create_user(user_data: Dict[str, Any], db_path: Optional[str] = None) -> bool:
    """Inserts a new user account into the SQLite users table."""
    path = db_path or DEFAULT_DB_PATH
    init_db(path)
    sql = """
        INSERT INTO users (
            user_id, full_name, email, role, password_hash, preferred_theme, created_at
        ) VALUES (
            :user_id, :full_name, :email, :role, :password_hash, :preferred_theme, :created_at
        )
    """
    try:
        payload = dict(user_data)
        payload["email"] = str(payload["email"]).strip().lower()
        payload.setdefault("role", "Forest Analyst")
        payload.setdefault("preferred_theme", "Light")
        if not payload.get("created_at"):
            payload["created_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
        with get_db_connection(path) as conn:
            cursor = conn.cursor()
            cursor.execute(sql, payload)
            conn.commit()
        return True
    except sqlite3.Error as e:
        logger.warning("Error creating user %s: %s", user_data.get("email"), str(e))
        return False


def get_user_by_email(email: str, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Fetches a user record by email (case-insensitive)."""
    path = db_path or DEFAULT_DB_PATH
    init_db(path)
    clean_email = str(email or "").strip().lower()
    if not clean_email:
        return None
    try:
        with get_db_connection(path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM users WHERE email = ?", (clean_email,))
            row = cursor.fetchone()
            return dict(row) if row else None
    except sqlite3.Error as e:
        logger.error("Error fetching user %s: %s", clean_email, str(e))
        return None


def update_user_theme(email: str, theme: str, db_path: Optional[str] = None) -> bool:
    """Updates the user's preferred theme in SQLite."""
    path = db_path or DEFAULT_DB_PATH
    clean_email = str(email or "").strip().lower()
    if not clean_email:
        return False
    try:
        init_db(path)
        with get_db_connection(path) as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE users SET preferred_theme = ? WHERE email = ?", (theme, clean_email))
            conn.commit()
            return cursor.rowcount > 0
    except sqlite3.Error as e:
        logger.warning("Could not update preferred_theme for %s: %s", clean_email, str(e))
        return False

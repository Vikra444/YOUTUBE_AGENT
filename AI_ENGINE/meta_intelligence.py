"""
Titan-SSG v2.3: FINAL 100 Freeze Polish.
Expansion-Aware Directives, Strategic Indexing, and Hardened Retries.
"""
import sqlite3
import os
import logging
import threading
import json
import copy
import time
from datetime import datetime
from typing import Dict, List, Optional, Tuple

# Configure Elite Logging
logger = logging.getLogger("StrategicOrchestrator")
logger.setLevel(logging.INFO)

def db_retry(max_retries=5, delay=0.2):
    """Decorator to handle SQLite database locked errors gracefully."""
    def decorator(func):
        def wrapper(*args, **kwargs):
            last_err = None
            for i in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except sqlite3.OperationalError as e:
                    if "locked" in str(e).lower():
                        time.sleep(delay * (i + 1))
                        last_err = e
                        continue
                    raise
            raise last_err
        return wrapper
    return decorator

class StrategicOrchestrator:
    def __init__(self, global_db: str = "MEMORY/titan_global_brain.db"):
        self.db_path = global_db
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self.db_lock = threading.Lock()
        self.metrics_lock = threading.Lock()
        self.ema_alpha = 0.22 
        
        # Initialize WAL and Schema
        self._init_sovereign_brain()
        
        # Performance Metrics (Thread-Safe)
        self.metrics = {
            "missions": 0, "expansions": 0, "db_fails": 0,
            "total_runtime_ms": 0
        }

    def _init_sovereign_brain(self):
        """Initializes the Empire Ledger with WAL Mode and Strategic Indexes."""
        with self.db_lock:
            try:
                with sqlite3.connect(self.db_path, timeout=10) as conn:
                    conn.execute("PRAGMA journal_mode=WAL")
                    conn.execute("PRAGMA synchronous=NORMAL")
                    cursor = conn.cursor()
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS global_trends (
                            pattern_name TEXT PRIMARY KEY,
                            ema_ctr REAL DEFAULT 0.05,
                            velocity_score REAL DEFAULT 0.1,
                            sample_count INTEGER DEFAULT 0,
                            last_updated DATETIME
                        )
                    """)
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS empire_fleet (
                            channel_id TEXT PRIMARY KEY,
                            channel_role TEXT,
                            owned_niche TEXT,
                            content_load REAL DEFAULT 0.0,
                            last_upload DATETIME
                        )
                    """)
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS niche_domination (
                            niche_name TEXT PRIMARY KEY,
                            dominating_channel TEXT,
                            saturation_level REAL DEFAULT 0.0,
                            last_market_scan DATETIME
                        )
                    """)
                    # Strategic Performance Indexes
                    cursor.execute("CREATE INDEX IF NOT EXISTS idx_fleet_load ON empire_fleet(content_load)")
                    cursor.execute("CREATE INDEX IF NOT EXISTS idx_trend_vel ON global_trends(velocity_score)")
                    cursor.execute("CREATE INDEX IF NOT EXISTS idx_niche_sat ON niche_domination(saturation_level)")
                    conn.commit()
            except sqlite3.Error as e:
                logger.error(f"[SSG] Brain Init Failure: {e}")

    @db_retry()
    def update_trend_velocity(self, pattern: str, new_ctr: float):
        with self.db_lock:
            try:
                with sqlite3.connect(self.db_path, timeout=10) as conn:
                    cursor = conn.cursor()
                    row = cursor.execute("SELECT ema_ctr FROM global_trends WHERE pattern_name = ?", (pattern,)).fetchone()
                    if row:
                        old_ema = row[0]
                        updated_ema = (new_ctr * self.ema_alpha) + (old_ema * (1 - self.ema_alpha))
                        velocity = updated_ema - old_ema
                        conn.execute("UPDATE global_trends SET ema_ctr = ?, velocity_score = ?, sample_count = sample_count + 1, last_updated = ? WHERE pattern_name = ?", 
                                     (updated_ema, velocity, datetime.now().isoformat(), pattern))
                    else:
                        conn.execute("INSERT INTO global_trends (pattern_name, ema_ctr, velocity_score, sample_count, last_updated) VALUES (?, ?, 0.1, 1, ?)", 
                                     (pattern, new_ctr, datetime.now().isoformat()))
                    conn.commit()
            except sqlite3.Error as e:
                with self.metrics_lock: self.metrics["db_fails"] += 1
                raise e

    @db_retry()
    def orchestrate_empire_mission(self) -> dict:
        start_t = time.time()
        optimal_niche = "HORROR"
        active_trend = "GENERIC"
        
        try:
            with self.db_lock:
                with sqlite3.connect(self.db_path, timeout=10) as conn:
                    cursor = conn.cursor()
                    conn.execute("UPDATE empire_fleet SET content_load = MAX(0.0, content_load - 0.05)")
                    res = cursor.execute("""
                        SELECT g.pattern_name FROM global_trends g
                        LEFT JOIN niche_domination n ON g.pattern_name = n.niche_name
                        WHERE n.saturation_level IS NULL OR n.saturation_level < 0.8
                        ORDER BY g.velocity_score DESC LIMIT 1
                    """).fetchone()
                    if res: optimal_niche, active_trend = res[0], res[0]

            assigned = self._assign_task_to_fleet(optimal_niche)
            
            directive = {
                "channel_id": assigned['id'],
                "role": assigned['role'],
                "niche": optimal_niche,
                "trend": active_trend,
                "priority": "ULTRA" if assigned['role'] == "SHOCK" else "STABLE",
                "timestamp": datetime.now().isoformat()
            }
            
            # Expansion Logic: If assigned to core node due to exhaustion, trigger expansion
            if assigned.get("is_fallback"):
                directive["action"] = "EXPAND_EMPIRE"
                with self.metrics_lock: self.metrics["expansions"] += 1
            
            self._report_pulse(directive)
            with self.metrics_lock:
                self.metrics["missions"] += 1
                self.metrics["total_runtime_ms"] += (time.time() - start_t) * 1000
            return directive
        except Exception as e:
            with self.metrics_lock: self.metrics["db_fails"] += 1
            logger.error(f"[SSG] Mission Error: {e}")
            raise e

    def _report_pulse(self, d: dict):
        p_path = "system_pulse.json"
        t_path = f"{p_path}.tmp"
        try:
            data = {}
            if os.path.exists(p_path):
                with open(p_path, "r") as f: data = json.load(f)
            data.update({"empire_mission": f"DOMINATING: {d['niche']}", "target": d['channel_id'], "mode": d['role'], "last_sync": datetime.now().strftime("%H:%M:%S")})
            with open(t_path, "w") as f: json.dump(data, f, indent=4)
            os.replace(t_path, p_path)
        except OSError as e:
            logger.warning(f"[SSG] Pulse Telemetry Sync Failed: {e}")

    @db_retry()
    def _assign_task_to_fleet(self, niche: str) -> dict:
        with self.db_lock:
            try:
                with sqlite3.connect(self.db_path, timeout=10) as conn:
                    cursor = conn.cursor()
                    # Assign to least loaded channel in niche
                    res = cursor.execute("""
                        SELECT channel_id, channel_role FROM empire_fleet 
                        WHERE (owned_niche = ? OR owned_niche IS NULL) AND content_load < 0.9 
                        ORDER BY content_load ASC LIMIT 1
                    """, (niche,)).fetchone()
                    if res:
                        conn.execute("UPDATE empire_fleet SET content_load = content_load + 0.15 WHERE channel_id = ?", (res[0],))
                        conn.commit()
                        return {"id": res[0], "role": res[1], "is_fallback": False}
            except sqlite3.Error as e: 
                raise e
        # Fallback to Master Core but flag for expansion
        return {"id": "CORE_NODE_MASTER", "role": "EXPERIMENTAL", "is_fallback": True}

    @db_retry()
    def register_channel(self, c_id: str, role: str, niche: str):
        with self.db_lock:
            try:
                with sqlite3.connect(self.db_path, timeout=10) as conn:
                    conn.execute("INSERT OR REPLACE INTO empire_fleet (channel_id, channel_role, owned_niche, content_load, last_upload) VALUES (?, ?, ?, 0.0, ?)", (c_id, role, niche, datetime.now().isoformat()))
                    conn.commit()
            except sqlite3.Error as e:
                logger.error(f"[SSG] Registration Fail: {e}")
                raise e

    def get_metrics(self) -> Dict:
        with self.metrics_lock:
            m = copy.deepcopy(self.metrics)
            m["avg_runtime_ms"] = round(m["total_runtime_ms"] / max(1, m["missions"]), 2)
            return m

# Thread-Safe Lazy Singleton Accessor
_ssg_instance = None
_ssg_lock = threading.Lock()

def get_titan_ssg():
    global _ssg_instance
    with _ssg_lock:
        if _ssg_instance is None:
            _ssg_instance = StrategicOrchestrator()
    return _ssg_instance

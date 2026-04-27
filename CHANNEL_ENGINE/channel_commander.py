"""
V10.1 TITAN SUPREME HOTFIX
Hardened Concurrency, Anti-Lock Database, and Mission Cooldown Protection.
"""
import os
import json
import logging
import threading
import time
import sqlite3
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from concurrent.futures import ThreadPoolExecutor

# Titan Director Imports (Lazy)
def get_production_director(ch_id, logger):
    from CHANNEL_ENGINE.production_director import get_production_director as gpd
    return gpd(logger, ch_id)

def get_resource_director(logger):
    from CHANNEL_ENGINE.resource_director import ResourceDirector
    return ResourceDirector(logger)

class ChannelCommander:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(ChannelCommander, cls).__new__(cls)
            return cls._instance

    def __init__(self):
        if hasattr(self, '_initialized') and self._initialized:
            return
            
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.logger = self._setup_sovereign_logger()
        self.vault_p = os.path.join(self.base_dir, "MEMORY", "empire_vault.db")
        self.config_p = os.path.join(self.base_dir, "CHANNEL_ENGINE", "channel_config.json")
        
        # Concurrency & Registry
        self.executor = ThreadPoolExecutor(max_workers=5)
        self.mission_lock = threading.Lock()
        self.active_missions: Dict[str, Dict] = {}
        self.cooldowns: Dict[str, datetime] = {}
        
        self._init_empire_vault()
        self._initialized = True

    def _setup_sovereign_logger(self):
        logger = logging.getLogger("TITAN_SUPREME_CORE")
        if not logger.handlers:
            logger.setLevel(logging.INFO)
            os.makedirs(os.path.join(self.base_dir, "MEMORY"), exist_ok=True)
            handler = logging.FileHandler(os.path.join(self.base_dir, "MEMORY", "empire_commander.log"))
            handler.setFormatter(logging.Formatter('%(asctime)s | %(levelname)s | %(message)s'))
            logger.addHandler(handler)
        return logger

    def _init_empire_vault(self):
        """SQLite Empire Vault: Tracks missions with hardening."""
        try:
            with sqlite3.connect(self.vault_p, timeout=30) as conn:
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS missions (
                        mission_id TEXT PRIMARY KEY,
                        channel_id TEXT,
                        type TEXT,
                        priority INTEGER,
                        status TEXT,
                        start_ts TEXT,
                        end_ts TEXT,
                        duration REAL,
                        result TEXT
                    )
                """)
        except sqlite3.Error as e:
            self.logger.error(f"[SUPREME] Vault init error: {e}")

    def launch_coordinated_mission(self, channel_id: str, mission_type: str = "PRODUCTION", priority: int = 5) -> bool:
        """Sovereign Mission Dispatch with Cooldown Protection."""
        
        # 1. Cooldown Guard
        with self.mission_lock:
            if channel_id in self.cooldowns and datetime.now() < self.cooldowns[channel_id]:
                self.logger.warning(f"[SUPREME] Mission REJECTED for {channel_id}. Cooldown active.")
                return False
            
            if any(m['channel_id'] == channel_id for m in self.active_missions.values()):
                self.logger.warning(f"[SUPREME] Mission REJECTED. {channel_id} already has an active mission.")
                return False

        mission_id = f"msn_{uuid.uuid4().hex[:8]}"
        
        # 2. Resource Pre-flight
        res = get_resource_director(self.logger)
        readiness = res.get_readiness_report()
        
        if readiness['status'] == "CRITICAL":
            self.logger.warning(f"[SUPREME] Mission {mission_id} ABORTED. Resource Critical.")
            return False

        # 3. Thread-Safe Registry & Submission
        with self.mission_lock:
            self.active_missions[mission_id] = {"channel_id": channel_id, "start": datetime.now()}
            
        self.executor.submit(self._execute_mission_logic, mission_id, channel_id, mission_type, priority)
        return True

    def _execute_mission_logic(self, m_id: str, ch_id: str, m_type: str, prio: int):
        """Mission Execution Core with Duration Metrics."""
        self._record_mission(m_id, ch_id, m_type, prio, "RUNNING")
        start_time = time.time()
        
        try:
            if m_type == "PRODUCTION":
                pd = get_production_director(ch_id, self.logger)
                success = pd.execute_autonomous_production()
                status = "COMPLETED" if success else "FAILED"
            else:
                status = "UNSUPPORTED"
            
            duration = time.time() - start_time
            self._record_mission(m_id, ch_id, m_type, prio, status, end_ts=datetime.now(), duration=duration)
            
        except Exception as e:
            self.logger.error(f"[SUPREME] MISSION COLLAPSE {m_id}: {e}")
            self._record_mission(m_id, ch_id, m_type, prio, "CRASHED", end_ts=datetime.now())
        
        finally:
            with self.mission_lock:
                self.active_missions.pop(m_id, None)
                self.cooldowns[ch_id] = datetime.now() + timedelta(minutes=5) # 5m Safety Cooldown

    def _record_mission(self, m_id: str, ch_id: str, m_type: str, prio: int, status: str, end_ts: datetime = None, duration: float = 0.0):
        try:
            with sqlite3.connect(self.vault_p, timeout=30) as conn:
                if status == "RUNNING":
                    conn.execute("INSERT INTO missions (mission_id, channel_id, type, priority, status, start_ts) VALUES (?,?,?,?,?,?)",
                                 (m_id, ch_id, m_type, prio, status, datetime.now().isoformat()))
                else:
                    conn.execute("UPDATE missions SET status=?, end_ts=?, duration=? WHERE mission_id=?", 
                                 (status, end_ts.isoformat() if end_ts else None, duration, m_id))
        except sqlite3.Error as e:
            self.logger.error(f"[SUPREME] Vault record error: {e}")

    def shutdown(self):
        """Graceful shutdown of the commander pool."""
        self.logger.info("[SUPREME] Initiating Commander Pool Shutdown...")
        self.executor.shutdown(wait=True)

def get_supreme_commander() -> ChannelCommander:
    return ChannelCommander()

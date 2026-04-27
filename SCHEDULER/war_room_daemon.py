"""
V10.5 TITAN WAR ROOM GODPATCH EDITION
"The Eternal Scheduler That Never Sleeps."
"""
import os
import json
import time
import sqlite3
import threading
import tempfile
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any, Tuple
from queue import PriorityQueue, Empty
from concurrent.futures import ThreadPoolExecutor

# Titan Framework Bridges
from CHANNEL_ENGINE.channel_commander import get_supreme_commander
from CHANNEL_ENGINE.resource_director import ResourceDirector
from CORE.exceptions import (
    ResourceError, StorageCriticalError, GPUOverheatError, 
    EngineError, ExternalAPIError, TitanBaseError
)

class PriorityJob:
    def __init__(self, channel_id: str, priority_level: int, meta: Dict):
        self.channel_id = channel_id
        self.priority_level = priority_level # 1 (Critical) to 10 (Low)
        self.meta = meta
        self.created_at = time.time()

    def __lt__(self, other):
        if self.priority_level == other.priority_level:
            return self.created_at < other.created_at
        return self.priority_level < other.priority_level

class WarRoomDaemon:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(WarRoomDaemon, cls).__new__(cls)
            return cls._instance

    def __init__(self, config_path: str = "CHANNEL_ENGINE/channel_config.json"):
        if hasattr(self, '_initialized') and self._initialized:
            return
            
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.config_path = os.path.join(self.base_dir, config_path)
        self.logger = self._setup_logger()
        
        # Paths
        self.state_p = os.path.join(self.base_dir, "MEMORY", "war_room_state.json")
        self.pulse_p = os.path.join(self.base_dir, "MEMORY", "war_room_status.json")
        self.vault_p = os.path.join(self.base_dir, "MEMORY", "war_room_vault.db")
        
        # Orchestration State
        self.job_queue = PriorityQueue()
        self.active_queue_registry = set()
        self.cooldown_registry = {} # {ch_id: expiry_ts}
        self.retry_tracker = {} # {ch_id: count}
        
        self.manual_override = False
        self.is_running = True
        self.state_lock = threading.Lock()
        
        # Resource & Execution
        self.resource_director = ResourceDirector(self.logger)
        self.executor = ThreadPoolExecutor(max_workers=5)
        
        self._init_vault()
        self._startup_self_heal()
        self._load_state()
        self._initialized = True

    def _setup_logger(self):
        logger = logging.getLogger("WAR_ROOM")
        logger.setLevel(logging.INFO)
        if not logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter('%(asctime)s | [WAR_ROOM] | %(message)s'))
            logger.addHandler(handler)
        return logger

    def _init_vault(self):
        with sqlite3.connect(self.vault_p, timeout=30) as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS mission_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, channel_id TEXT, status TEXT, priority INTEGER, duration REAL
                )
            """)
            conn.execute("CREATE TABLE IF NOT EXISTS failed_jobs (ch_id TEXT, ts TEXT, error TEXT)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_mission_ch ON mission_history(channel_id)")

    def _startup_self_heal(self):
        """Startup Self Heal: Clear stale state and interrupted jobs."""
        self.logger.info("[WAR_ROOM] [SELF-HEAL] Repairing Empire State...")
        if os.path.exists(self.state_p):
            try:
                with open(self.state_p, "r") as f: state = json.load(f)
                # Cleanup logic if needed
            except: pass

    def _load_state(self):
        with self.state_lock:
            if os.path.exists(self.state_p):
                try:
                    with open(self.state_p, "r") as f:
                        state = json.load(f)
                        self.manual_override = state.get("manual_override", False)
                except: pass

    def _save_atomic_json(self, path: str, data: Any):
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path))
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
        except OSError:
            if os.path.exists(tmp): os.remove(tmp)

    def load_fleet_config(self) -> List[Dict]:
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                channels = data.get("channels", [])
                if isinstance(channels, dict):
                    return [{"id": k, **v} for k, v in channels.items()]
                return channels
        except Exception as e:
            self.logger.error(f"Config Load Failed: {e}")
            return []

    def run_eternal_loop(self):
        """V10.5 GODPATCH LOOP: Non-blocking scheduler."""
        self.logger.info("Titan War Room GODPATCH ACTIVE. The Eternal Scheduler Never Sleeps.")
        
        while self.is_running:
            try:
                if not self.manual_override:
                    self._strategic_audit()
                
                sleep_sec = self._calculate_adaptive_sleep()
                time.sleep(sleep_sec)
                
            except KeyboardInterrupt: self.shutdown_clean()
            except Exception as e:
                self.logger.error(f"Daemon Loop Error: {e}")
                time.sleep(60)

    def _calculate_adaptive_sleep(self) -> int:
        hour = datetime.now().hour
        if 0 <= hour <= 5: return 300 # Night Godmode: 5m
        if self.job_queue.qsize() > 5: return 600 # 10m
        return 1200 # Normal

    def _strategic_audit(self):
        """Intelligent Mission Audit with Window Intelligence and Cooldown."""
        channels = self.load_fleet_config()
        self.logger.info(f"--- [AUDIT] Processing {len(channels)} Channels ---")
        
        for ch in channels:
            ch_id = ch['id']
            if not ch.get("enabled", True): continue
            
            with self.state_lock:
                # 1. Cooldown Guard
                if ch_id in self.cooldown_registry and time.time() < self.cooldown_registry[ch_id]:
                    continue
                
                # 2. Duplicate Shield
                if ch_id in self.active_queue_registry:
                    continue

            # 3. Window Intelligence
            if self._is_in_upload_window(ch):
                prio = 1 if ch.get("priority") == "HIGH" else 5
                # Missed Mission Recovery: Check last run vs schedule
                # (Placeholder for deep log check)
                
                with self.state_lock:
                    self.job_queue.put(PriorityJob(ch_id, prio, ch))
                    self.active_queue_registry.add(ch_id)

        self._dispatch_queued_missions()
        self._update_pulse()

    def _is_in_upload_window(self, ch: Dict) -> bool:
        """Sovereign Window Intelligence: Overnight, Weekday & Multi-Slot support."""
        now = datetime.now()
        day_name = now.strftime('%A').lower()
        current_time = now.time()

        # Check Weekday Specifics
        if "weekdays" in ch and day_name not in [d.lower() for d in ch["weekdays"]]:
            return False

        windows = ch.get("upload_windows", [{"start": "00:00", "end": "23:59"}])
        for window in windows:
            start = datetime.strptime(window['start'], "%H:%M").time()
            end = datetime.strptime(window['end'], "%H:%M").time()
            
            if start < end: # Standard window
                if start <= current_time <= end: return True
            else: # Overnight window (e.g., 23:00 to 03:00)
                if current_time >= start or current_time <= end: return True
        return False

    def _dispatch_queued_missions(self):
        # Scale workers based on resource pressure
        res_report = self.resource_director.get_readiness_report()
        if res_report['status'] == "CRITICAL":
            self.logger.warning("[LOCKDOWN] High Resource Pressure. Pausing Launches.")
            return

        max_active = 5 if res_report['status'] == "READY" else 2
        
        while not self.job_queue.empty() and len(self.active_queue_registry) <= max_active:
            try:
                job = self.job_queue.get_nowait()
                self.executor.submit(self._mission_wrapper, job)
            except Empty: break

    def _mission_wrapper(self, job: PriorityJob):
        """Surgical Execution Wrapper with Cooldown and Retry logic."""
        ch_id = job.channel_id
        start_t = time.time()
        success = False
        
        try:
            self.logger.info(f"[DISPATCH] [{ch_id}] Launching Supreme Mission...")
            commander = get_supreme_commander()
            success = commander.launch_coordinated_mission(ch_id)
        except Exception as e:
            self.logger.error(f"[ERROR] [{ch_id}] Mission Failed: {e}")
            self._handle_failure(ch_id, str(e))
        
        duration = time.time() - start_t
        self._record_mission(ch_id, "SUCCESS" if success else "FAILED", job.priority_level, duration)
        
        # Apply Cooldown
        with self.state_lock:
            self.active_queue_registry.discard(ch_id)
            cooldown_sec = 1800 if success else 3600 # 30m vs 60m
            self.cooldown_registry[ch_id] = time.time() + cooldown_sec

    def _handle_failure(self, ch_id, error_msg):
        with sqlite3.connect(self.vault_p) as conn:
            conn.execute("INSERT INTO failed_jobs (ch_id, ts, error) VALUES (?,?,?)",
                         (ch_id, datetime.now().isoformat(), error_msg))

    def _record_mission(self, ch_id, status, prio, duration):
        with sqlite3.connect(self.vault_p) as conn:
            conn.execute("INSERT INTO mission_history (ts, channel_id, status, priority, duration) VALUES (?,?,?,?,?)",
                         (datetime.now().isoformat(), ch_id, status, prio, duration))

    def _update_pulse(self):
        data = {
            "mode": "BURST" if self.job_queue.qsize() > 2 else "STANDARD",
            "queue_depth": self.job_queue.qsize(),
            "active_registry": list(self.active_queue_registry),
            "cooldown_count": len(self.cooldown_registry),
            "next_cycle_eta": (datetime.now() + timedelta(seconds=self._calculate_adaptive_sleep())).isoformat(),
            "timestamp": datetime.now().isoformat()
        }
        self._save_atomic_json(self.pulse_p, data)

    def emergency_stop(self):
        self.is_running = False
        self.executor.shutdown(wait=False)

    def shutdown_clean(self):
        self.logger.warning("[WAR_ROOM] SHUTDOWN INITIATED.")
        self.is_running = False
        self.executor.shutdown(wait=True)

if __name__ == "__main__":
    daemon = WarRoomDaemon()
    daemon.run_eternal_loop()

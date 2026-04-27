"""
V8 TITAN TASK SCHEDULER: GODCORE EDITION
"Precision Timing Defeats Chaos."
Fully Integrated with War Room V10.5 Ecosystem.
"""
import os
import json
import time
import sqlite3
import random
import tempfile
import logging
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any

class TitanTaskScheduler:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(TitanTaskScheduler, cls).__new__(cls)
            return cls._instance

    def __init__(self):
        if hasattr(self, '_initialized') and self._initialized:
            return
            
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.logger = self._setup_logger()
        
        # Paths
        self.mem_dir = os.path.join(self.base_dir, "MEMORY", "scheduler")
        self.vault_p = os.path.join(self.base_dir, "MEMORY", "scheduler_vault.db")
        self.pulse_p = os.path.join(self.base_dir, "MEMORY", "scheduler_pulse.json")
        
        os.makedirs(self.mem_dir, exist_ok=True)
        self._init_vault()
        self._initialized = True

    def _setup_logger(self):
        logger = logging.getLogger("TITAN_SCHEDULER")
        logger.setLevel(logging.INFO)
        if not logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter('%(asctime)s | [SCHEDULER] | %(message)s'))
            logger.addHandler(handler)
        return logger

    def _init_vault(self):
        with sqlite3.connect(self.vault_p, timeout=30) as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS scheduled_jobs (
                    id INTEGER PRIMARY KEY, channel_id TEXT, slot_ts TEXT, type TEXT, priority TEXT
                )
            """)
            conn.execute("CREATE TABLE IF NOT EXISTS fatigue_events (ch_id TEXT, ts TEXT, score REAL)")

    def _load_channel_memory(self, ch_id: str) -> Dict:
        path = os.path.join(self.mem_dir, f"{ch_id}.json")
        if os.path.exists(path):
            try:
                with open(path, "r") as f: return json.load(f)
            except: pass
        return {"last_long_date": None, "shorts_count": 0, "fatigue_score": 0}

    def _save_channel_memory(self, ch_id: str, data: Dict):
        path = os.path.join(self.mem_dir, f"{ch_id}.json")
        self._save_atomic_json(path, data)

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

    def schedule_mission(self, channel_id: str, video_type: str = "LONG", priority: str = "NORMAL") -> Tuple[Optional[str], str]:
        """Backward Compatible Entry: Returns (formatted_date, status)"""
        with self._lock:
            try:
                self.logger.info(f"[SCHEDULER] Calculating {video_type} slot for {channel_id} (Prio: {priority})")
                
                # 1. Load History & Fatigue
                mem = self._load_channel_memory(channel_id)
                fatigue = self._calculate_fatigue(channel_id, mem)
                
                if fatigue > 85 and priority != "CRITICAL":
                    return None, "FATIGUE_THROTTLED"

                # 2. Strategic Slot Generation
                target_dt = self._get_strategic_slot(video_type, mem)
                
                # 3. Priority Offset
                target_dt = self._apply_priority_logic(target_dt, priority)
                
                # 4. Humanized Randomization
                target_dt = self._apply_randomization(target_dt, video_type)

                # 5. Final Guard: Past Prevention
                if target_dt < datetime.now():
                    target_dt = datetime.now() + timedelta(minutes=15)

                # 6. Record & Persist
                formatted_date = target_dt.strftime("%Y-%m-%d %H:%M")
                self._record_slot(channel_id, formatted_date, video_type, priority)
                self._update_pulse()
                
                return formatted_date, "SUCCESS"
                
            except Exception as e:
                self.logger.error(f"Scheduling Failed: {e}")
                return None, f"ERROR: {e}"

    def _get_strategic_slot(self, video_type: str, mem: Dict) -> datetime:
        now = datetime.now()
        
        if video_type == "LONG":
            # Wed (2) & Sat (5) at 19:00
            target_days = [2, 5]
            current_day = now.weekday()
            
            # Find next valid Wed/Sat
            days_ahead = 0
            while True:
                candidate_day = (current_day + days_ahead) % 7
                if candidate_day in target_days:
                    candidate_dt = now.replace(hour=19, minute=0, second=0, microsecond=0) + timedelta(days=days_ahead)
                    if candidate_dt > now:
                        return candidate_dt
                days_ahead += 1
        else:
            # SHORTS at 15:55
            # Usually follows a LONG, or daily
            target_dt = now.replace(hour=15, minute=55, second=0, microsecond=0)
            if target_dt <= now:
                target_dt += timedelta(days=1)
            return target_dt

    def _calculate_fatigue(self, ch_id: str, mem: Dict) -> float:
        # Simplified Fatigue logic: uploads in last 24h
        # Real logic would check DB history
        return mem.get("fatigue_score", 0)

    def _apply_priority_logic(self, dt: datetime, priority: str) -> datetime:
        if priority == "HIGH": return dt - timedelta(hours=1)
        if priority == "LOW": return dt + timedelta(hours=2)
        return dt

    def _apply_randomization(self, dt: datetime, v_type: str) -> datetime:
        if v_type == "LONG":
            drift = random.randint(-2, 2)
        else:
            drift = random.randint(-7, 7)
        return dt + timedelta(minutes=drift)

    def _record_slot(self, ch_id, ts, v_type, prio):
        with sqlite3.connect(self.vault_p, timeout=30) as conn:
            conn.execute("INSERT INTO scheduled_jobs (channel_id, slot_ts, type, priority) VALUES (?,?,?,?)",
                         (ch_id, ts, v_type, prio))

    def _update_pulse(self):
        data = {
            "total_scheduled_today": 0, # Placeholder
            "timestamp": datetime.now().isoformat()
        }
        self._save_atomic_json(self.pulse_p, data)

    # --- MICRO TASK SUPPORT ---
    def schedule_render_task(self, ch_id): return datetime.now() + timedelta(minutes=1)
    def schedule_upload_task(self, ch_id, base_dt): return base_dt - timedelta(minutes=30)
    def schedule_comment_task(self, ch_id, base_dt): return base_dt + timedelta(minutes=5)

# Global Instance for Backward Compatibility
titan_scheduler = TitanTaskScheduler()

# For old code calling titan_scheduler_v5
titan_scheduler_v5 = titan_scheduler

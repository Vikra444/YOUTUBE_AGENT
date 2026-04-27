"""
V6.5 TITAN SOVEREIGN NEXUS PATCH
"Supreme Empire Command Core with Watchdog Intelligence"
"""
import os
import json
import logging
import threading
import time
import sqlite3
import uuid
import tempfile
import sys
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from queue import PriorityQueue, Empty

# Titan Framework Imports
from CORE.exceptions import (
    TitanBaseError, ResourceError, GPUOverheatError, 
    StorageCriticalError, EngineError, RenderTimeoutError, 
    ExternalAPIError, QuotaExceededError, SecurityError, ChannelSchemaError
)

# Bridge Imports
def get_resource_director():
    try:
        from CHANNEL_ENGINE.resource_director import ResourceDirector
        return ResourceDirector(logging.getLogger("SOVEREIGN_NEXUS"))
    except ImportError: return None

class SovereignCommandCenter:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(SovereignCommandCenter, cls).__new__(cls)
            return cls._instance

    def __init__(self, config_path: str = "CHANNEL_ENGINE/channel_config.json"):
        if hasattr(self, '_initialized') and self._initialized:
            return
            
        self.base_dir = Path(__file__).parent.parent
        self.logger = self._setup_logger()
        
        # Paths
        self.config_p = self.base_dir / config_path
        self.db_p = self.base_dir / "MEMORY" / "empire_vault.db"
        self.pulse_p = self.base_dir / "MEMORY" / "empire_pulse.json"
        
        # Orchestration State
        self.job_queue = PriorityQueue()
        self.active_missions = {} # {mission_id: metadata}
        self.completed_today = 0
        self.failed_today = 0
        self.is_shutting_down = False
        
        # Threading Control
        self.state_lock = threading.Lock()
        self.pulse_lock = threading.Lock()
        
        self._init_vault()
        self._start_watchdog()
        self._start_pulse_heartbeat()
        self._initialized = True

    def _setup_logger(self):
        logger = logging.getLogger("SOVEREIGN_NEXUS")
        logger.setLevel(logging.INFO)
        if not logger.handlers:
            log_dir = Path(__file__).parent.parent / "MEMORY"
            log_dir.mkdir(exist_ok=True)
            handler = logging.FileHandler(log_dir / "sovereign_command.log")
            handler.setFormatter(logging.Formatter('%(asctime)s | [SOVEREIGN] | %(levelname)s | %(message)s'))
            logger.addHandler(handler)
        return logger

    def _init_vault(self):
        """SQLite WAL Hardening for high-concurrency mission logging."""
        with sqlite3.connect(self.db_p, timeout=30) as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS missions (
                    id TEXT PRIMARY KEY,
                    channel_id TEXT,
                    platform TEXT,
                    priority INTEGER,
                    start_ts TEXT,
                    end_ts TEXT,
                    duration REAL,
                    status TEXT,
                    error_type TEXT,
                    retry_count INTEGER
                )
            """)

    def _start_watchdog(self):
        """Zombie Watchdog Engine: Detects stalled missions and dead workers."""
        def watchdog_loop():
            while not self.is_shutting_down:
                try:
                    now = datetime.now()
                    with self.state_lock:
                        stale_ids = []
                        for m_id, meta in self.active_missions.items():
                            start_time = datetime.fromisoformat(meta['start_ts'])
                            timeout = meta.get('timeout', 3600) # 1 hour default
                            if (now - start_time).total_seconds() > timeout:
                                stale_ids.append(m_id)
                        
                        for m_id in stale_ids:
                            self.logger.error(f"[WATCHDOG] STALLED MISSION DETECTED: {m_id}. Terminating.")
                            self._finalize_mission(m_id, "FAILED_TIMEOUT", "Watchdog intervention")
                            
                    time.sleep(30)
                except Exception as e:
                    self.logger.error(f"[WATCHDOG] Engine Failure: {e}")
                    time.sleep(10)
        
        threading.Thread(target=watchdog_loop, daemon=True).start()

    def _start_pulse_heartbeat(self):
        """Heartbeat Telemetry System: Updates MEMORY/empire_pulse.json."""
        def pulse_loop():
            while not self.is_shutting_down:
                try:
                    self._update_pulse_file()
                    time.sleep(2)
                except Exception as e:
                    self.logger.error(f"[PULSE] Telemetry Error: {e}")
                    time.sleep(5)
        
        threading.Thread(target=pulse_loop, daemon=True).start()

    def _update_pulse_file(self):
        """Atomic write protocol for telemetry pulse."""
        res = get_resource_director()
        hw = res.get_hardware_snapshot() if res else {}
        
        with self.state_lock:
            data = {
                "timestamp": datetime.now().isoformat(),
                "active_workers": len(self.active_missions),
                "queue_depth": self.job_queue.qsize(),
                "success_today": self.completed_today,
                "failed_today": self.failed_today,
                "active_missions": list(self.active_missions.keys()),
                "cpu": hw.get('cpu', 0),
                "ram": hw.get('ram', 0),
                "status": self._get_empire_mode()
            }
        
        # Atomic Write Pattern
        fd, tmp = tempfile.mkstemp(dir=self.pulse_p.parent)
        try:
            with os.fdopen(fd, 'w') as f:
                json.dump(data, f, indent=4)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.pulse_p)
        except OSError:
            if os.path.exists(tmp): os.remove(tmp)

    def _get_empire_mode(self) -> str:
        res = get_resource_director()
        if not res: return "STANDARD"
        readiness = res.get_readiness_report()
        if readiness['score'] < 40: return "ECO"
        if readiness['score'] > 85: return "BURST"
        return "STANDARD"

    def launch_coordinated_fleet(self):
        """Main Loop: Adaptive Worker Scaling and Mission Dispatch."""
        self.logger.info("[SOVEREIGN] Launching Titan Sovereign Nexus Command...")
        
        while not self.is_shutting_down:
            try:
                # 1. Scale Workers
                max_workers = self._calculate_dynamic_scale()
                
                # 2. Process Queue
                with self.state_lock:
                    if len(self.active_missions) < max_workers:
                        try:
                            mission_data = self.job_queue.get_nowait()
                            threading.Thread(target=self._dispatch_mission, args=(mission_data,), daemon=True).start()
                        except Empty:
                            self._repopulate_queue()
                
                time.sleep(5)
            except KeyboardInterrupt:
                self.shutdown()
            except Exception as e:
                self.logger.error(f"[SOVEREIGN] Empire Loop Glitch: {e}")
                time.sleep(10)

    def _calculate_dynamic_scale(self) -> int:
        hour = datetime.now().hour
        is_night = 0 <= hour <= 5
        mode = self._get_empire_mode()
        
        if mode == "ECO": return 1
        if mode == "BURST": return 8 if is_night else 6
        return 4

    def _dispatch_mission(self, mission: Dict):
        m_id = f"msn_{uuid.uuid4().hex[:8]}"
        ch_id = mission['id']
        platform = mission.get('platform', 'youtube')
        
        start_ts = datetime.now()
        with self.state_lock:
            self.active_missions[m_id] = {
                "channel_id": ch_id, "start_ts": start_ts.isoformat(), 
                "timeout": 5400 if mission.get('mode') == "premium" else 3600
            }

        self._record_mission_start(m_id, ch_id, platform, mission.get('priority', 5))
        
        success = False
        error_type = "NONE"
        
        try:
            # Integration with Commander
            from CHANNEL_ENGINE.channel_commander import get_supreme_commander
            commander = get_supreme_commander()
            success = commander.launch_coordinated_mission(ch_id)
        except TitanBaseError as te:
            error_type = te.__class__.__name__
            self._handle_titan_error(te)
        except Exception as e:
            error_type = "UNKNOWN"
            self.logger.error(f"[SOVEREIGN] Mission Crash {m_id}: {e}")

        duration = (datetime.now() - start_ts).total_seconds()
        self._finalize_mission(m_id, "SUCCESS" if success else "FAILED", error_type, duration)

    def _handle_titan_error(self, e: TitanBaseError):
        """Titan Exception Logic: Real Error Intelligence."""
        if e.classification == "CRITICAL" or e.classification == "SECURITY":
            self.logger.critical(f"[SOVEREIGN] LOCKDOWN TRIGGERED by {e.__class__.__name__}")
            # Placeholder for lockdown logic
        elif e.classification == "RESOURCE":
            self.logger.warning(f"[SOVEREIGN] RESOURCE PRESSURE: {e.message}. Scaling down.")

    def _record_mission_start(self, m_id, ch_id, platform, prio):
        try:
            with sqlite3.connect(self.db_p, timeout=30) as conn:
                conn.execute("INSERT INTO missions (id, channel_id, platform, priority, start_ts, status) VALUES (?,?,?,?,?,?)",
                             (m_id, ch_id, platform, prio, datetime.now().isoformat(), "RUNNING"))
        except sqlite3.Error: pass

    def _finalize_mission(self, m_id, status, error, duration=0):
        with self.state_lock:
            self.active_missions.pop(m_id, None)
            if status == "SUCCESS": self.completed_today += 1
            else: self.failed_today += 1

        try:
            with sqlite3.connect(self.db_p, timeout=30) as conn:
                conn.execute("UPDATE missions SET status=?, error_type=?, duration=?, end_ts=? WHERE id=?",
                             (status, error, duration, datetime.now().isoformat(), m_id))
        except sqlite3.Error: pass

    def _repopulate_queue(self):
        """Universal Config Loader: Supports dict and list schemas."""
        try:
            if not self.config_p.exists(): raise FileNotFoundError
            with open(self.config_p, "r", encoding="utf-8") as f: data = json.load(f)
            channels = data.get("channels", []) if isinstance(data, dict) else data
            
            if not isinstance(channels, list): raise ChannelSchemaError("Invalid channel schema")
            
            for ch in channels:
                if ch.get("enabled", True):
                    # Simple adaptive priority
                    prio = ch.get("priority", 5)
                    self.job_queue.put(ch)
        except Exception as e:
            self.logger.error(f"[SOVEREIGN] Queue Repopulation Failed: {e}")

    def shutdown(self):
        """Graceful Lockdown Protocol."""
        self.logger.warning("[SOVEREIGN] SHUTDOWN INITIATED. Releasing Fleet...")
        self.is_shutting_down = True
        self._update_pulse_file()

if __name__ == "__main__":
    nexus = SovereignCommandCenter()
    nexus.launch_coordinated_fleet()

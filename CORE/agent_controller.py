"""
V5 TITAN TURBO CONTROLLER: ASCENSION EDITION
Industrial-Grade Autonomous Empire Orchestrator with Dynamic Concurrency & Self-Healing.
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
from typing import Dict, List, Optional, Any, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed

# Titan Architecture Bridges
def get_commander():
    try:
        from CHANNEL_ENGINE.channel_commander import get_supreme_commander
        return get_supreme_commander()
    except ImportError: return None

def get_resource_director():
    try:
        from CHANNEL_ENGINE.resource_director import ResourceDirector
        return ResourceDirector(logging.getLogger("TITAN_TURBO"))
    except ImportError: return None

class AgentController:
    _instance = None
    _singleton_lock = threading.Lock()

    def __new__(cls):
        with cls._singleton_lock:
            if cls._instance is None:
                cls._instance = super(AgentController, cls).__new__(cls)
            return cls._instance

    def __init__(self):
        if hasattr(self, '_initialized') and self._initialized:
            return
            
        self.base_dir = Path(__file__).parent.parent
        self.logger = self._setup_logger()
        
        # Paths
        self.config_p = self.base_dir / "CHANNEL_ENGINE" / "channel_config.json"
        self.live_p = self.base_dir / "MEMORY" / "agent_live.json"
        self.vault_p = self.base_dir / "MEMORY" / "agent_controller_vault.db"
        
        # State
        self.executor = None
        self.active_status = {}
        self.lock = threading.Lock()
        self.is_shutting_down = False
        
        self._init_vault()
        self._sanitize_startup()
        self._initialized = True

    def _setup_logger(self):
        logger = logging.getLogger("TITAN_TURBO")
        logger.setLevel(logging.INFO)
        if not logger.handlers:
            log_dir = Path(__file__).parent.parent / "MEMORY"
            log_dir.mkdir(exist_ok=True)
            handler = logging.FileHandler(log_dir / "agent_controller.log")
            handler.setFormatter(logging.Formatter('%(asctime)s | %(levelname)s | %(message)s'))
            logger.addHandler(handler)
        return logger

    def _init_vault(self):
        """SQLite Controller Vault: Persistent Run History."""
        with sqlite3.connect(self.vault_p, timeout=30) as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    channel_id TEXT,
                    start_ts TEXT,
                    end_ts TEXT,
                    duration REAL,
                    status TEXT,
                    mode TEXT,
                    failure_reason TEXT
                )
            """)

    def _sanitize_startup(self):
        """Startup Sanitizer V2: Clean stale locks and temp assets."""
        self.logger.info("[TURBO] Sanitizing Startup Environment...")
        temp_dir = self.base_dir / "MEMORY" / "temp"
        if temp_dir.exists():
            threshold = datetime.now() - timedelta(hours=24)
            for f in temp_dir.glob("*"):
                try:
                    if f.is_file() and datetime.fromtimestamp(f.stat().st_mtime) < threshold:
                        f.unlink()
                except OSError: pass
        
        # Clear stale telemetry
        if self.live_p.exists():
            try: self.live_p.unlink()
            except OSError: pass

    def load_channels(self) -> List[Dict]:
        """Loads and prioritizes channels for the empire cycle."""
        try:
            from CONTROL.cli_controller import load_config
            config = load_config()
            channels = config.get("channels", [])
            if isinstance(channels, dict):
                channels = [{"id": k, **v} for k, v in channels.items()]
            channels.sort(key=lambda x: (not x.get('enabled', True), x.get('priority', 5)))
            return [c for c in channels if c.get('enabled', True)]
        except Exception as e:
            self.logger.error(f"[TURBO] Channel Load Failed: {e}")
            return []

    def _get_dynamic_concurrency(self) -> int:
        """Dynamic Concurrency Engine: Scales based on ResourceDirector."""
        res = get_resource_director()
        if not res: return 4
        
        report = res.get_readiness_report()
        score = report['score']
        
        # Night Godmode (12AM - 5AM)
        hour = datetime.now().hour
        is_night = 0 <= hour <= 5
        
        if score > 85: return 8 if is_night else 6
        if score > 70: return 4
        if score > 40: return 2
        return 1

    def run_empire_cycle(self):
        """Autonomous Empire Orchestration Loop."""
        self.logger.info("[TURBO] Initiating Empire Orchestration Cycle...")
        channels = self.load_channels()
        if not channels:
            self.logger.warning("[TURBO] No active channels found. Cycle aborted.")
            return

        max_workers = self._get_dynamic_concurrency()
        self.logger.info(f"[TURBO] Dynamic Concurrency Set: {max_workers} workers.")
        
        self.executor = ThreadPoolExecutor(max_workers=max_workers)
        futures = {}
        
        for ch in channels:
            if self.is_shutting_down: break
            future = self.executor.submit(self.run_agent, ch)
            futures[future] = ch['id']
            self._update_telemetry()

        for future in as_completed(futures):
            ch_id = futures[future]
            try:
                success = future.result()
                status = "SUCCESS" if success else "FAILED"
                self.logger.info(f"[TURBO] Agent {ch_id} cycle finished: {status}")
            except Exception as e:
                self.logger.error(f"[TURBO] Agent {ch_id} CRASHED: {e}")
            self._update_telemetry()

        self._update_telemetry(final=True)
        self.logger.info("[TURBO] Empire Cycle Complete.")

    def run_agent(self, channel_meta: Dict) -> bool:
        """Executes a single channel agent mission via Commander or Direct."""
        ch_id = channel_meta['id']
        run_id = f"run_{uuid.uuid4().hex[:8]}"
        start_t = datetime.now()
        self.logger.info(f"[TURBO] [{ch_id}] Starting Mission {run_id}")
        
        with self.lock:
            self.active_status[ch_id] = {"status": "RUNNING", "start": start_t.isoformat(), "run_id": run_id}

        success = False
        failure_reason = ""
        
        try:
            commander = get_commander()
            if commander:
                # V10 Supreme Path
                success = commander.launch_coordinated_mission(ch_id, priority=channel_meta.get('priority', 5))
            else:
                # Legacy Fallback
                from CHANNEL_ENGINE.channel_agent import ChannelAgent
                agent = ChannelAgent(ch_id)
                success = agent.run_mission()
        except Exception as e:
            failure_reason = str(e)
            self.logger.error(f"[TURBO] [{ch_id}] Execution Failure: {e}")

        # Post-Mission Record
        duration = (datetime.now() - start_t).total_seconds()
        self._record_run(run_id, ch_id, start_t, success, duration, failure_reason)
        
        with self.lock:
            self.active_status[ch_id]["status"] = "COMPLETED" if success else "FAILED"
            self.active_status[ch_id]["end"] = datetime.now().isoformat()
            
        return success

    def _record_run(self, run_id, ch_id, start_t, success, duration, error):
        try:
            with sqlite3.connect(self.vault_p, timeout=30) as conn:
                conn.execute("INSERT INTO runs (run_id, channel_id, start_ts, end_ts, duration, status, failure_reason) VALUES (?,?,?,?,?,?,?)",
                             (run_id, ch_id, start_t.isoformat(), datetime.now().isoformat(), duration, "SUCCESS" if success else "FAILED", error))
        except sqlite3.Error: pass

    def _update_telemetry(self, final: bool = False):
        """Atomic Telemetry Sync: MEMORY/agent_live.json."""
        with self.lock:
            data = {
                "active_agents": sum(1 for v in self.active_status.values() if v['status'] == "RUNNING"),
                "completed": sum(1 for v in self.active_status.values() if v['status'] == "COMPLETED"),
                "failed": sum(1 for v in self.active_status.values() if v['status'] == "FAILED"),
                "last_update": datetime.now().isoformat(),
                "running_channels": [k for k, v in self.active_status.items() if v['status'] == "RUNNING"],
                "is_final": final
            }
            
        # Atomic Write
        fd, tmp = tempfile.mkstemp(dir=self.live_p.parent)
        try:
            with os.fdopen(fd, 'w') as f:
                json.dump(data, f, indent=4)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.live_p)
        except OSError:
            if os.path.exists(tmp): os.remove(tmp)

    def emergency_stop(self):
        """Graceful Lockdown Protocol."""
        self.logger.warning("[TURBO] EMERGENCY STOP TRIGGERED. Locking down empire...")
        self.is_shutting_down = True
        if self.executor:
            self.executor.shutdown(wait=False, cancel_futures=True)
        self._update_telemetry(final=True)

    def get_controller_dashboard(self) -> Dict:
        """Unified snapshot of controller state."""
        with self.lock:
            return {
                "controller_status": "TURBO_ACTIVE" if not self.is_shutting_down else "SHUTTING_DOWN",
                "active_missions": len(self.active_status),
                "workers": self._get_dynamic_concurrency(),
                "last_telemetry": self.active_status
            }

    def run(self):
        """Main entry point for autonomous execution."""
        try:
            self.run_empire_cycle()
        except KeyboardInterrupt:
            self.emergency_stop()
        except Exception as e:
            self.logger.critical(f"[TURBO] UNHANDLED EMPIRE CRASH: {e}")

if __name__ == "__main__":
    controller = AgentController()
    controller.run()
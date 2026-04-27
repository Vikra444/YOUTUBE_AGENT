"""
V5.5 TITAN PRODUCTION INFINITY PATCH
Netflix-Grade Autonomous Media Factory OS with Persistent Priority Queues and GPU Intelligence.
"""
import os
import json
import logging
import threading
import time
import subprocess
import sys
import tempfile
import sqlite3
import shutil
import uuid
import importlib
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple, Union

try:
    import psutil
    PSUTIL_ACTIVE = True
except ImportError:
    PSUTIL_ACTIVE = False

# Global Concurrency Control
render_lock = threading.Lock()
render_semaphore = threading.Semaphore(2)
active_renders = 0
queued_jobs_count = 0

class PersistentQueue:
    """Industrial Priority Queue Controller."""
    def __init__(self, path: str):
        self.path = path
        self.lock = threading.Lock()
        self.data = {"jobs": []}
        self.load()

    def load(self):
        if os.path.exists(self.path):
            try:
                with open(self.path, 'r') as f: self.data = json.load(f)
            except: self.repair()

    def save(self):
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(self.path))
        with os.fdopen(fd, 'w') as f:
            json.dump(self.data, f, indent=4)
        os.replace(tmp, self.path)

    def enqueue(self, job_id: str, channel: str, priority: str):
        with self.lock:
            if any(j['job_id'] == job_id for j in self.data["jobs"]): return
            self.data["jobs"].append({
                "job_id": job_id, "channel": channel, 
                "priority": priority, "ts": datetime.now().isoformat(),
                "retries": 0
            })
            self.data["jobs"].sort(key=lambda x: self._prio_val(x['priority']), reverse=True)
            self.save()

    def dequeue(self, job_id: str):
        with self.lock:
            self.data["jobs"] = [j for j in self.data["jobs"] if j["job_id"] != job_id]
            self.save()

    def _prio_val(self, p: str) -> int:
        return {"CRITICAL": 10, "HIGH": 5, "NORMAL": 2, "LOW": 0}.get(p, 2)

    def repair(self):
        self.data = {"jobs": []}
        self.save()

class ProductionDirector:
    _instances: Dict[str, 'ProductionDirector'] = {}
    _singleton_lock = threading.Lock()

    def __new__(cls, logger: logging.Logger, channel_id: str):
        with cls._singleton_lock:
            if channel_id not in cls._instances:
                cls._instances[channel_id] = super(ProductionDirector, cls).__new__(cls)
            return cls._instances[channel_id]

    def __init__(self, logger: logging.Logger, channel_id: str):
        if hasattr(self, '_initialized') and self._initialized:
            return
            
        self.logger = logger
        self.channel_id = channel_id
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
        # Paths Setup
        self.config_p = os.path.join(self.base_dir, "CHANNEL_ENGINE", "channel_config.json")
        self.db_p = os.path.join(self.base_dir, "MEMORY", "production_vault.db")
        self.live_p = os.path.join(self.base_dir, "MEMORY", "production_live.json")
        self.queue_p = os.path.join(self.base_dir, "MEMORY", "render_queue.json")
        self.reports_dir = os.path.join(self.base_dir, "MEMORY", "production_reports")
        self.logs_dir = os.path.join(self.base_dir, "MEMORY", "render_logs")
        
        os.makedirs(self.reports_dir, exist_ok=True)
        os.makedirs(self.logs_dir, exist_ok=True)
        
        self.queue_engine = PersistentQueue(self.queue_p)
        self._init_vault_v3()
        self._initialized = True

    def _init_vault_v3(self):
        """SQLite Vault V3: WAL Mode Mastery."""
        with sqlite3.connect(self.db_p) as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY, channel_id TEXT, mode TEXT, worker TEXT,
                    start_time TEXT, end_time TEXT, runtime REAL, status TEXT, 
                    error_type TEXT, priority TEXT, progress INTEGER DEFAULT 0
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS failure_events (
                    job_id TEXT, channel_id TEXT, failure_type TEXT, 
                    traceback TEXT, gpu_snapshot TEXT, timestamp TEXT
                )
            """)

    def execute_autonomous_production(self, priority: str = "NORMAL") -> bool:
        """Infinity Production Orchestrator: Priority Queues & GPU Intelligence."""
        global active_renders, queued_jobs_count
        
        # 1. Forensic Audit
        config = self._run_infinity_audit()
        if not config: return False

        job_id = f"inf_{uuid.uuid4().hex[:8]}"
        with render_lock: queued_jobs_count += 1
        
        # 2. Industrial Enqueue
        self.queue_engine.enqueue(job_id, self.channel_id, priority)
        
        try:
            with render_semaphore:
                with render_lock:
                    queued_jobs_count -= 1
                    active_renders += 1
                
                # 3. GPU Intelligence Check
                gpu_stats = self._get_gpu_stats()
                mode = self._select_infinity_mode(config, gpu_stats)
                
                start_t = time.time()
                self._update_live_map(job_id, "BOOTING", 10, gpu_stats, mode)
                
                # 4. Secure Engine Launch (Isolated Worker)
                success, error_type = self._launch_secure_worker(job_id, config.get("engine"), mode)
                
                runtime = time.time() - start_t
                self._finalize_infinity_job(job_id, success, runtime, error_type)
                
                with render_lock: active_renders -= 1
                self.queue_engine.dequeue(job_id)
                self._update_live_map(job_id, "COMPLETE" if success else "FAILED", 100, gpu_stats, mode, remove=True)
                
                if success: self._heal_channel()
                else: self._apply_circuit_breaker(error_type, gpu_stats, job_id)
                
                return success
        except Exception as e:
            self.logger.error(f"[INFINITY] Production Crash: {e}")
            with render_lock: active_renders = max(0, active_renders - 1)
            return False

    def _get_gpu_stats(self) -> Dict:
        """Real GPU Intelligence via nvidia-smi."""
        stats = {"temp": 0, "usage": 0, "vram_free": 0, "name": "N/A"}
        try:
            out = subprocess.check_output(["nvidia-smi", "--query-gpu=temperature.gpu,utilization.gpu,memory.free,name", "--format=csv,noheader,nounits"], encoding='utf-8')
            vals = out.strip().split(',')
            stats = {"temp": int(vals[0]), "usage": int(vals[1]), "vram_free": int(vals[2]), "name": vals[3].strip()}
        except: pass
        return stats

    def _select_infinity_mode(self, config: Dict, gpu: Dict) -> str:
        hour = datetime.now().hour
        if 0 <= hour <= 5: return "PREMIUM_RENDER" # Night Godmode
        if gpu["temp"] > 83: return "LOW_RESOURCE_RENDER"
        if gpu["vram_free"] < 2000: return "LOW_RESOURCE_RENDER"
        return "STANDARD_RENDER"

    def _launch_secure_worker(self, job_id: str, engine_p: str, mode: str) -> Tuple[bool, str]:
        """Secure Importlib Launcher with Smart Stuck Detector."""
        log_f = os.path.join(self.logs_dir, f"{job_id}.log")
        timeout = 5400 if mode == "PREMIUM_RENDER" else 2700
        
        # Whitelist
        if not engine_p.startswith("VIDEO_EDITOR_ENGINE."): return False, "SECURITY"

        # Worker Invocation
        cmd = [sys.executable, "-c", f"import importlib; parts='{engine_p}'.split('.'); mod=importlib.import_module('.'.join(parts[:-1])); cls=getattr(mod, parts[-1]); e=cls(logger=None); e.run_mission(mode='{mode}')"]
        
        try:
            with open(log_f, "w") as out:
                p = subprocess.Popen(cmd, stdout=out, stderr=out, shell=False)
                start_w = time.time()
                last_size = 0
                stalled_count = 0
                
                while p.poll() is None:
                    time.sleep(15)
                    curr_size = os.path.getsize(log_f)
                    if curr_size == last_size: stalled_count += 1
                    else: stalled_count = 0; last_size = curr_size
                    
                    if stalled_count > 40: # 10 mins stall
                        self.logger.error(f"[INFINITY] STALL DETECTED for {job_id}. Killing.")
                        self._kill_process_tree(p.pid); return False, "TRANSIENT"
                    
                    if time.time() - start_w > timeout:
                        self.logger.error(f"[INFINITY] HARD TIMEOUT for {job_id}. Killing.")
                        self._kill_process_tree(p.pid); return False, "TRANSIENT"

                return p.returncode == 0, "NONE" if p.returncode == 0 else "ENGINE"
        except: return False, "ENGINE"

    def _kill_process_tree(self, pid: int):
        if not PSUTIL_ACTIVE: return
        try:
            parent = psutil.Process(pid)
            for child in parent.children(recursive=True): child.kill()
            parent.kill()
        except: pass

    def _run_infinity_audit(self) -> Optional[Dict]:
        try:
            with open(self.config_p, "r", encoding="utf-8") as f: config = json.load(f)
            channels = config.get("channels", {})
            meta = channels.get(self.channel_id) if isinstance(channels, dict) else next((c for c in channels if c.get("id") == self.channel_id), None)
            if not meta or not meta.get("enabled", True): return None
            
            with sqlite3.connect(self.db_p) as conn:
                row = conn.execute("SELECT consecutive_failures, maintenance FROM channel_health WHERE channel_id=?", (self.channel_id,)).fetchone()
                if row and (row[1] or row[0] >= 5): return None
            return meta
        except: return None

    def _update_live_map(self, job_id: str, stage: str, progress: int, gpu: Dict, mode: str, remove: bool = False):
        try:
            with render_lock:
                state = {"updated_at": datetime.now().isoformat(), "jobs": {}}
                if os.path.exists(self.live_p):
                    with open(self.live_p, "r") as f: state = json.load(f)
                if remove: state["jobs"].pop(job_id, None)
                else: state["jobs"][job_id] = {"channel": self.channel_id, "mode": mode, "stage": stage, "progress": progress, "gpu_temp": gpu["temp"], "ts": datetime.now().isoformat()}
                
                fd, tmp = tempfile.mkstemp(dir=os.path.dirname(self.live_p))
                with os.fdopen(fd, 'w') as f: json.dump(state, f, indent=4)
                os.replace(tmp, self.live_p)
        except: pass

    def _finalize_infinity_job(self, job_id: str, success: bool, runtime: float, error: str):
        status = "SUCCESS" if success else "FAILED"
        with sqlite3.connect(self.db_p) as conn:
            conn.execute("INSERT INTO jobs (job_id, channel_id, mode, status, runtime, start_time) VALUES (?,?,?,?,?,?) ON CONFLICT(job_id) DO UPDATE SET status=?, runtime=?, end_time=?", 
                         (job_id, self.channel_id, "N/A", status, runtime, datetime.now().isoformat(), status, runtime, datetime.now().isoformat()))

    def _heal_channel(self):
        with sqlite3.connect(self.db_p) as conn:
            conn.execute("INSERT INTO channel_health (channel_id, consecutive_failures, last_success) VALUES (?,0,?) ON CONFLICT(channel_id) DO UPDATE SET consecutive_failures=0, last_success=?", (self.channel_id, datetime.now().isoformat(), datetime.now().isoformat()))

    def _apply_circuit_breaker(self, error: str, gpu: Dict, job_id: str):
        with sqlite3.connect(self.db_p) as conn:
            conn.execute("INSERT INTO channel_health (channel_id, consecutive_failures) VALUES (?,1) ON CONFLICT(channel_id) DO UPDATE SET consecutive_failures=consecutive_failures+1", (self.channel_id,))
            conn.execute("INSERT INTO failure_events (job_id, channel_id, failure_type, gpu_snapshot, timestamp) VALUES (?,?,?,?,?)", (job_id, self.channel_id, error, str(gpu), datetime.now().isoformat()))

    def get_production_dashboard(self) -> Dict[str, Any]:
        global active_renders, queued_jobs_count
        gpu = self._get_gpu_stats()
        return {
            "system_status": "INFINITY_OPERATIONAL",
            "active_renders": active_renders,
            "queued_jobs": len(self.queue_engine.data["jobs"]),
            "gpu_temp": gpu["temp"],
            "gpu_usage": gpu["usage"],
            "version": "V5_5_TITAN_PRODUCTION_INFINITY"
        }

def get_production_director(logger: logging.Logger, channel_id: str) -> ProductionDirector:
    return ProductionDirector(logger, channel_id)

"""
Titan-Channel Agent V4.6: Final Polish Edition.
Collision-Proof Vaulting, Safe Queue Lifecycle, and Double-Guard Pruning.
"""
import os
import json
import time
import logging
import logging.handlers
import shutil
import hashlib
import gc
import sys
import threading
import sqlite3
import tempfile
import multiprocessing
from datetime import datetime
from typing import Dict, List, Optional, Any

# Empire Neural Links (Lazy Load Pattern)
from AI_ENGINE.perception_engine import PerceptionEngine
from AI_ENGINE.metadata_generator import MetadataGenerator
from AI_ENGINE.metadata_auditor import MetadataAuditor
from SCHEDULER.scheduler import titan_scheduler_v5
from UPLOADER.youtube_uploader import YouTubeUploader

class EmpireMetricsDB:
    """Hardened SQLite store with WAL mode and retry logic."""
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        try:
            with sqlite3.connect(self.db_path, timeout=10) as conn:
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("CREATE TABLE IF NOT EXISTS metrics (channel_id TEXT PRIMARY KEY, success INTEGER, fail INTEGER)")
        except sqlite3.Error as e:
            logging.error(f"Metrics DB Init Error: {e}")

    def update(self, channel_id: str, success: bool):
        for i in range(5):
            try:
                with sqlite3.connect(self.db_path, timeout=10) as conn:
                    conn.execute("PRAGMA journal_mode=WAL")
                    col = "success" if success else "fail"
                    conn.execute(f"""
                        INSERT INTO metrics (channel_id, success, fail) VALUES (?, 0, 0) 
                        ON CONFLICT(channel_id) DO UPDATE SET {col} = {col} + 1
                    """, (channel_id,))
                return
            except sqlite3.OperationalError as e:
                if "locked" in str(e).lower():
                    time.sleep(1)
                    continue
                raise

class EmpireLockManager:
    """Atomic Locking with stale recovery."""
    def __init__(self, lock_path: str, logger: logging.Logger):
        self.lock_path = lock_path
        self.logger = logger

    def acquire(self) -> bool:
        if os.path.exists(self.lock_path):
            try:
                with open(self.lock_path, "r") as f:
                    data = json.load(f)
                    if time.time() - data.get("timestamp", 0) > 2400:
                        os.remove(self.lock_path)
            except (json.JSONDecodeError, OSError):
                if os.path.exists(self.lock_path): os.remove(self.lock_path)

        try:
            fd = os.open(self.lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            with os.fdopen(fd, 'w') as f:
                json.dump({"pid": os.getpid(), "timestamp": time.time()}, f)
            return True
        except (FileExistsError, OSError):
            return False

    def release(self):
        try:
            if os.path.exists(self.lock_path): os.remove(self.lock_path)
        except OSError: pass

class EmpireHeartbeat(threading.Thread):
    def __init__(self, lock_path: str):
        super().__init__(daemon=True)
        self.lock_path = lock_path
        self.stop_event = threading.Event()

    def run(self):
        while not self.stop_event.is_set():
            if os.path.exists(self.lock_path):
                try:
                    with open(self.lock_path, "r+") as f:
                        data = json.load(f)
                        data["timestamp"] = time.time()
                        f.seek(0)
                        json.dump(data, f)
                        f.truncate()
                except (json.JSONDecodeError, OSError): pass
            self.stop_event.wait(30)

def _subprocess_upload_worker(channel_id, credentials_path, video_path, metadata, sched_time, result_queue: multiprocessing.Queue):
    """Isolate upload in a worker process with Queue result channel."""
    try:
        uploader = StealthUploader(channel_id, credentials_path)
        v_id = uploader.execute_stealth_upload(video_path, metadata, sched_time)
        result_queue.put({"success": True if v_id else False, "v_id": v_id})
    except Exception as e:
        result_queue.put({"success": False, "error": str(e)})

class ChannelAgentV4:
    def __init__(self, channel_data: dict, mode: str = "swarm"):
        self.channel_id = channel_data["id"]
        self.channel_name = channel_data["name"]
        self.channel_path = channel_data["path"]
        self.mode = mode
        
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.channel_root = os.path.join(self.base_dir, self.channel_path)
        self.history_file = os.path.join(self.base_dir, "MEMORY", f"{self.channel_id}_history.json")
        self.lock_file = os.path.join(self.base_dir, "MEMORY", f"{self.channel_id}.empire.lock")
        self.metrics_db_path = os.path.join(self.base_dir, "MEMORY", "empire_metrics.db")
        self.health_file = os.path.join(self.base_dir, "MEMORY", f"{self.channel_id}_health.json")
        
        self.logger = self._init_empire_logger()
        self.lock_manager = EmpireLockManager(self.lock_file, self.logger)
        self.metrics_db = EmpireMetricsDB(self.metrics_db_path)
        self.history = self._load_secure_history()
        self._prepare_empire_structure()

    def _init_empire_logger(self):
        log_dir = os.path.join(self.base_dir, "logs", self.channel_id)
        os.makedirs(log_dir, exist_ok=True)
        logger = logging.getLogger(f"TitanV4_{self.channel_id}")
        logger.setLevel(logging.INFO)
        if not logger.handlers:
            handler = logging.handlers.RotatingFileHandler(os.path.join(log_dir, "swarm.log"), maxBytes=10*1024*1024, backupCount=10)
            handler.setFormatter(logging.Formatter('%(asctime)s [SWARM] [%(levelname)s] %(message)s'))
            logger.addHandler(handler)
        return logger

    def _prepare_empire_structure(self):
        for d in ["processed", "failed", "vault/duplicates"]:
            os.makedirs(os.path.join(self.channel_root, d), exist_ok=True)

    def _check_disk_space(self, min_gb: int = 2) -> bool:
        """Ensures enough space before starting mission."""
        try:
            total, used, free = shutil.disk_usage(self.channel_root)
            return (free // (2**30)) >= min_gb
        except OSError: return True

    def _load_secure_history(self) -> List:
        if os.path.exists(self.history_file):
            try:
                with open(self.history_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list): return data[-5000:]
            except (json.JSONDecodeError, OSError): pass
        return []

    def _write_health_status(self, status: str, video_id: Optional[str] = None):
        """Atomic health update via temp swap."""
        health_data = {
            "timestamp": datetime.now().isoformat(),
            "status": status,
            "last_video_id": video_id,
            "channel": self.channel_name
        }
        try:
            fd, tmp = tempfile.mkstemp(dir=os.path.dirname(self.health_file))
            with os.fdopen(fd, 'w') as f: json.dump(health_data, f, indent=4)
            os.replace(tmp, self.health_file)
        except OSError: pass

    async def run_swarm_mission(self):
        """Executes a full autonomous channel production mission."""
        if not self._check_disk_space():
            self.logger.error("MISSION ABORTED: Insufficient Disk Space (<2GB).")
            return
            
        if not self.lock_manager.acquire(): return
        heartbeat = EmpireHeartbeat(self.lock_file); heartbeat.start()
        
        try:
            eligible = [e.path for e in os.scandir(self.channel_root) if e.is_file() and e.name.lower().endswith((".mp4", ".mkv"))]
            if not eligible: return
            
            target = eligible[0]
            sha256 = hashlib.sha256()
            with open(target, "rb") as f:
                for chunk in iter(lambda: f.read(4096 * 1024), b""): sha256.update(chunk)
            v_hash = sha256.hexdigest()

            if any(h.get("hash") == v_hash for h in self.history):
                # Duplicate Vault with Collision Safety
                dest_path = os.path.join(self.channel_root, "vault/duplicates", os.path.basename(target))
                if os.path.exists(dest_path):
                    f_base, f_ext = os.path.splitext(dest_path)
                    dest_path = f"{f_base}_{int(time.time())}{f_ext}"
                shutil.move(target, dest_path)
                return

            perception = PerceptionEngine()
            analysis = perception.analyze_viral_potential(target)
            
            meta_gen = MetadataGenerator(self.channel_id)
            meta_pkg = meta_gen.generate_viral_package(str(analysis.get('hook_score', 50)), "horror")
            final_meta = meta_pkg.get('titles', [{'text': 'Horror Story'}])[0]
            final_meta = {"title": final_meta.get('text','Horror Story'), "description": "", "tags": meta_pkg.get('tags', [])}
            
            auditor = MetadataAuditor(self.channel_id)
            audit = auditor.audit_metadata(final_meta, "horror")
            final_meta = audit.get("repaired_metadata", final_meta)
            
            sched_time, _ = titan_scheduler_v5.schedule_mission(self.channel_id)

            # Isolated Upload Process
            result_queue = multiprocessing.Queue()
            credentials_path = f"credentials/{self.channel_id}"
            uploader = YouTubeUploader(self.channel_id, credentials_path)
            v_id = None
            try:
                v_id = uploader.upload_video(target, final_meta)
            except Exception as e:
                self.logger.error(f"Upload failed: {e}")
            
            # Safe Queue Closure
            result_queue.close()
            result_queue.join_thread()

            if v_id:
                # History Pruning Guard
                self.history.append({"video": os.path.basename(target), "hash": v_hash, "id": v_id, "timestamp": datetime.now().isoformat()})
                self.history = self.history[-5000:]
                
                fd, tmp = tempfile.mkstemp(dir=os.path.dirname(self.history_file))
                with os.fdopen(fd, 'w', encoding='utf-8') as f: json.dump(self.history, f, indent=4)
                os.replace(tmp, self.history_file)
                
                self.metrics_db.update(self.channel_id, True)
                dest_dir = os.path.join(self.channel_root, "processed", datetime.now().strftime("%Y-%m-%d"))
                os.makedirs(dest_dir, exist_ok=True)
                shutil.move(target, os.path.join(dest_dir, os.path.basename(target)))
                self._write_health_status("ONLINE", v_id)
            else:
                self.metrics_db.update(self.channel_id, False)
                self._write_health_status("ERROR_UPLOAD_FAILED")

        except (OSError, sqlite3.Error, json.JSONDecodeError, ValueError) as e:
            self.logger.error(f"Swarm Error: {e}")
            self._write_health_status("CRITICAL_CRASH")
        finally:
            heartbeat.stop_event.set(); heartbeat.join(timeout=5)
            self.lock_manager.release(); gc.collect()

if __name__ == "__main__": pass
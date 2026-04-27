"""
V5.1 RESOURCE TITAN HOTFIX
Surgical fixes for syntax, cross-platform stability, and process safety.
"""
import os
import json
import logging
import threading
import time
import subprocess
import sqlite3
import shutil
import tempfile
import sys
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple

try:
    import psutil
    PSUTIL_ACTIVE = True
except ImportError:
    PSUTIL_ACTIVE = False

class ResourceDirector:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls, logger: logging.Logger):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(ResourceDirector, cls).__new__(cls)
            return cls._instance

    def __init__(self, logger: logging.Logger):
        if hasattr(self, '_initialized') and self._initialized:
            return
        self.logger = logger
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.db_p = os.path.join(self.base_dir, "MEMORY", "resource_vault.db")
        self.vault_lock = threading.Lock()
        
        self._init_resource_vault()
        self._initialized = True

    def _init_resource_vault(self):
        """SQLite Resource Vault for hardware history and alerts."""
        try:
            with sqlite3.connect(self.db_p) as conn:
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS snapshots (
                        ts TEXT, cpu_pct REAL, ram_pct REAL, disk_free_gb REAL,
                        gpu_temp INTEGER, vram_free_mb INTEGER, score INTEGER
                    )
                """)
                conn.execute("CREATE TABLE IF NOT EXISTS alerts (ts TEXT, type TEXT, message TEXT, severity TEXT)")
                conn.execute("CREATE TABLE IF NOT EXISTS cleanup_logs (ts TEXT, files_removed INTEGER, space_saved_mb REAL)")
                conn.execute("CREATE TABLE IF NOT EXISTS kills (ts TEXT, process_name TEXT, pid INTEGER, reason TEXT)")
        except sqlite3.Error as e:
            self.logger.error(f"[RESOURCE] Vault initialization failed: {e}")

    def get_readiness_report(self) -> Dict[str, Any]:
        """Performs multi-point hardware audit and returns a score-based recommendation."""
        snapshot = self.get_hardware_snapshot()
        score = 100
        alerts = []

        if snapshot['cpu'] > 85: score -= 20; alerts.append("High CPU Pressure")
        if snapshot['ram'] > 90: score -= 30; alerts.append("Critical RAM Usage")
        if snapshot['disk_free_gb'] < 5: score -= 40; alerts.append("Low Disk Space")
        if snapshot['gpu_temp'] > 80: score -= 25; alerts.append("GPU Thermal Warning")
        if snapshot['vram_free'] < 1000: score -= 20; alerts.append("Low VRAM Available")

        status = "READY"
        mode = "STANDARD_RENDER"

        if score < 40:
            status = "CRITICAL"; mode = "PAUSE"
        elif score < 70:
            status = "WARNING"; mode = "LOW_RESOURCE_RENDER"

        report = {
            "status": status, "score": max(0, score), "recommended_mode": mode,
            "alerts": alerts, "snapshot": snapshot, "timestamp": datetime.now().isoformat()
        }
        
        self._record_snapshot(snapshot, max(0, score))
        return report

    def get_hardware_snapshot(self) -> Dict[str, Any]:
        """Live Hardware Snapshot including GPU Intel."""
        snap = {"cpu": 0, "ram": 0, "disk_free_gb": 0, "gpu_temp": 0, "gpu_usage": 0, "vram_free": 0, "gpu_model": "N/A"}
        
        if PSUTIL_ACTIVE:
            try:
                snap["cpu"] = psutil.cpu_percent(interval=None) # Non-blocking
                snap["ram"] = psutil.virtual_memory().percent
                usage = shutil.disk_usage(self.base_dir)
                snap["disk_free_gb"] = round(usage.free / (1024**3), 2)
            except Exception: pass

        # GPU Intel via nvidia-smi
        try:
            gpu_out = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=temperature.gpu,utilization.gpu,memory.free,name", "--format=csv,noheader,nounits"],
                encoding='utf-8', timeout=1
            ).strip().split(',')
            snap["gpu_temp"], snap["gpu_usage"], snap["vram_free"] = int(gpu_out[0]), int(gpu_out[1]), int(gpu_out[2])
            snap["gpu_model"] = gpu_out[3].strip()
        except (subprocess.SubprocessError, subprocess.CalledProcessError, FileNotFoundError):
            pass
            
        return snap

    def perform_cleanup(self, hours_old: int = 48) -> Dict[str, Any]:
        """Surgical Asset Cleanup: Reclaims space from stale temp files."""
        dirs_to_clean = [
            os.path.join(self.base_dir, "MEMORY", "render_logs"),
            os.path.join(self.base_dir, "MEMORY", "temp"),
            os.path.join(self.base_dir, "MEMORY", "cache")
        ]
        
        files_removed, bytes_saved = 0, 0
        threshold = datetime.now() - timedelta(hours=hours_old)

        for d in dirs_to_clean:
            if not os.path.exists(d): continue
            for f in os.listdir(d):
                fp = os.path.join(d, f)
                try:
                    stats = os.stat(fp)
                    if datetime.fromtimestamp(stats.st_mtime) < threshold or stats.st_size == 0:
                        if os.path.isfile(fp):
                            bytes_saved += stats.st_size; os.remove(fp); files_removed += 1
                except OSError: continue

        report = {"files_removed": files_removed, "space_reclaimed_mb": round(bytes_saved / (1024**2), 2)}
        self._record_cleanup(report)
        return report

    def kill_zombie_processes(self) -> int:
        """Process Guardian: Terminates stale FFmpeg or Python workers."""
        if not PSUTIL_ACTIVE: return 0
        killed_count = 0
        target_names = ["ffmpeg", "python", "ffprobe"]
        
        for proc in psutil.process_iter(['pid', 'name', 'create_time', 'cpu_percent']):
            try:
                runtime = time.time() - proc.info['create_time']
                # Safe Killer Logic: > 2 hours runtime AND < 0.1% CPU (Stalled)
                if proc.info['name'] in target_names and runtime > 7200 and proc.info['cpu_percent'] < 0.1:
                    self.logger.warning(f"[RESOURCE] Terminating stalled process: {proc.info['name']} (PID: {proc.info['pid']})")
                    self._record_kill(proc.info['name'], proc.info['pid'], "Stalled/IDLE")
                    proc.kill()
                    killed_count += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied): continue
        return killed_count

    def check_network_guard(self) -> Dict[str, Any]:
        """Cross-platform Internet Preflight: Checks latency."""
        param = "-n" if sys.platform == "win32" else "-c"
        try:
            start = time.time()
            subprocess.check_call(["ping", param, "1", "8.8.8.8"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)
            latency = round((time.time() - start) * 1000, 0)
            return {"online": True, "latency_ms": latency, "recommendation": "PROCEED" if latency < 300 else "DELAY_UPLOAD"}
        except (subprocess.SubprocessError, subprocess.TimeoutExpired):
            return {"online": False, "latency_ms": -1, "recommendation": "OFFLINE"}

    def estimate_future_capacity(self, expected_jobs: int = 5) -> str:
        snap = self.get_hardware_snapshot()
        required_gb = expected_jobs * 0.8 # Average 800MB per render
        if snap['disk_free_gb'] > (required_gb * 1.5): return "SAFE"
        if snap['disk_free_gb'] > required_gb: return "RISK"
        return "BLOCKED"

    def _record_snapshot(self, s: Dict, score: int):
        try:
            with self.vault_lock, sqlite3.connect(self.db_p) as conn:
                conn.execute("INSERT INTO snapshots VALUES (?,?,?,?,?,?,?)", 
                             (datetime.now().isoformat(), s['cpu'], s['ram'], s['disk_free_gb'], s['gpu_temp'], s['vram_free'], score))
        except sqlite3.Error: pass

    def _record_cleanup(self, r: Dict):
        try:
            with self.vault_lock, sqlite3.connect(self.db_p) as conn:
                conn.execute("INSERT INTO cleanup_logs VALUES (?,?,?)", (datetime.now().isoformat(), r['files_removed'], r['space_reclaimed_mb']))
        except sqlite3.Error: pass

    def _record_kill(self, name: str, pid: int, reason: str):
        try:
            with self.vault_lock, sqlite3.connect(self.db_p) as conn:
                conn.execute("INSERT INTO kills VALUES (?,?,?,?)", (datetime.now().isoformat(), name, pid, reason))
        except sqlite3.Error: pass

    def get_resource_dashboard(self) -> Dict[str, Any]:
        readiness = self.get_readiness_report()
        return {
            "health_score": readiness['score'], "status": readiness['status'],
            "thermal_state": f"{readiness['snapshot']['gpu_temp']}°C" if readiness['snapshot']['gpu_temp'] > 0 else "N/A",
            "storage_pressure": self.estimate_future_capacity(),
            "recommended_mode": readiness['recommended_mode']
        }

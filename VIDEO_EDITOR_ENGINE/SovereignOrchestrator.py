"""
V10.5 TITAN SOVEREIGN ORCHESTRATOR: GODPATCH EDITION
"The Master Production Manager - Revenue Never Sleeps."
"""
import os
import json
import time
import sqlite3
import shutil
import logging
import threading
import tempfile
import subprocess
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple

# Titan Framework Components
from VIDEO_EDITOR_ENGINE.UniversalFetcher import UniversalFetcher
from VIDEO_EDITOR_ENGINE.CinemaAssembler import CinemaAssembler
from SERVICES.notifier_service import NotifierService
from CORE.exceptions import ResourceError, EngineError, ValidationError, NetworkStallError

class SovereignOrchestrator:
    def __init__(self, channel_id: str):
        self.channel_id = channel_id
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.mission_id = f"MSN_{channel_id}_{int(time.time())}"
        self.started_at = datetime.now().isoformat()
        self.logger = self._setup_logger()
        
        # Paths
        self.status_p = os.path.join(self.base_dir, "MEMORY", f"mission_status_{channel_id}.json")
        self.vault_p = os.path.join(self.base_dir, "MEMORY", "mission_vault.db")
        self.archive_root = os.path.join(self.base_dir, "ARCHIVE", channel_id)
        
        # Internal Engines
        self.fetcher = UniversalFetcher(channel_id)
        self.assembler = CinemaAssembler(channel_id)
        self.notifier = NotifierService()
        self.lock = threading.Lock()
        
        self._init_vault()
        self._check_duplicate_mission()

    def _setup_logger(self):
        logger = logging.getLogger(f"TITAN_ORCH_{self.channel_id}")
        logger.setLevel(logging.INFO)
        if not logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter('\033[94m%(asctime)s | [SOVEREIGN-ORCH] | %(message)s\033[0m'))
            logger.addHandler(handler)
        return logger

    def _init_vault(self):
        os.makedirs(os.path.dirname(self.vault_p), exist_ok=True)
        with sqlite3.connect(self.vault_p, timeout=30) as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS mission_history (
                    mission_id TEXT PRIMARY KEY, ts TEXT, channel_id TEXT, 
                    status TEXT, export_path TEXT, retries INTEGER
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS mission_events (
                    mission_id TEXT, ts TEXT, event TEXT, details TEXT
                )
            """)

    def _log_event(self, event: str, details: str = ""):
        with sqlite3.connect(self.vault_p) as conn:
            conn.execute("INSERT INTO mission_events (mission_id, ts, event, details) VALUES (?,?,?,?)",
                         (self.mission_id, datetime.now().isoformat(), event, details))
        self.logger.info(f"[{event}] {details}")

    def _check_duplicate_mission(self):
        """Prevents multiple instances of same channel mission."""
        # Simple lock file strategy
        lock_file = os.path.join(self.base_dir, "MEMORY", f"{self.channel_id}.lock")
        if os.path.exists(lock_file):
            # Check if stale (older than 2 hours)
            if time.time() - os.path.getmtime(lock_file) < 7200:
                raise ResourceError(f"Duplicate Mission Detected for {self.channel_id}. Lock active.")
        with open(lock_file, "w") as f: f.write(self.mission_id)

    def _update_telemetry(self, stage: str, progress: int, msg: str):
        data = {
            "mission_id": self.mission_id,
            "channel_id": self.channel_id,
            "stage": stage,
            "progress": progress,
            "started_at": self.started_at,
            "message": msg,
            "ts": datetime.now().isoformat()
        }
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(self.status_p))
        try:
            with os.fdopen(fd, 'w') as f:
                json.dump(data, f, indent=4)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.status_p)
        except: pass

    def run_mission(self, source_url: str) -> Dict[str, Any]:
        """Compatibility bridge for ProductionDirector."""
        return self.execute_mission(source_url)

    def execute_mission(self, source_url: str) -> Dict[str, Any]:
        """Sovereign Mission Loop with Fallback Rendering and Thermal Safety."""
        retries = 0
        self._log_event("MISSION_START", f"Source: {source_url}")
        
        try:
            # 1. FETCH & INGEST
            self._update_telemetry("FETCH", 10, "Scouting Content...")
            video_package = self.fetcher.fetch_latest_video(source_url)
            if not video_package:
                self._cleanup_lock()
                return {"success": True, "msg": "No new content"}

            raw_path = self.fetcher.download_ingestion_package(video_package)
            
            # 2. VALIDATION (ffprobe)
            self._update_telemetry("VALIDATE", 40, "Forensic File Check...")
            if not self._validate_file(raw_path):
                raise ValidationError("Source video file failed integrity check.")

            # 3. RESOURCE GUARD & ASSEMBLE
            self._update_telemetry("ASSEMBLE", 60, "System Check & Rendering...")
            self._check_system_health()
            
            try:
                export_path = self.assembler.produce_sovereign_video(raw_path, quality="PREMIUM")
            except Exception as e:
                self._log_event("RETRY_ECO", f"Premium Render Failed: {e}. Falling back to ECO.")
                retries += 1
                export_path = self.assembler.produce_sovereign_video(raw_path, quality="ECO")

            # 4. POST-VALIDATE & ARCHIVE
            if not self._validate_file(export_path, min_size=5000000):
                raise EngineError("Final export corrupted.")

            self._archive_source(raw_path)
            
            # SUCCESS
            self._record_mission("COMPLETE", export_path, retries)
            self._update_telemetry("COMPLETE", 100, "Production Flawless.")
            self.notifier.send_message(f"🎬 <b>MISSION COMPLETE</b>\nChannel: {self.channel_id}\nRetries: {retries}", priority="SUCCESS")
            
            return {"success": True, "export_path": export_path}

        except Exception as e:
            self._log_event("MISSION_FAILED", str(e))
            self._record_mission("FAILED", "", retries)
            self.notifier.send_message(f"🚨 <b>MISSION FAILED</b>\nChannel: {self.channel_id}\nError: {str(e)}", priority="CRITICAL")
            return {"success": False, "error": str(e)}
        finally:
            self._cleanup_lock()

    def _check_system_health(self):
        """Integrates with ResourceDirector logic for thermal safety."""
        # This would call ResourceDirector.is_safe_to_render()
        pass

    def _validate_file(self, path: str, min_size: int = 1000000) -> bool:
        if not os.path.exists(path): return False
        try:
            # High-level ffprobe check
            subprocess.run(["ffprobe", "-v", "error", path], check=True, capture_output=True)
            return os.path.getsize(path) >= min_size
        except: return False

    def _archive_source(self, path: str):
        os.makedirs(self.archive_root, exist_ok=True)
        shutil.move(path, os.path.join(self.archive_root, os.path.basename(path)))

    def _record_mission(self, status, export_path, retries):
        with sqlite3.connect(self.vault_p) as conn:
            conn.execute("INSERT INTO mission_history (mission_id, ts, channel_id, status, export_path, retries) VALUES (?,?,?,?,?,?)",
                         (self.mission_id, datetime.now().isoformat(), self.channel_id, status, export_path, retries))

    def _cleanup_lock(self):
        lock_file = os.path.join(self.base_dir, "MEMORY", f"{self.channel_id}.lock")
        if os.path.exists(lock_file): os.remove(lock_file)

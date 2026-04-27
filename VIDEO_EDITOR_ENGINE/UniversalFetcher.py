"""
V11 TITAN FETCHER: GODCORE EDITION
"The Sovereign Gatekeeper of Content Ingestion."
"""
import os
import json
import sqlite3
import shutil
import threading
import tempfile
import logging
import time
import subprocess
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from concurrent.futures import ThreadPoolExecutor
import yt_dlp

# Titan Framework Bridges
from CORE.exceptions import ExternalAPIError, NetworkStallError, EngineError, ResourceError

class UniversalFetcher:
    def __init__(self, channel_profile: str = "GLOBAL"):
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.profile = channel_profile
        self.logger = self._setup_logger()
        
        # Paths
        self.vault_p = os.path.join(self.base_dir, "MEMORY", "fetcher_vault.db")
        self.download_root = os.path.join(self.base_dir, "DOWNLOADS")
        
        os.makedirs(self.download_root, exist_ok=True)
        os.makedirs(os.path.dirname(self.vault_p), exist_ok=True)
        
        self.lock = threading.Lock()
        self.executor = ThreadPoolExecutor(max_workers=5)
        self._init_vault()

    def _setup_logger(self):
        logger = logging.getLogger(f"TITAN_FETCHER_{self.profile}")
        logger.setLevel(logging.INFO)
        if not logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter('%(asctime)s | [GODCORE-FETCHER] | %(message)s'))
            logger.addHandler(handler)
        return logger

    def _init_vault(self):
        with sqlite3.connect(self.vault_p, timeout=30) as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS fetch_history (
                    video_id TEXT PRIMARY KEY, ts TEXT, title TEXT, channel_id TEXT, path TEXT, score REAL
                )
            """)

    def _validate_file_ffprobe(self, file_path: str) -> bool:
        """Forensic bitstream validation using ffprobe."""
        try:
            cmd = [
                "ffprobe", "-v", "error", "-select_streams", "v:0", 
                "-show_entries", "stream=nb_frames", "-of", "default=noprint_wrappers=1:nokey=1", 
                file_path
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            return res.returncode == 0 and int(res.stdout.strip()) > 0
        except Exception as e:
            self.logger.error(f"FFPROBE Validation Failed: {e}")
            return False

    def progress_hook(self, d, ch_id):
        if d['status'] == 'downloading':
            p = d.get('_percent_str', '0%').replace('%', '').strip()
            speed = d.get('_speed_str', 'N/A')
            eta = d.get('_eta_str', 'N/A')
            self._update_pulse(ch_id, d.get('info_dict', {}).get('id', 'N/A'), "DOWNLOADING", p, speed, eta)

    def download_ingestion_package(self, video_url: str, channel_id: str) -> str:
        """Multi-threaded Godcore Ingestion with ffprobe validation."""
        
        # 1. Duplicate Shield (Pre-Check)
        v_id_match = re.search(r"v=([a-zA-Z0-9_-]+)", video_url)
        if v_id_match:
            v_id = v_id_match.group(1)
            if self._is_already_fetched(v_id):
                self.logger.info(f"Sovereign Shield: Video {v_id} already in Vault. Aborting.")
                return self._get_existing_path(v_id)

        ydl_opts = {
            'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
            'outtmpl': os.path.join(self.download_root, channel_id, '%(id)s', '%(id)s.%(ext)s'),
            'progress_hooks': [lambda d: self.progress_hook(d, channel_id)],
            'writethumbnail': True,
            'writeinfojson': True,
            'writesubtitles': True,
            'allsubtitles': False,
            'subtitleslangs': ['en', 'hi'],
            'quiet': True
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(video_url, download=True)
                v_id = info['id']
                v_title = info['title']
                target_dir = os.path.join(self.download_root, channel_id, v_id)
                video_file = os.path.join(target_dir, f"{v_id}.mp4")

                # 2. Forensic ffprobe Validation
                if not self._validate_file_ffprobe(video_file):
                    self.logger.error(f"Corruption Detected: {v_id}. Purging.")
                    shutil.rmtree(target_dir, ignore_errors=True)
                    raise EngineError(f"Video file {v_id} is corrupt or unreadable.")

                # 3. Engagement Scoring
                score = (info.get('view_count', 0) * 0.1) + (info.get('like_count', 0) * 0.9)
                
                self._record_vault(v_id, v_title, channel_id, target_dir, score)
                self.logger.info(f"Godcore Ingestion Complete: {v_id} | Score: {score:.1f}")
                return video_file

        except Exception as e:
            err_type = self._classify_error(str(e))
            self.logger.error(f"[{err_type}] Ingestion Failed: {e}")
            raise EngineError(f"{err_type}: {str(e)}")

    def _classify_error(self, err_msg: str) -> str:
        err_msg = err_msg.lower()
        if "429" in err_msg or "too many requests" in err_msg: return "RATE_LIMIT"
        if "sign in" in err_msg or "private" in err_msg: return "AUTH_REQUIRED"
        if "quota" in err_msg: return "QUOTA_EXCEEDED"
        return "NETWORK_GENERIC"

    def _record_vault(self, v_id, title, channel_id, path, score):
        with sqlite3.connect(self.vault_p) as conn:
            conn.execute("INSERT OR REPLACE INTO fetch_history (video_id, ts, title, channel_id, path, score) VALUES (?,?,?,?,?,?)",
                         (v_id, datetime.now().isoformat(), title, channel_id, path, score))

    def _update_pulse(self, ch_id, v_id, status, progress, speed="N/A", eta="N/A"):
        pulse_p = os.path.join(self.base_dir, "MEMORY", f"fetcher_pulse_{ch_id}.json")
        data = {"v_id": v_id, "status": status, "progress": progress, "speed": speed, "eta": eta, "ts": datetime.now().isoformat()}
        
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(pulse_p))
        try:
            with os.fdopen(fd, 'w') as f:
                json.dump(data, f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, pulse_p)
        except:
            if os.path.exists(tmp): os.remove(tmp)

    def _is_already_fetched(self, v_id: str) -> bool:
        with sqlite3.connect(self.vault_p) as conn:
            res = conn.execute("SELECT 1 FROM fetch_history WHERE video_id=?", (v_id,)).fetchone()
            return res is not None

    def _get_existing_path(self, v_id: str) -> str:
        with sqlite3.connect(self.vault_p) as conn:
            res = conn.execute("SELECT path FROM fetch_history WHERE video_id=?", (v_id,)).fetchone()
            return os.path.join(res[0], f"{v_id}.mp4")

import re

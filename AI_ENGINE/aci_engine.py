"""
Titan-ACI FINAL Elite Stable Production Edition.
Sovereign Viral Intelligence with Forensic Hash & Motion Fusion.
"""
import os
import time
import json
import logging
import hashlib
import cv2
import numpy as np
import threading
import sqlite3
import gc
from typing import List, Dict, Optional, Any
from functools import wraps
from AI_ENGINE.ai_client import ai_client

# Unified Empire Logging
logger = logging.getLogger("ACIEngine")
logger.setLevel(logging.INFO)

class ACIEngineError(Exception):
    """Base exception for ACIEngine failures."""
    pass

def titan_retry(max_retries=3, backoff=2):
    """Enterprise-grade exponential backoff decorator."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_err = None
            for i in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_err = e
                    wait = backoff ** i
                    logger.warning(f"[RETRY] {func.__name__} attempt {i+1} failed: {e}")
                    time.sleep(wait)
            raise last_err
        return wrapper
    return decorator

class ACICache:
    """Forensic Vault for Viral Intelligence with SQLite persistence."""
    def __init__(self, db_path: str, expiry_days: int = 30):
        self.db_path = db_path
        self.expiry_seconds = expiry_days * 86400
        self._init_db()

    def _init_db(self):
        try:
            with sqlite3.connect(self.db_path, timeout=20) as conn:
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("PRAGMA busy_timeout=5000")
                conn.execute("CREATE TABLE IF NOT EXISTS aci_cache (v_hash TEXT PRIMARY KEY, segments TEXT, timestamp REAL)")
                conn.execute("CREATE TABLE IF NOT EXISTS metrics (id INTEGER PRIMARY KEY AUTOINCREMENT, v_hash TEXT, runtime REAL, cache_hit INTEGER, status TEXT, timestamp REAL)")
        except sqlite3.Error as e:
            logger.error(f"FATAL: Cache DB Init Error: {e}")

    def maintenance(self):
        """Reclaim space and purge stale intelligence."""
        try:
            with sqlite3.connect(self.db_path, timeout=20) as conn:
                conn.execute("DELETE FROM aci_cache WHERE timestamp < ?", (time.time() - self.expiry_seconds,))
                conn.execute("VACUUM")
                logger.info("[MAINTENANCE] Cache vacuumed and stale records purged.")
        except sqlite3.Error: pass

    def get(self, v_hash: str) -> Optional[List[Dict]]:
        try:
            with sqlite3.connect(self.db_path, timeout=20) as conn:
                row = conn.execute("SELECT segments FROM aci_cache WHERE v_hash = ?", (v_hash,)).fetchone()
                return json.loads(row[0]) if row else None
        except sqlite3.Error: return None

    def set(self, v_hash: str, segments: List[Dict]):
        try:
            with sqlite3.connect(self.db_path, timeout=20) as conn:
                conn.execute("INSERT OR REPLACE INTO aci_cache VALUES (?, ?, ?)", (v_hash, json.dumps(segments), time.time()))
        except sqlite3.Error: pass

    def log_mission(self, v_hash: str, runtime: float, hit: bool, status: str):
        try:
            with sqlite3.connect(self.db_path, timeout=20) as conn:
                conn.execute("INSERT INTO metrics (v_hash, runtime, cache_hit, status, timestamp) VALUES (?, ?, ?, ?, ?)", (v_hash, runtime, 1 if hit else 0, status, time.time()))
        except sqlite3.Error: pass

class ACIEngine:
    def __init__(self, api_key: str, db_path: str = "MEMORY/aci_cache.db"):
        self.api_key = api_key
        self.client = ai_client.client
        self.model = ai_client.gemini_model_name
        self.cache = ACICache(db_path)

    def _full_forensic_hash(self, video_path: str) -> str:
        """Streaming SHA256 for 100% accurate deduplication."""
        sha256 = hashlib.sha256()
        with open(video_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096 * 1024), b""): sha256.update(chunk)
        return sha256.hexdigest()

    def _extract_json_elite(self, raw_text: str) -> Dict:
        """Advanced Quote-Aware Nested Bracket Balancer."""
        stack = []
        start_idx = -1
        in_quote = False
        escape = False
        for i, char in enumerate(raw_text):
            if char == '"' and not escape: in_quote = not in_quote
            if char == '\\': escape = not escape
            else: escape = False
            if in_quote: continue
            if char == '{':
                if start_idx == -1: start_idx = i
                stack.append('{')
            elif char == '}':
                if stack:
                    stack.pop()
                    if not stack and start_idx != -1:
                        try: return json.loads(raw_text[start_idx:i+1])
                        except json.JSONDecodeError: start_idx = -1
        raise ACIEngineError("Malformed AI Response: No balanced JSON found.")

    def _local_motion_scan(self, video_path: str, stop_event: threading.Event) -> List[Dict]:
        """Local CV Scan for motion spikes and high-intensity frames."""
        spikes = []
        cap = cv2.VideoCapture(video_path)
        try:
            fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
            prev_gray = None
            frame_idx = 0
            while not stop_event.is_set():
                ret, frame = cap.read()
                if not ret: break
                if frame_idx % 15 == 0:
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    if prev_gray is not None:
                        diff = cv2.absdiff(gray, prev_gray)
                        score = np.sum(diff) / (gray.shape[0] * gray.shape[1])
                        if score > 20: spikes.append({"time": frame_idx / fps, "score": float(score)})
                    prev_gray = gray
                frame_idx += 1
        finally: cap.release()
        return spikes

    @titan_retry(max_retries=3)
    def _cloud_analyze_mission(self, video_path: str, duration: float, count: int) -> List[Dict]:
        """Deploy mission to Gemini Cloud with polling and timeout."""
        video_file = self.client.files.upload(file=video_path)
        start_poll = time.time()
        while video_file.state == "PROCESSING":
            if time.time() - start_poll > 300: raise ACIEngineError("Gemini Polling Timeout (300s)")
            time.sleep(5)
            video_file = self.client.files.get(name=video_file.name)
        
        prompt = f"Analyze this video and identify {count} viral YouTube Shorts segments. Return JSON with 'segments' list. Max duration {duration}s."
        response = self.client.models.generate_content(model=self.model, contents=[video_file, prompt])
        return self._extract_json_elite(response.text).get("segments", [])

    def get_viral_segments(self, video_path: str, count: int = 5) -> List[Dict]:
        start_runtime = time.time()
        v_hash = self._full_forensic_hash(video_path)
        cached = self.cache.get(v_hash)
        
        if cached:
            self.cache.log_mission(v_hash, time.time()-start_runtime, True, "CACHE_HIT")
            return cached

        stop_event = threading.Event()
        local_results = []
        def run_local(): nonlocal local_results; local_results = self._local_motion_scan(video_path, stop_event)
        local_thread = threading.Thread(target=run_local, daemon=True)
        local_thread.start()

        cap = cv2.VideoCapture(video_path); fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        duration = cap.get(cv2.CAP_PROP_FRAME_COUNT) / fps; cap.release()

        try:
            logger.info(f"[MISSION] Starting Hybrid Analysis for {v_hash[:8]}")
            cloud_data = self._cloud_analyze_mission(video_path, duration, count)
            stop_event.set(); local_thread.join(timeout=10)

            # Intensity Fusion Logic
            for s in cloud_data:
                spikes = [sp["score"] for sp in local_results if s["start"] <= sp["time"] <= s["end"]]
                if spikes: s["viral_score"] = min(100, s.get("viral_score", 70) + (max(spikes) * 0.4))
            
            cloud_data.sort(key=lambda x: x.get("viral_score", 0), reverse=True)
            self.cache.set(v_hash, cloud_data)
            self.cache.log_mission(v_hash, time.time()-start_runtime, False, "SUCCESS")
            return cloud_data[:count]

        except Exception as e:
            stop_event.set(); logger.error(f"[MISSION FAIL] {v_hash[:8]}: {e}")
            self.cache.log_mission(v_hash, time.time()-start_runtime, False, "FALLBACK")
            return [{"start": i*30, "end": i*30+30, "viral_score": 50, "hook_description": "Baseline Fallback"} for i in range(1, count+1)]
        finally: gc.collect()

if __name__ == "__main__": pass

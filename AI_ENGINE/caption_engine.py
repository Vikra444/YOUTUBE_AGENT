"""
Titan-Caption Engine V4.4: Final Freeze Edition.
Forensic Streaming Hashing, Thread-Safe Singleton, and Periodic Cleanup.
"""
import os
import json
import logging
import hashlib
import tempfile
import threading
import torch
import time
import copy
from typing import List, Dict, Optional, Any
from moviepy.editor import TextClip
from moviepy.config import change_settings

# Configure Module Logging
logger = logging.getLogger("CaptionEngine")
logger.setLevel(logging.INFO)

# Industrial ImageMagick Detection
if os.name == 'nt':
    for p in [r"C:\Program Files\ImageMagick-7.1.1-Q16-HDRI\magick.exe", 
              r"C:\Program Files\ImageMagick-7.1.0-Q16-HDRI\magick.exe"]:
        if os.path.exists(p):
            change_settings({"IMAGEMAGICK_BINARY": p})
            break

class CaptionEngine:
    def __init__(self, model_size="base"):
        self.model_size = model_size
        self.cache_dir = "MEMORY/caption_cache"
        os.makedirs(self.cache_dir, exist_ok=True)
        
        # Resource States
        self.model = None
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.compute_type = "float16" if self.device == "cuda" else "int8"
        self.last_cleanup = 0
        
        # Granular Metrics
        self.metrics_lock = threading.Lock()
        self.metrics = {
            "runtime": 0, "hits": 0, "clips": 0, 
            "timeout_fails": 0, "whisper_fails": 0, "render_fails": 0
        }
        
        self.selected_font = self._detect_best_font()

    def _detect_best_font(self) -> str:
        try:
            available = [f.lower() for f in TextClip.list('font')]
            for f in ["impact", "arial-black", "arial"]:
                if f in available: return f
            return "Arial"
        except (OSError, Exception): return "Arial"

    def _load_model_on_demand(self):
        if self.model is None:
            from faster_whisper import WhisperModel
            self.model = WhisperModel(self.model_size, device=self.device, compute_type=self.compute_type)

    def _calculate_streaming_hash(self, audio_path: str) -> str:
        sha256 = hashlib.sha256()
        with open(audio_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096 * 1024), b""): sha256.update(chunk)
        return sha256.hexdigest()

    def _periodic_cleanup(self):
        now = time.time()
        if now - self.last_cleanup < 86400: return
        try:
            for f in os.listdir(self.cache_dir):
                p = os.path.join(self.cache_dir, f)
                if os.path.getmtime(p) < now - (30 * 86400): os.remove(p)
            self.last_cleanup = now
        except OSError: pass

    def get_phrases(self, audio_path: str) -> List[Dict]:
        start_time = time.time()
        self._periodic_cleanup()
        
        v_hash = self._calculate_streaming_hash(audio_path)
        cache_file = os.path.join(self.cache_dir, f"{v_hash}.json")
        
        if os.path.exists(cache_file):
            with self.metrics_lock: self.metrics["hits"] += 1
            try:
                with open(cache_file, 'r', encoding='utf-8') as f: return json.load(f)
            except (json.JSONDecodeError, OSError): pass

        try:
            self._load_model_on_demand()
            results = []
            def task():
                try:
                    segments, _ = self.model.transcribe(audio_path, word_timestamps=True)
                    for s in segments:
                        for w in s.words: results.append({"word": w.word, "start": w.start, "end": w.end})
                except Exception as e:
                    with self.metrics_lock: self.metrics["whisper_fails"] += 1
                    logger.error(f"[Captions] Whisper Error: {e}")

            thread = threading.Thread(target=task, daemon=True)
            thread.start()
            thread.join(timeout=300)
            
            if thread.is_alive():
                with self.metrics_lock: self.metrics["timeout_fails"] += 1
                return []

            phrases = []
            current = []; chars = 0
            for i, w in enumerate(results):
                if not current: start = w["start"]
                current.append(w); chars += len(w["word"])
                has_punc = any(p in w["word"] for p in [".", "!", "?", ","])
                pause = (results[i+1]["start"] - w["end"] > 0.45) if i+1 < len(results) else False
                if chars > 18 or has_punc or pause or i == len(results)-1:
                    phrases.append({"text": " ".join([x["word"].strip().upper() for x in current]), "start": start, "end": w["end"]})
                    current = []; chars = 0

            with tempfile.NamedTemporaryFile('w', delete=False, dir=self.cache_dir) as tf:
                json.dump(phrases, tf); temp_name = tf.name
            os.replace(temp_name, cache_file)
            return phrases
        finally:
            with self.metrics_lock: self.metrics["runtime"] += (time.time() - start_time)

    def create_clips(self, phrases: List[Dict], video_size: tuple) -> List[Any]:
        clips = []
        w, h = video_size
        for p in phrases:
            try:
                clip = TextClip(
                    p["text"], fontsize=85, color='white', font=self.selected_font,
                    stroke_color='black', stroke_width=2.5, method='caption',
                    size=(w*0.85, None), align='center'
                ).set_start(p["start"]).set_duration(p["end"] - p["start"]).set_position(('center', h*0.75))
                clips.append(clip)
            except (OSError, Exception):
                with self.metrics_lock: self.metrics["render_fails"] += 1
        with self.metrics_lock: self.metrics["clips"] += len(clips)
        return clips

    def get_metrics(self) -> Dict:
        with self.metrics_lock: return copy.deepcopy(self.metrics)

# Thread-Safe Lazy Singleton Accessor
_titan_captions_instance = None
_singleton_lock = threading.Lock()

def get_titan_captions():
    global _titan_captions_instance
    with _singleton_lock:
        if _titan_captions_instance is None:
            _titan_captions_instance = CaptionEngine()
    return _titan_captions_instance

"""
V5 TITAN FORENSIC LOGGER: GODPATCH EDITION
"Forensic Monitoring for the Sovereign Media Empire."
"""
import os
import json
import time
import sqlite3
import logging
import threading
import tempfile
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from proglog import TqdmProgressBarLogger

class TitanColors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'

class CinemaLogger(TqdmProgressBarLogger):
    def __init__(self, channel_id: str):
        super().__init__()
        self.channel_id = channel_id
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.pulse_p = os.path.join(self.base_dir, "MEMORY", f"render_pulse_{channel_id}.json")
        self.vault_p = os.path.join(self.base_dir, "MEMORY", "render_history.db")
        self.lock = threading.Lock()
        
        self.start_time = 0
        self.last_update = 0
        self.current_state = "INIT"
        
        self._init_vault()
        self._setup_standard_logger()

    def _setup_standard_logger(self):
        self.std_logger = logging.getLogger(f"TITAN_LOG_{self.channel_id}")
        self.std_logger.setLevel(logging.INFO)
        if not self.std_logger.handlers:
            h = logging.StreamHandler()
            h.setFormatter(logging.Formatter('%(asctime)s | %(message)s'))
            self.std_logger.addHandler(h)

    def _init_vault(self):
        os.makedirs(os.path.dirname(self.vault_p), exist_ok=True)
        with sqlite3.connect(self.vault_p, timeout=30) as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS render_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, channel_id TEXT, 
                    status TEXT, duration REAL, error_summary TEXT
                )
            """)

    def _atomic_write(self, data: Dict):
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(self.pulse_p))
        try:
            with os.fdopen(fd, 'w') as f:
                json.dump(data, f, indent=4)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.pulse_p)
        except Exception as e:
            if os.path.exists(tmp): os.remove(tmp)
            print(f"Atomic Write Failed: {e}")

    def log_state(self, state: str, error: Optional[str] = None):
        """Update current status with forensic logging."""
        with self.lock:
            self.current_state = state
            color = TitanColors.OKGREEN if state == "COMPLETE" else TitanColors.FAIL if "FAIL" in state else TitanColors.WARNING
            self.std_logger.info(f"{color}[{state}]{TitanColors.ENDC} for channel {self.channel_id}")
            
            data = {
                "channel_id": self.channel_id,
                "state": state,
                "progress": 100 if state == "COMPLETE" else 0,
                "error": error,
                "ts": datetime.now().isoformat()
            }
            self._atomic_write(data)
            
            if state in ["COMPLETE", "FAILED", "THERMAL_STOP"]:
                self._record_history(state, error)

    def _record_history(self, status, error):
        duration = time.time() - self.start_time if self.start_time > 0 else 0
        with sqlite3.connect(self.vault_p) as conn:
            conn.execute("INSERT INTO render_history (ts, channel_id, status, duration, error_summary) VALUES (?,?,?,?,?)",
                         (datetime.now().isoformat(), self.channel_id, status, duration, error))

    def callback(self, **kwargs):
        """MoviePy 2.x Progress Callback."""
        if 'bars' in kwargs and 't' in kwargs['bars']:
            bar = kwargs['bars']['t']
            if bar['total'] == 0: return
            
            progress = (bar['index'] / bar['total']) * 100
            if progress - self.last_update < 1 and progress < 99: return
            
            with self.lock:
                self.last_update = progress
                if self.start_time == 0: self.start_time = time.time()
                
                elapsed = time.time() - self.start_time
                eta = (elapsed / progress * (100 - progress)) if progress > 0 else 0
                
                data = {
                    "channel_id": self.channel_id,
                    "state": "RENDERING",
                    "progress": int(progress),
                    "current_frame": bar['index'],
                    "total_frames": bar['total'],
                    "eta_sec": int(eta),
                    "ts": datetime.now().isoformat()
                }
                self._atomic_write(data)
                
                if int(progress) % 10 == 0:
                    self.std_logger.info(f"{TitanColors.OKBLUE}[PROGRESS]{TitanColors.ENDC} {self.channel_id}: {int(progress)}% | ETA: {int(eta)}s")

    def generate_post_mortem(self, error: str):
        """Generate a crash summary for future AI learning."""
        summary_path = os.path.join(self.base_dir, "MEMORY", f"crash_{self.channel_id}_{int(time.time())}.txt")
        with open(summary_path, "w") as f:
            f.write(f"TITAN CRASH POST-MORTEM\n")
            f.write(f"Timestamp: {datetime.now().isoformat()}\n")
            f.write(f"Channel: {self.channel_id}\n")
            f.write(f"Last State: {self.current_state}\n")
            f.write(f"Error: {error}\n")
        self.std_logger.error(f"{TitanColors.FAIL}[CRASH]{TitanColors.ENDC} Post-Mortem generated at {os.path.basename(summary_path)}")

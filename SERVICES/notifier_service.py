"""
V5 TITAN NEXUS NOTIFIER EDITION
Sovereign Messenger & Command Bridge
Empire Never Sleeps.
"""
import os
import json
import time
import logging
import threading
import tempfile
import requests
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Union

class NotifierService:
    def __init__(self):
        self.bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
        self.chat_id = os.getenv("TELEGRAM_CHAT_ID")
        self.base_dir = Path(__file__).parent.parent
        self.queue_p = self.base_dir / "MEMORY" / "notifier_queue.json"
        
        self.logger = self._setup_logger()
        self.enabled = bool(self.bot_token and self.chat_id)
        self.session = requests.Session()
        self.lock = threading.Lock()
        
        if self.enabled:
            self.logger.info("[NEXUS] Telegram Command Bridge Active.")
        else:
            self.logger.warning("[NEXUS] Telegram not configured. Alerts redirected to logs.")

    def _setup_logger(self):
        logger = logging.getLogger("TITAN_NOTIFY")
        logger.setLevel(logging.INFO)
        if not logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter('%(asctime)s | [NOTIFY] | %(message)s'))
            logger.addHandler(handler)
        return logger

    def _api_request(self, method: str, endpoint: str, **kwargs) -> bool:
        """Core API requester with exponential backoff and 429 awareness."""
        if not self.enabled: return False
        
        url = f"https://api.telegram.org/bot{self.bot_token}/{endpoint}"
        max_retries = 3
        
        for attempt in range(max_retries):
            try:
                res = self.session.request(method, url, timeout=15, **kwargs)
                
                if res.status_code == 200: return True
                
                if res.status_code == 429: # Rate Limit
                    retry_after = res.json().get("parameters", {}).get("retry_after", 10)
                    self.logger.warning(f"[NEXUS] Rate Limit! Waiting {retry_after}s...")
                    time.sleep(retry_after)
                    continue
                
                self.logger.error(f"[NEXUS] API Error {res.status_code}: {res.text}")
                break
            except Exception as e:
                self.logger.error(f"[NEXUS] Connection Attempt {attempt+1} Failed: {e}")
                time.sleep(2 ** attempt)
        
        return False

    def send_message(self, text: str, priority: str = "INFO", silent: bool = False) -> bool:
        """Sends a high-priority formatted alert. Auto-splits if too long."""
        prefixes = {"SUCCESS": "✅ SUCCESS", "WARNING": "⚠️ WARNING", "CRITICAL": "🚨 CRITICAL", "INFO": "ℹ️ INFO"}
        prefix = prefixes.get(priority.upper(), "ℹ️")
        
        full_text = f"<b>{prefix}</b> [TITAN-OS]\n{text}"
        
        # Split logic (Telegram limit ~4096)
        parts = [full_text[i:i+4000] for i in range(0, len(full_text), 4000)]
        
        success = True
        for part in parts:
            payload = {
                "chat_id": self.chat_id,
                "text": part,
                "parse_mode": "HTML",
                "disable_notification": silent
            }
            if not self._api_request("POST", "sendMessage", json=payload):
                self._queue_failsafe(part)
                success = False
        
        return success

    def send_photo(self, photo_path: Union[str, Path], caption: str = "") -> bool:
        """Sends an image (Thumbnail/Audit) with formatted caption."""
        path = Path(photo_path)
        if not path.exists(): return False
        
        caption = f"📸 <b>[TITAN-SNAPSHOT]</b>\n{caption}"
        
        try:
            with open(path, 'rb') as f:
                payload = {"chat_id": self.chat_id, "caption": caption, "parse_mode": "HTML"}
                files = {"photo": f}
                return self._api_request("POST", "sendPhoto", data=payload, files=files)
        except Exception as e:
            self.logger.error(f"[NEXUS] Photo Send Failed: {e}")
            return False

    def send_document(self, file_path: Union[str, Path], caption: str = "") -> bool:
        """Sends logs, DB, or reports as a document."""
        path = Path(file_path)
        if not path.exists(): return False
        
        try:
            with open(path, 'rb') as f:
                payload = {"chat_id": self.chat_id, "caption": caption, "parse_mode": "HTML"}
                files = {"document": f}
                return self._api_request("POST", "sendDocument", data=payload, files=files)
        except Exception as e:
            self.logger.error(f"[NEXUS] Document Send Failed: {e}")
            return False

    def send_exception_alert(self, exc: Exception):
        """Intelligent alert for Titan framework exceptions."""
        msg = f"<b>System Breach / Failure Detected</b>\n\n"
        msg += f"Type: <code>{type(exc).__name__}</code>\n"
        msg += f"Message: <i>{str(exc)}</i>\n"
        
        if hasattr(exc, 'channel_id') and exc.channel_id:
            msg += f"Channel: <code>{exc.channel_id}</code>\n"
        
        self.send_message(msg, priority="CRITICAL")

    def build_control_keyboard(self) -> str:
        """Generates inline keyboard structure for Command & Control."""
        keyboard = {
            "inline_keyboard": [
                [{"text": "🛑 STOP ALL", "callback_data": "stop_all"}, {"text": "📊 STATUS", "callback_data": "status"}],
                [{"text": "🧹 CLEAR QUEUE", "callback_data": "clear_queue"}, {"text": "🔄 RETRY FAILED", "callback_data": "retry_failed"}]
            ]
        }
        return json.dumps(keyboard)

    def send_daily_digest(self, stats: Dict[str, Any]):
        """Executive summary of empire performance."""
        msg = f"📅 <b>EMPIRE DAILY DIGEST</b>\n"
        msg += f"━━━━━━━━━━━━━━━\n"
        msg += f"🚀 Uploads: {stats.get('uploads', 0)}\n"
        msg += f"❌ Failures: {stats.get('failures', 0)}\n"
        msg += f"💰 Est. Revenue: ${stats.get('revenue', 0.0):.2f}\n"
        msg += f"⭐ Top Channel: {stats.get('top_channel', 'N/A')}\n"
        msg += f"━━━━━━━━━━━━━━━\n"
        msg += f"Status: <b>OPERATIONAL</b>"
        
        self.send_message(msg, priority="SUCCESS")

    def _queue_failsafe(self, text: str):
        """Saves unsent alerts to local queue with atomic persistence."""
        with self.lock:
            queue = []
            if self.queue_p.exists():
                try:
                    with open(self.queue_p, "r") as f: queue = json.load(f)
                except: pass
            
            queue.append({"ts": datetime.now().isoformat(), "text": text})
            
            # Atomic Write
            fd, tmp = tempfile.mkstemp(dir=self.queue_p.parent)
            try:
                with os.fdopen(fd, 'w') as f:
                    json.dump(queue, f, indent=4)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp, self.queue_p)
            except OSError:
                if os.path.exists(tmp): os.remove(tmp)

    def process_failsafe_queue(self):
        """Attempts to flush the offline queue."""
        if not self.queue_p.exists(): return
        
        with self.lock:
            try:
                with open(self.queue_p, "r") as f: queue = json.load(f)
                remaining = []
                for item in queue:
                    if not self.send_message(f"[RECOVERY] {item['text']}", silent=True):
                        remaining.append(item)
                
                if not remaining: self.queue_p.unlink()
                else: self._save_atomic_queue(remaining)
            except: pass

    def _save_atomic_queue(self, queue):
        # Implementation similar to _queue_failsafe for persistence
        pass

# --- Initialize Global Notifier ---
notifier = NotifierService()

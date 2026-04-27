"""
V6.0 TITAN ENTITY COMMENTER: OMEGA EDITION
Final Industrial-Grade Community Growth Engine with Stealth Automation.
"""
import os
import json
import time
import random
import re
import sqlite3
import tempfile
import logging
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any

# Titan Architecture Bridges
from CORE.exceptions import ExternalAPIError, RateLimitError, SecurityError, NetworkStallError

# Lazy Load Uploader Bridge
def get_yt_service(cred_path):
    from UPLOADER.youtube_uploader import get_authenticated_service
    return get_authenticated_service(cred_path)

class EntityCommenter:
    def __init__(self, credentials_path: str, channel_id: str = "GLOBAL"):
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.channel_id = channel_id
        self.credentials_path = credentials_path
        self.youtube = get_yt_service(credentials_path)
        self.logger = self._setup_logger()
        
        # Paths
        self.vault_p = os.path.join(self.base_dir, "MEMORY", "engagement_vault.db")
        self.history_p = os.path.join(self.base_dir, "MEMORY", f"devotees_{channel_id}.json")
        self.pulse_p = os.path.join(self.base_dir, "MEMORY", "engagement_pulse.json")
        
        # Threading & State
        self.lock = threading.Lock()
        self.daily_replies = 0
        self.max_daily = 50
        
        self._init_vault()
        self.devotees = self._load_devotees()

    def _setup_logger(self):
        logger = logging.getLogger("TITAN_ENGAGEMENT")
        logger.setLevel(logging.INFO)
        if not logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter('%(asctime)s | [ENGAGEMENT] | %(message)s'))
            logger.addHandler(handler)
        return logger

    def _init_vault(self):
        os.makedirs(os.path.dirname(self.vault_p), exist_ok=True)
        with sqlite3.connect(self.vault_p) as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS interactions (
                    comment_id TEXT PRIMARY KEY, video_id TEXT, author_id TEXT, 
                    sentiment TEXT, reply_sent TEXT, ts TEXT, rank TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS pin_candidates (
                    comment_id TEXT PRIMARY KEY, video_id TEXT, author_name TEXT, text TEXT, score REAL
                )
            """)

    def _load_devotees(self) -> Dict:
        if os.path.exists(self.history_p):
            try:
                with open(self.history_p, "r", encoding="utf-8") as f:
                    return json.load(f)
            except: return {}
        return {}

    def _save_atomic_json(self, path: str, data: Any):
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path))
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
        except OSError:
            if os.path.exists(tmp): os.remove(tmp)

    def run_engagement_loop(self, video_id: str, analysis: dict, persona_config: str):
        """Compatibility bridge for EngagementDirector."""
        self.logger.info(f"[ENGAGEMENT] Launching loop for {video_id} with custom persona...")
        self.process_video_comments(video_id)

    def process_video_comments(self, video_id: str):
        """Full Pagination Sweep with Contextual Replies."""
        self.logger.info(f"[ENGAGEMENT] Deep scanning video {video_id}...")
        next_page_token = None
        
        while self.daily_replies < self.max_daily:
            try:
                results = self.youtube.commentThreads().list(
                    part="snippet", videoId=video_id, maxResults=50, 
                    pageToken=next_page_token, order="time"
                ).execute()
                
                for item in results.get("items", []):
                    comment = item["snippet"]["topLevelComment"]["snippet"]
                    c_id = item["snippet"]["topLevelComment"]["id"]
                    author_id = comment["authorChannelId"]["value"]
                    author_name = comment["authorDisplayName"]
                    text = comment["textDisplay"]
                    
                    if self._is_already_handled(c_id) or self._is_risky(text): continue
                    
                    # 1. Intent Analysis
                    intent = self._analyze_intent(text, author_id)
                    rank = self.devotees.get(author_id, {}).get("rank", "NEW SOUL")
                    
                    # 2. Pin Check
                    if self._check_pin_worthiness(text, item):
                        self._save_pin_candidate(c_id, video_id, author_name, text)
                    
                    # 3. Reply Dispatch
                    if intent in ["SKIP", "TROLL", "SPAM"]: continue
                    
                    reply = self._generate_reply(text, author_name, intent, rank)
                    if reply:
                        self._dispatch_reply(item["id"], reply, c_id, video_id, author_id, intent, rank)
                        time.sleep(random.randint(20, 60)) # Stealth delay
                
                next_page_token = results.get("nextPageToken")
                if not next_page_token: break
                
            except Exception as e:
                self.logger.error(f"[ENGAGEMENT] Sweep Error: {e}")
                break

    def _analyze_intent(self, text: str, author_id: str) -> str:
        text = text.lower()
        if len(text) < 3: return "SKIP"
        if any(w in text for w in ["scam", "fake", "bad", "worst"]): return "TROLL"
        if author_id in self.devotees and self.devotees[author_id]['score'] > 50: return "VIP_FAN"
        if any(w in text for w in ["theory", "i think", "maybe", "shyad"]): return "THEORY"
        if "?" in text: return "QUESTION"
        if any(w in text for w in ["love", "best", "mazza", "🔥"]): return "PRAISE"
        return "NEUTRAL"

    def _generate_reply(self, text: str, author: str, intent: str, rank: str) -> Optional[str]:
        """Persona-aligned Hinglish Generation."""
        if rank in ["IMMORTAL OG", "LEGEND"]:
            return random.choice([f"OG viewer spotted! {author} bhai hamesha saath hai. 🔥", f"Legendary {author}! Tumne detail pakdi 😈"])
        
        prompts = {
            "THEORY": ["Ye theory interesting hai! 👀 Tumhe kya lagta hai, aage kya hoga?", "Good catch! Lore deeper hota ja raha hai. 😈"],
            "QUESTION": ["Mazza ayega jab Part 2 aayega. 😉 Wait karo!", "Sahi pakde ho! Hint: Check the thumbnail again. 👀"],
            "PRAISE": [f"Thanks {author}! Tum OG supporter ho. 🚀", "Shukriya bhai! Aise hi support karte raho. 🔥"],
            "VIP_FAN": ["Hamesha pehle aane ke liye shukriya! ❤️", "VIP response for a VIP fan. 🔥"]
        }
        options = prompts.get(intent, ["Thanks for watching! Batao kaisa laga?"])
        return random.choice(options)

    def _check_pin_worthiness(self, text: str, item: Dict) -> bool:
        likes = item["snippet"]["topLevelComment"]["snippet"].get("likeCount", 0)
        return likes > 5 or len(text) > 100 or "theory" in text.lower()

    def _is_risky(self, text: str) -> bool:
        risk_words = ["fck", "hate", "suicide", "kill", "abuse", "scam"]
        return any(w in text.lower() for w in risk_words)

    def _dispatch_reply(self, parent_id, text, c_id, v_id, a_id, intent, rank):
        try:
            self.youtube.comments().insert(
                part="snippet", body={"snippet": {"parentId": parent_id, "textOriginal": text}}
            ).execute()
            
            with self.lock:
                self.daily_replies += 1
                self._record_interaction(c_id, v_id, a_id, intent, text, rank)
                self._update_devotee(a_id, "Unknown")
            self._update_pulse(v_id, a_id)
            
        except Exception as e:
            self.logger.error(f"Reply Dispatch Failed: {e}")

    def _is_already_handled(self, comment_id: str) -> bool:
        with sqlite3.connect(self.vault_p) as conn:
            res = conn.execute("SELECT 1 FROM interactions WHERE comment_id=?", (comment_id,)).fetchone()
            return res is not None

    def _record_interaction(self, c_id, v_id, a_id, intent, reply, rank):
        with sqlite3.connect(self.vault_p) as conn:
            conn.execute("INSERT INTO interactions (comment_id, video_id, author_id, sentiment, reply_sent, ts, rank) VALUES (?,?,?,?,?,?,?)",
                         (c_id, v_id, a_id, intent, reply, datetime.now().isoformat(), rank))

    def _save_pin_candidate(self, c_id, v_id, name, text):
        with sqlite3.connect(self.vault_p) as conn:
            conn.execute("INSERT OR IGNORE INTO pin_candidates (comment_id, video_id, author_name, text, score) VALUES (?,?,?,?,?)",
                         (c_id, v_id, name, text, 0.0))

    def _update_devotee(self, author_id: str, name: str):
        stats = self.devotees.get(author_id, {"name": name, "score": 0, "rank": "NEW SOUL"})
        stats["score"] += 1
        if stats["score"] >= 100: stats["rank"] = "IMMORTAL OG"
        elif stats["score"] >= 50: stats["rank"] = "LEGEND"
        elif stats["score"] >= 20: stats["rank"] = "LOYALIST"
        elif stats["score"] >= 5: stats["rank"] = "RETURNING"
        
        self.devotees[author_id] = stats
        self._save_atomic_json(self.history_p, self.devotees)

    def _update_pulse(self, video_id, top_fan):
        data = {
            "active_video": video_id,
            "replies_today": self.daily_replies,
            "top_fan": top_fan,
            "timestamp": datetime.now().isoformat(),
            "status": "HEALTHY" if self.daily_replies < self.max_daily else "QUOTA_FULL"
        }
        self._save_atomic_json(self.pulse_p, data)

# Legacy compatibility alias
EntityCommenterV4 = EntityCommenter

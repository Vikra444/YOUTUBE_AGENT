"""
Titan-Engagement Director V5.7: TITAN CULT ULTIMATE Edition.
Date-based Quests, Fan Clans, and Auto-Scheduled Community Warfare.
"""
import os
import json
import logging
import time
import tempfile
import random
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any

# Sovereign Tier Integrations
from AI_ENGINE.ai_client import client as ai_router

class EngagementDirector:
    def __init__(self, logger, channel_id, credentials_path, community_dir):
        self.logger = logger
        self.channel_id = channel_id
        self.credentials_path = credentials_path
        self.community_dir = community_dir
        self.social_mem_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "MEMORY", "social")
        self.community_queue = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "MEMORY", "community_queue")
        
        # Permanent Memory Paths
        self.fans_p = os.path.join(self.social_mem_dir, "super_fans.json")
        self.ignore_p = os.path.join(self.social_mem_dir, "ignore_list.json")
        
        # Social State
        self.super_fans: Dict[str, Dict] = {} # user_id: {xp, clan, quests: {}}
        self.ignore_list: List[str] = []
        
        self._init_social_vault()
        self.persona = self._anchor_persona()
        
        # Metrics Telemetry
        self.metrics = {
            "total_replies": 0, "hearts_dispatched": 0, "clans_updated": 0,
            "community_queued": 0, "last_sweep": None
        }

    def _init_social_vault(self):
        os.makedirs(self.social_mem_dir, exist_ok=True)
        os.makedirs(self.community_queue, exist_ok=True)
        self._load_social_memory()

    def _load_social_memory(self):
        try:
            if os.path.exists(self.fans_p):
                with open(self.fans_p, "r", encoding="utf-8") as f: self.super_fans = json.load(f)
            if os.path.exists(self.ignore_p):
                with open(self.ignore_p, "r", encoding="utf-8") as f: self.ignore_list = json.load(f)
        except: self.logger.warning("[TITAN-SOCIAL] Vault Recovery Triggered.")

    def _save_social_memory(self):
        for path, data in [(self.fans_p, self.super_fans), (self.ignore_p, self.ignore_list)]:
            tmp_path = None
            try:
                fd, tmp_path = tempfile.mkstemp(dir=self.social_mem_dir)
                with os.fdopen(fd, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=4)
                os.replace(tmp_path, path)
            except: pass

    def _anchor_persona(self) -> Dict:
        is_horror = "khooni" in self.channel_id.lower()
        return {
            "name": "Titan Horror Overlord" if is_horror else "Celestial Mystery Architect",
            "clans": ["Shadow Clan", "Death Seekers"] if is_horror else ["Truth Seekers", "Mystery Knights"],
            "daily_quest": self._get_daily_quest_prompt()
        }

    def _get_daily_quest_prompt(self) -> str:
        day = datetime.now().strftime("%A")
        quests = {
            "Monday": "Comment twice to unlock the Shadow Vault.",
            "Friday": "Predict the next victim for Double XP.",
            "Sunday": "Ask a deep question for the Sunday Q&A."
        }
        return quests.get(day, "Support the Cult today for XP bonus.")

    def _process_evolution_titan(self, user_id: str, name: str, text: str):
        """TITAN Evolution: Clan Assignments, Quest Progress, and Toxicity Checks."""
        if user_id in self.ignore_list: return
        
        # Smart Toxicity Check
        if any(w in text.lower() for w in ["scam", "fake", "bad", "bakwas"]):
            self.logger.warning(f"[TITAN-SOCIAL] Toxicity detected for {user_id}. Ignoring.")
            return

        if user_id not in self.super_fans:
            self.super_fans[user_id] = {
                "name": name, "xp": 10, "level": 1, 
                "clan": random.choice(self.persona["clans"]),
                "last_active": datetime.now().isoformat()
            }
            return

        fan = self.super_fans[user_id]
        fan["xp"] += 15
        fan["last_active"] = datetime.now().isoformat()
        # Level Logic
        fan["level"] = int((fan["xp"] / 25)**0.5) + 1

    def run_loyalty_sweep(self, video_id: str, analysis: dict):
        """TITAN 6-Tier Engagement Loop."""
        self.logger.info(f"[TITAN] Starting {self.persona['name']} Sweep for {video_id}...")
        
        try:
            from ENGAGEMENT.entity_commenter import EntityCommenterV4
            commenter = EntityCommenterV4(self.credentials_path)
            
            p_config = f"""
            Persona: {self.persona['name']}
            Daily Quest: {self.persona['daily_quest']}
            Clans: {', '.join(self.persona['clans'])}
            Strategy: 
            - Mention Clan names in replies.
            - Reward high-sentiment (0.9+) with Heart Command.
            - Update users on their Quest progress.
            - Ignore toxic intent with cold silence.
            """
            
            commenter.run_engagement_loop(video_id, analysis, p_config)
            
            self.metrics["last_sweep"] = datetime.now().isoformat()
            self._save_social_memory()
            
        except Exception as e:
            self.logger.error(f"[TITAN] Loyalty Sweep Failed: {e}")

    def prepare_community_warfare(self, video_path: str, metadata: dict, analysis: dict) -> Dict:
        """Schedules Auto-Community Posts to the Queue."""
        topic = analysis.get("dominant_topic", "The Unknown")
        post = {
            "timestamp": datetime.now().isoformat(),
            "type": "POLL",
            "content": f"Agli video {topic} ke baare mein hai. Kaunse Clan ko intezaar hai?",
            "options": self.persona["clans"]
        }
        
        # Schedule Post (Write to Queue)
        post_id = f"post_{int(time.time())}.json"
        q_path = os.path.join(self.community_queue, post_id)
        
        with open(q_path, "w", encoding="utf-8") as f:
            json.dump(post, f, indent=4)
            
        self.metrics["community_queued"] += 1
        return post

    def get_social_metrics(self) -> Dict:
        return self.metrics

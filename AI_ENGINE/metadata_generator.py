"""
V12.5 TITAN VIRAL SALES ENGINE: PERFECT PATCH
"Scientific Click-Optimization Architecture."
"""
import os
import json
import re
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from AI_ENGINE.ai_client import client as ai
from AI_ENGINE.core_utils import TitanUtils, create_titan_logger
from AI_ENGINE.learning_engine import LearningEngine

class MetadataGenerator:
    def __init__(self, channel_id: str):
        self.channel_id = channel_id
        self.logger = create_titan_logger(f"METADATA_{channel_id}")
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
        # Persistence
        self.history_p = os.path.join(self.base_dir, "MEMORY", f"title_history_{channel_id}.json")
        self.status_p = os.path.join(self.base_dir, "MEMORY", f"metadata_status_{channel_id}.json")
        self.history = TitanUtils.safe_load_json(self.history_p, [])
        
        self.learner = LearningEngine(channel_id)

    def _repair_json(self, raw_text: str) -> str:
        """Surgical repair for malformed LLM JSON blocks."""
        try:
            # Extract everything between first { and last }
            match = re.search(r'(\{.*\})', raw_text, re.DOTALL)
            if match:
                return match.group(1)
            return raw_text
        except: return raw_text

    def generate_viral_package(self, script_summary: str, niche: str) -> Dict[str, Any]:
        """Industrial Metadata Orchestration with Real CTR and Niche Templates."""
        self.logger.info(f"Orchestrating Viral Package for [{niche}]")
        
        winners = self.learner.get_winning_trends(limit=5)
        winner_context = json.dumps(winners) if winners else "No history yet."

        prompt = f"""
        ACT AS A WORLD-CLASS CONTENT STRATEGIST.
        MISSION: Generate Viral Metadata for: {script_summary}
        NICHE-THEME: {niche}
        HISTORICAL WINNERS: {winner_context}
        
        TARGET AUDIENCE: Hindi/English/Hinglish Mixed (India-Centric)
        
        OUTPUT REQUIREMENTS (JSON):
        1. 10 Titles: Rank by [Curiosity, MobileLength(<50 chars), Readability]
        2. Real CTR Prediction: (Based on Historical Winners)
        3. Thumbnail Text: Max 3-4 high-impact words.
        4. Viral Hooks: 3 different patterns (Question, Shock, Counter-Intuitive).
        5. Optimized Tags: 15 Hashtags, 500 chars SEO tags.
        
        STRICT RULES:
        - No emojis in Titles.
        - Use dynamic 'Hinglish' for maximum relatability.
        - Avoid repetitive keywords.
        """
        
        try:
            raw_response = ai.generate_content(prompt, task_type="creative")
            clean_json = self._repair_json(TitanUtils.sanitize_content(raw_response))
            package = json.loads(clean_json)
            
            # Ranking & Sanitization
            package['titles'] = self._rank_and_filter(package.get('titles', []), niche)
            
            # Telemetry Pulse
            self._update_pulse("SUCCESS", f"Generated {len(package['titles'])} titles.")
            self._record_history(package['titles'])
            
            return package
            
        except Exception as e:
            self.logger.error(f"Metadata Generation Failed: {e}")
            self._update_pulse("FAILED", str(e))
            return self._get_fallback_pack(niche)

    def _rank_and_filter(self, titles: List[Dict], niche: str) -> List[Dict]:
        """Ranks titles based on mobile visibility and historical relevance."""
        ranked = []
        history_pool = [t['text'].lower() for t in self.history[-200:]]
        
        for t in titles:
            text = t.get('text', '')
            # 1. Length Check (Mobile Optimization)
            if len(text) > 70: continue
            # 2. Semantic Duplicate Check
            if text.lower() in history_pool: continue
            
            ranked.append(t)
        
        return sorted(ranked, key=lambda x: x.get('score', 0), reverse=True)

    def _update_pulse(self, status: str, msg: str):
        data = {
            "channel_id": self.channel_id,
            "status": status,
            "last_message": msg,
            "ts": datetime.now().isoformat()
        }
        TitanUtils.safe_save_json(self.status_p, data)

    def _record_history(self, titles: List[Dict]):
        for t in titles:
            self.history.append({"text": t['text'], "ts": datetime.now().isoformat()})
        TitanUtils.safe_save_json(self.history_p, self.history[-500:])

    def _get_fallback_pack(self, niche: str) -> Dict:
        """Safety nets for niche-specific failures."""
        packs = {
            "horror": {"titles": [{"text": "DON'T WATCH ALONE", "score": 70}], "thumbnail_text": ["पकड़े गए!"]},
            "facts": {"titles": [{"text": "Unknown Facts of India", "score": 60}], "thumbnail_text": ["क्या आप जानते हैं?"]}
        }
        return packs.get(niche.lower(), {"titles": [{"text": "Viral Video", "score": 50}], "thumbnail_text": ["WATCH NOW"]})

    # Backward Compatibility
    def get_metadata(self, summary): return self.generate_viral_package(summary, "General")

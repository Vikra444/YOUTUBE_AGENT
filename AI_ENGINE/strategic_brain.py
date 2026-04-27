"""
V30.5 TITAN DOMINANCE CORE: GODPATCH
"Empire Management through Mathematical Supremacy."
"""
import os
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from AI_ENGINE.ai_client import client as ai
from AI_ENGINE.core_utils import TitanUtils, create_titan_logger
from AI_ENGINE.decision_optimizer import DecisionOptimizer

class StrategicBrain:
    def __init__(self):
        self.logger = create_titan_logger("STRATEGIC_CORE_V30.5")
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
        # Empire Telemetry Paths
        self.empire_p = os.path.join(self.base_dir, "MEMORY", "empire_dominance.json")
        self.kpi_p = os.path.join(self.base_dir, "MEMORY", "empire_kpi.json")
        self.daily_p = os.path.join(self.base_dir, "MEMORY", "daily_strategy.json")
        
        self.dominance_data = TitanUtils.safe_load_json(self.empire_p, {"niches": {}, "channels": {}})
        self.decision_engine = DecisionOptimizer("EMPIRE_WIDE")

    def ingest_channel_performance(self, channel_id: str, analytics: Dict):
        """Industrial ingestion of real-time performance data."""
        views_7d = analytics.get('views_7d', 0)
        views_30d = analytics.get('views_30d', 1)
        
        # Momentum Score: Ratio of weekly growth vs monthly average
        momentum = (views_7d / (views_30d / 4)) if views_30d > 0 else 1.0
        
        self.dominance_data["channels"][channel_id] = {
            "momentum": momentum,
            "total_views": analytics.get('total_views', 0),
            "revenue_est": analytics.get('revenue', 0.0),
            "state": self._determine_channel_state(momentum, analytics.get('last_upload_days', 0)),
            "last_seen": datetime.now().isoformat()
        }
        self._persist()

    def _determine_channel_state(self, momentum: float, idle_days: int) -> str:
        if idle_days > 30: return "DEAD_ZONE"
        if momentum > 1.5: return "HYPER_GROWTH"
        if momentum > 1.0: return "STABLE"
        return "STAGNANT"

    def run_blue_ocean_scan(self) -> List[str]:
        """Detects untapped niches with high viral potential via AI scan."""
        try:
            prompt = """
            You are a YouTube niche analyst. Based on trending India-centric content patterns,
            identify 5 UNTAPPED sub-niches with HIGH viral potential (Horror, Facts, Crime, etc).
            Return ONLY a JSON array of niche names. Example: ["AI_HORROR", "SPACE_FACTS"]
            """
            raw = ai.generate_content(prompt, system="Niche Scout Active.", task_type="fast")
            cleaned = TitanUtils.sanitize_content(raw)
            import re
            match = re.search(r'\[.*?\]', cleaned, re.DOTALL)
            if match:
                return json.loads(match.group(0))
        except Exception as e:
            self.logger.warning(f"Blue Ocean AI Scan failed, using defaults: {e}")
        return ["AI_HORROR", "SPACE_MINUTES", "FINANCE_CRIME", "TRUE_PARANORMAL", "VILLAGE_LEGENDS"]

    def generate_tactical_strategy(self, timeframe: str = "DAILY") -> Dict[str, Any]:
        """Generates Daily/Weekly recommendations for the Empire."""
        self.logger.info(f"Generating {timeframe} Tactical Strategy...")
        
        # Scalable Summary logic
        summary = self._summarize_empire_state()
        
        prompt = f"""
        ACT AS THE CHIEF OPERATIONS OFFICER. TIMEFRAME: {timeframe}
        EMPIRE SUMMARY: {summary}
        BLUE OCEANS: {json.dumps(self.run_blue_ocean_scan())}
        
        TASK:
        1. Identify TOP 3 CHANNELS for immediate resource boost.
        2. Identify 1 CHANNEL for possible shutdown/pivot.
        3. Recommend UPLOAD FREQUENCY for the next {timeframe}.
        4. Trigger LAUNCH RECOMMENDATIONS for specific topics.
        
        FORMAT: JSON ONLY.
        """
        
        try:
            raw = ai.generate_content(prompt, system="Strategic Dominance Core V30.5 Active.")
            strategy = json.loads(TitanUtils.sanitize_content(raw))
            strategy["ts"] = datetime.now().isoformat()
            
            save_path = self.daily_p if timeframe == "DAILY" else self.daily_p.replace("daily", "weekly")
            TitanUtils.safe_save_json(save_path, strategy)
            self._update_kpi(strategy)
            
            return strategy
        except Exception as e:
            self.logger.error(f"Strategy Generation Failed: {e}")
            return {"error": str(e)}

    def _summarize_empire_state(self) -> str:
        """Scalable summary to fit within prompt limits."""
        channels = self.dominance_data.get("channels", {})
        total_views = sum(c.get('total_views', 0) for c in channels.values())
        hyper_growth_count = len([c for c in channels.values() if c.get('state') == "HYPER_GROWTH"])
        return f"Empire with {len(channels)} channels. Total Views: {total_views}. Hyper-Growth Channels: {hyper_growth_count}."

    def _persist(self):
        TitanUtils.safe_save_json(self.empire_p, self.dominance_data)

    def _update_kpi(self, strategy: Dict):
        kpi = {
            "empire_momentum": sum(c.get('momentum', 0) for c in self.dominance_data["channels"].values()) / max(1, len(self.dominance_data["channels"])),
            "active_channels": len(self.dominance_data["channels"]),
            "top_recommendation": strategy.get('top_recommendation', "N/A"),
            "ts": datetime.now().isoformat()
        }
        TitanUtils.safe_save_json(self.kpi_p, kpi)

    # Backward Compatibility
    def analyze(self, data): return self.ingest_channel_performance(data.get('channel_id'), data)

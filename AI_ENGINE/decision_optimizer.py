"""
V10.1 TITAN DECISION CORE: PERFECT PATCH
"Hybrid AI-Mathematical Governance."
"""
import os
import json
import logging
import threading
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from AI_ENGINE.ai_client import client as ai
from AI_ENGINE.core_utils import TitanUtils, create_titan_logger
from AI_ENGINE.learning_engine import LearningEngine

class DecisionOptimizer:
    def __init__(self, channel_id: str, goal_mode: str = "GROWTH"):
        self.channel_id = channel_id
        self.goal_mode = goal_mode # GROWTH, REVENUE, SAFE, DOMINATION, WAR_MODE, REVIVE
        self.logger = create_titan_logger(f"DECISION_V10.1_{channel_id}")
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
        # Paths
        self.log_p = os.path.join(self.base_dir, "MEMORY", f"decision_log_{channel_id}.json")
        self.status_p = os.path.join(self.base_dir, "MEMORY", f"decision_status_{channel_id}.json")
        self.title_history_p = os.path.join(self.base_dir, "MEMORY", f"title_history_{channel_id}.json")
        
        self.learner = LearningEngine(channel_id)
        self.weights = {"roi": 0.25, "history": 0.20, "viral": 0.20, "competition": 0.15, "effort": 0.10, "risk": 0.10}

    def _calculate_similarity(self, s1: str, s2: str) -> float:
        """Token Sort Ratio Logic for Cannibalization Detection."""
        def get_tokens(s): return sorted(set(s.lower().split()))
        t1, t2 = get_tokens(s1), get_tokens(s2)
        if not t1 or not t2: return 0.0
        intersect = set(t1).intersection(set(t2))
        return (2.0 * len(intersect)) / (len(t1) + len(t2))

    def _get_historical_context(self) -> List[Dict]:
        """Auto-detect LearningEngine API version."""
        if hasattr(self.learner, 'get_winning_trends'):
            return self.learner.get_winning_trends(limit=10)
        elif hasattr(self.learner, 'get_winning_patterns'):
            return self.learner.get_winning_patterns(limit=10)
        return []

    def _calculate_deterministic_score(self, c: Dict) -> float:
        """Surgical Weighted Math Engine."""
        score = (
            c.get('roi_potential', 50) * self.weights['roi'] +
            c.get('history_score', 50) * self.weights['history'] +
            c.get('viral_score', 50) * self.weights['viral'] +
            (100 - c.get('competition_level', 50)) * self.weights['competition'] +
            (100 - c.get('effort_score', 50)) * self.weights['effort'] +
            (100 - c.get('risk_score', 0)) * self.weights['risk']
        )
        # Apply Goal Mode Multipliers
        if self.goal_mode == "WAR_MODE": score *= 1.2 if c.get('viral_score', 0) > 70 else 0.8
        elif self.goal_mode == "SAFE": score *= 1.5 if c.get('risk_score', 0) < 10 else 0.5
        return score

    def optimize_production_plan(self, candidates: List[Dict]) -> Dict[str, Any]:
        """Hybrid Orchestration: AI Reason + Mathematical Logic."""
        self.logger.info(f"Orchestrating V10.1 Plan | Mode: {self.goal_mode}")
        
        # 1. Deterministic Pre-Scoring
        for c in candidates:
            c['math_score'] = self._calculate_deterministic_score(c)
        
        candidates = sorted(candidates, key=lambda x: x['math_score'], reverse=True)
        winners = self._get_historical_context()

        # 2. AI Strategic Layer
        prompt = f"""
        ACT AS THE CHIEF STRATEGY OFFICER. MODE: {self.goal_mode}
        CANDIDATES (Math Ranked): {json.dumps(candidates[:5])}
        PAST WINNERS: {json.dumps(winners)}
        
        TASK:
        1. Select PRIMARY, BACKUP, SAFE, EXPERIMENTAL.
        2. Detect Title Cannibalization.
        3. Assign Final Decision Score.
        
        FORMAT: JSON ONLY.
        """
        
        try:
            raw = ai.generate_content(prompt, system="Decision Core V10.1 Active.")
            plan = json.loads(TitanUtils.sanitize_content(raw))
            plan["source"] = "AI_HYBRID"
        except Exception as e:
            self.logger.warning(f"AI Layer Failed: {e}. Falling back to Mathematical Core.")
            plan = {
                "primary_id": candidates[0].get('id'),
                "backup_id": candidates[1].get('id') if len(candidates) > 1 else "NONE",
                "source": "DETERMINISTIC_MATH",
                "reasoning": "Fallback due to AI provider timeout."
            }

        plan["ts"] = datetime.now().isoformat()
        self._update_telemetry(plan)
        return plan

    def _update_telemetry(self, plan: Dict):
        status = {
            "channel_id": self.channel_id,
            "goal": self.goal_mode,
            "engine": plan.get('source'),
            "primary": plan.get('primary_id'),
            "ts": datetime.now().isoformat()
        }
        TitanUtils.safe_save_json(self.status_p, status)

    def choose_best(self, candidates): return self.optimize_production_plan(candidates)

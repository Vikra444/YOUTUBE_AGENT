"""
V10.5 TITAN SELF EVOLUTION ENGINE: PERFECT PATCH
"Self-Aware Intelligence with Temporal Decay."
"""
import os
import json
import sqlite3
import logging
import math
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from AI_ENGINE.core_utils import TitanUtils, create_titan_logger

class LearningEngine:
    def __init__(self, channel_id: str):
        self.channel_id = channel_id
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.logger = create_titan_logger(f"EVOLUTION_{channel_id}")
        
        # Paths
        self.brain_p = os.path.join(self.base_dir, "MEMORY", "evolution_vault.db")
        self.status_p = os.path.join(self.base_dir, "MEMORY", f"learning_status_{channel_id}.json")
        
        os.makedirs(os.path.dirname(self.brain_p), exist_ok=True)
        self._init_vault()

    def _init_vault(self):
        """Initialize High-Performance Vault with Optimized Indices."""
        with sqlite3.connect(self.brain_p, timeout=30) as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            
            # Master DNA Table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS dna_memory (
                    pattern_id TEXT, channel_id TEXT, type TEXT, 
                    score REAL, confidence INTEGER DEFAULT 1,
                    views INTEGER, ctr REAL, retention REAL, velocity REAL,
                    last_seen TEXT, metadata TEXT,
                    PRIMARY KEY(pattern_id, channel_id)
                )
            """)
            
            # Optimized Indices for Fast Retrieval
            conn.execute("CREATE INDEX IF NOT EXISTS idx_dna_score ON dna_memory (score DESC)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_dna_channel ON dna_memory (channel_id)")
            
            # Blacklist with Confidence
            conn.execute("""
                CREATE TABLE IF NOT EXISTS dna_blacklist (
                    pattern TEXT PRIMARY KEY, failure_count INTEGER, reason TEXT, ts TEXT
                )
            """)

    def _calculate_evolution_score(self, data: Dict) -> float:
        """Advanced Formula: CTR(30%) + Retention(40%) + Velocity(30%) with Decay."""
        ctr = float(data.get('ctr', 0.0))
        retention = float(data.get('retention', 0.0))
        velocity = float(data.get('velocity', 1.0)) # Views per hour
        
        # Base Score
        score = (ctr * 3.0) + (retention * 4.0) + (math.log10(velocity + 1) * 3.0)
        
        # Temporal Decay: 10% reduction every 7 days
        last_seen = datetime.fromisoformat(data.get('last_seen', datetime.now().isoformat()))
        days_old = (datetime.now() - last_seen).days
        decay_factor = 0.9 ** (days_old / 7)
        
        return score * decay_factor

    @TitanUtils.retry(max_retries=3)
    def ingest_batch_performance(self, analytics_batch: List[Dict]):
        """Industrial Batch Ingestion with Anomaly Detection."""
        with sqlite3.connect(self.brain_p) as conn:
            for item in analytics_batch:
                p_id = item.get('video_id')
                # Anomaly Detection: Skip extreme outliers that might be bot views
                if item.get('ctr', 0) > 50.0: continue 

                item['last_seen'] = datetime.now().isoformat()
                score = self._calculate_evolution_score(item)
                
                conn.execute("""
                    INSERT INTO dna_memory (pattern_id, channel_id, type, score, views, ctr, retention, velocity, last_seen)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(pattern_id, channel_id) DO UPDATE SET
                    confidence = confidence + 1,
                    score = (score + excluded.score) / 2,
                    views = views + excluded.views,
                    last_seen = excluded.last_seen
                """, (p_id, self.channel_id, 'video', score, item.get('views', 0), 
                      item.get('ctr', 0), item.get('retention', 0), item.get('velocity', 0), item['last_seen']))
                
                # Check for failure patterns
                if item.get('ctr', 0) < 1.0 and item.get('views', 0) > 200:
                    self._update_blacklist_confidence(p_id, "Low CTR Anomaly")

        self._update_status(f"Batch Processed: {len(analytics_batch)} items")

    def _update_blacklist_confidence(self, pattern: str, reason: str):
        """Only blacklist after repeated failures (Confidence-based)."""
        with sqlite3.connect(self.brain_p) as conn:
            conn.execute("""
                INSERT INTO dna_blacklist (pattern, failure_count, reason, ts)
                VALUES (?, 1, ?, ?)
                ON CONFLICT(pattern) DO UPDATE SET
                failure_count = failure_count + 1,
                ts = excluded.ts
            """, (pattern, reason, datetime.now().isoformat()))

    def get_winning_trends(self, limit: int = 5) -> List[Dict]:
        """Rising Trend Detector: High score + High confidence."""
        with sqlite3.connect(self.brain_p) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT * FROM dna_memory 
                WHERE channel_id = ? AND pattern_id NOT IN (SELECT pattern FROM dna_blacklist WHERE failure_count > 2)
                ORDER BY score DESC, confidence DESC LIMIT ?
            """, (self.channel_id, limit)).fetchall()
            return [dict(r) for r in rows]

    def _update_status(self, msg: str):
        data = {
            "channel_id": self.channel_id,
            "engine_state": "OPTIMIZED",
            "last_action": msg,
            "ts": datetime.now().isoformat()
        }
        TitanUtils.safe_save_json(self.status_p, data)

    # Backward Compatibility
    def learn(self, data): self.ingest_batch_performance([data])
    def get_winners(self): return self.get_winning_trends()

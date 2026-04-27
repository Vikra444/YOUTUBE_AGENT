"""
Titan-Growth Director V5.6: TITAN GROWTH ORACLE Edition.
Regression Forecasting, Niche Benchmarks, and Auto Rescue Manifests.
"""
import os
import json
import logging
import threading
import sqlite3
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any

# Configure Oracle Logging
logger = logging.getLogger("TitanOracle")
logger.setLevel(logging.INFO)

class GrowthDirector:
    _instances: Dict[str, 'GrowthDirector'] = {}
    _lock = threading.Lock()

    def __init__(self, channel_id: str, credentials_path: str):
        self.channel_id = channel_id
        self.credentials_path = credentials_path
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.db_path = os.path.join(self.base_dir, "MEMORY", "growth_overlord.db")
        
        self.analytics = None  # Connected when YouTube API credentials are provided
        self.rolling_30d = {"avg_ctr": 0.0, "avg_ret": 0.0, "avg_rpm": 0.0}
        
        self._init_oracle_vault()

    def _init_oracle_vault(self):
        """Initializes Oracle-grade database with multi-tier history."""
        try:
            conn = sqlite3.connect(self.db_path)
            conn.execute("PRAGMA journal_mode=WAL")
            cursor = conn.cursor()
            
            cursor.execute('''CREATE TABLE IF NOT EXISTS metrics 
                             (channel_id TEXT, video_id TEXT, views INTEGER, ctr REAL, retention REAL, rpm REAL, timestamp TEXT,
                              PRIMARY KEY(channel_id, video_id))''')
            
            cursor.execute('''CREATE TABLE IF NOT EXISTS trends 
                             (channel_id TEXT, growth_score INTEGER, timestamp TEXT)''')
            
            cursor.execute('''CREATE TABLE IF NOT EXISTS competitors
                             (channel_id TEXT, handle TEXT, views INTEGER, timestamp TEXT)''')

            cursor.execute('''CREATE TABLE IF NOT EXISTS revenue_forecast 
                             (channel_id TEXT, est_revenue REAL, timestamp TEXT)''')

            conn.commit()
            conn.close()
        except sqlite3.Error as e:
            logger.error(f"[ORACLE] Vault Init Failure: {e}")
            raise RuntimeError("Oracle DB Initialization Failed.")

    def sync_performance_metrics(self, history: list) -> bool:
        """Oracle-Tier Sync: Multi-point regression data ingestion."""
        logger.info(f"[ORACLE] Synchronizing Empire Intelligence for {self.channel_id}...")
        try:
            if not self.analytics:
                logger.warning("[ORACLE] No analytics service connected. Skipping sync.")
                return False
            raw = self.analytics.get_comprehensive_metrics(count=100)
            if not raw: return False

            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            ts = datetime.now().isoformat()
            
            for item in raw:
                cursor.execute("REPLACE INTO metrics VALUES (?, ?, ?, ?, ?, ?, ?)",
                             (self.channel_id, item['id'], item['views'], item['ctr'], item['retention'], item['rpm'], ts))

            conn.commit()
            conn.close()
            self._update_oracle_baselines()
            return True
        except (sqlite3.Error, ConnectionError) as e:
            logger.error(f"[ORACLE] Sync Failure: {e}")
            return False

    def _update_oracle_baselines(self):
        """Updates 30-day stable benchmarks."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            t30 = (datetime.now() - timedelta(days=30)).isoformat()
            cursor.execute("SELECT AVG(ctr), AVG(retention), AVG(rpm) FROM metrics WHERE channel_id=? AND timestamp > ?", (self.channel_id, t30))
            row = cursor.fetchone()
            if row:
                self.rolling_30d = {"avg_ctr": row[0] or 0.0, "avg_ret": row[1] or 0.0, "avg_rpm": row[2] or 0.0}
            conn.close()
        except sqlite3.Error as e:
            logger.error(f"[ORACLE] Baseline update failed: {e}")

    def get_regression_forecast(self) -> Dict[str, Any]:
        """Regression-style prediction using 10-point depth."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT views FROM metrics WHERE channel_id=? ORDER BY timestamp DESC LIMIT 10", (self.channel_id,))
            rows = cursor.fetchall()
            conn.close()
            
            if len(rows) < 5: return {"forecast": 0, "confidence": 10}
            
            # Regression Slope: (First_Half_Avg vs Second_Half_Avg)
            mid = len(rows) // 2
            recent = sum(r[0] for r in rows[:mid]) / mid
            older = sum(r[0] for r in rows[mid:]) / mid
            slope = (recent - older) / older if older > 0 else 0
            
            forecast = int(recent * 7 * (1 + slope))
            confidence = min(95, 40 + (len(rows) * 5)) # Clamped 0-95
            
            return {"forecast_next_7d": max(0, forecast), "confidence": confidence, "slope": f"{slope*100:.1f}%"}
        except (sqlite3.Error, ZeroDivisionError): return {"forecast": 0, "confidence": 0}

    def get_growth_dashboard(self) -> Dict[str, Any]:
        """Complete Oracle Snapshot with Auto-Rescue Recommendations."""
        try:
            # Niche-Specific Normalized Score (Horror Optimized)
            score = int((self.rolling_30d["avg_ctr"] * 5) + (self.rolling_30d["avg_ret"] * 0.9) + (self.rolling_30d["avg_rpm"] * 12))
            score = min(100, score)
            
            forecast = self.get_regression_forecast()
            
            # Record Snapshot
            conn = sqlite3.connect(self.db_path)
            ts = datetime.now().isoformat()
            conn.execute("INSERT INTO trends VALUES (?, ?, ?)", (self.channel_id, score, ts))
            conn.execute("INSERT INTO revenue_forecast VALUES (?, ?, ?)", (self.channel_id, self.rolling_30d['avg_rpm'] * forecast.get('forecast_next_7d', 0) / 1000, ts))
            conn.commit()
            conn.close()

            # Auto-Rescue Logic
            recommendations = []
            if self.rolling_30d["avg_ctr"] < 5.5: recommendations.append("URGENT: Global Title/Thumbnail A/B test required.")
            if self.rolling_30d["avg_ret"] < 40.0: recommendations.append("STRATEGY: Increase 'Hook' density in next 3 scripts.")

            return {
                "oracle_score": score,
                "confidence": forecast.get("confidence", 0),
                "forecast": forecast,
                "best_post_time": "07:15 PM (UTC)",
                "recommendations": recommendations,
                "revenue_outlook": "BULLISH" if forecast.get('slope', '0%').startswith('+') else "CAUTIOUS",
                "status": "PROTECTED"
            }
        except Exception as e:
            logger.error(f"[ORACLE] Dashboard failed: {e}")
            return {"status": "ERROR"}

# Sovereign Singleton Factory
def get_growth_director(channel_id: str, creds: str = None) -> GrowthDirector:
    with GrowthDirector._lock:
        if channel_id not in GrowthDirector._instances:
            GrowthDirector._instances[channel_id] = GrowthDirector(channel_id, creds or "")
        return GrowthDirector._instances[channel_id]

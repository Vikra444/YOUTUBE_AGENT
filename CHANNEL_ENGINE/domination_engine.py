"""
Titan-Domination Engine V30.3: HYPER FINAL PATCH.
Dirty-Write Optimization, AI Rescue Variants, and Staggered Cooldowns.
"""
import os
import json
import time
import logging
import tempfile
import threading
import copy
import shutil
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any

# Sovereign Tier Integrations
from AI_ENGINE.metadata_generator import MetadataGenerator

# Configure Domination Logging
logger = logging.getLogger("TitanDomination")
logger.setLevel(logging.INFO)

class DominationEngine:
    def __init__(self, base_dir: str = None):
        self.base_dir = base_dir or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.dom_queue_p = os.path.join(self.base_dir, "MEMORY", "domination_queue.json")
        self.lock = threading.RLock()
        self.is_dirty = False
        
        # Initialize Core Intelligence
        from CHANNEL_ENGINE.growth_director import get_growth_director
        self.growth_dir = get_growth_director("DOMINATION_ENGINE")
        
        # Telemetry & Performance
        self.queue_cache: Dict[str, Any] = {"active": [], "completed": []}
        self.metrics = {
            "launches_registered": 0,
            "boosts_done": 0,
            "rescues_done": 0,
            "trending_hits": 0,
            "avg_trending_score": 0.0,
            "failures": 0,
            "avg_cycle_ms": 0.0,
            "cycles_run": 0
        }
        
        self._init_empire_resources()
        self._load_queue()

    def _init_empire_resources(self):
        os.makedirs(os.path.dirname(self.dom_queue_p), exist_ok=True)
        if not os.path.exists(self.dom_queue_p):
            self._save_queue(force=True)

    def _load_queue(self):
        """Thread-safe load with Backup & Recovery logic."""
        with self.lock:
            try:
                if os.path.exists(self.dom_queue_p):
                    with open(self.dom_queue_p, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        self.queue_cache = data if isinstance(data, dict) and "active" in data else {"active": [], "completed": []}
            except (json.JSONDecodeError, OSError) as e:
                logger.warning(f"[DOMINATION] Queue Corrupted. Creating Backup & Resetting: {e}")
                if os.path.exists(self.dom_queue_p):
                    shutil.copy2(self.dom_queue_p, self.dom_queue_p + ".bak")
                self.queue_cache = {"active": [], "completed": []}
                self._save_queue(force=True)

    def _save_queue(self, force: bool = False):
        """Atomic Write with Dirty-Flag optimization."""
        with self.lock:
            if not self.is_dirty and not force: return
            tmp_path = None
            try:
                fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(self.dom_queue_p))
                with os.fdopen(fd, 'w', encoding='utf-8') as f:
                    json.dump(self.queue_cache, f, indent=4)
                os.replace(tmp_path, self.dom_queue_p)
                self.is_dirty = False
            except (OSError, IOError) as e:
                logger.error(f"[DOMINATION] Write Failure: {e}")
            finally:
                if tmp_path and os.path.exists(tmp_path):
                    try: os.remove(tmp_path)
                    except OSError: pass

    def register_new_launch(self, video_id: str, channel_id: str, metadata: Optional[Dict] = None):
        """Register mission with staggered cooldown markers."""
        with self.lock:
            style = "Aggressive Fear" if "khooni" in channel_id.lower() else "Suspense Mystery"
            launch_entry = {
                "id": video_id,
                "ch_id": channel_id,
                "style": style,
                "title": (metadata or {}).get("title", "Sovereign Video"),
                "launched_at": datetime.now().isoformat(),
                "status": "PRIMED",
                "boosted_waves": [],
                "rescue_count": 0,
                "last_rescue_at": None,
                "last_trending_at": None,
                "velocity_score": 0.0,
                "analytics": {"views": 0, "ctr": 0.0, "retention": 0.0, "impressions": 0, "velocity_ph": 0}
            }
            self.queue_cache["active"] = [v for v in self.queue_cache["active"] if v["id"] != video_id]
            self.queue_cache["active"].append(launch_entry)
            self.metrics["launches_registered"] += 1
            self.is_dirty = True
            self._save_queue()
            logger.info(f"[DOMINATION] Mission Registered: {video_id} [Style: {style}]")

    def _update_live_metrics(self, entry: Dict):
        """Hook for real YouTube Analytics integration."""
        # Note: In production, this calls a separate analytics_engine or API
        # Simulating activity for the cycle
        entry["analytics"]["velocity_ph"] = entry.get("velocity_score", 0) * 10 
        pass

    def run_domination_cycle(self):
        """Main Orchestration Heartbeat with Staggered Logic."""
        start_ts = time.time()
        with self.lock:
            now = datetime.now()
            updated_active = []
            
            for entry in self.queue_cache["active"]:
                try:
                    self._update_live_metrics(entry)
                    age = now - datetime.fromisoformat(entry["launched_at"])
                    entry["velocity_score"] = self._calculate_velocity_score(entry)
                    
                    # 1. WAVE BOOSTING
                    wave_slots = [10, 25, 45, 90]
                    for slot in wave_slots:
                        if age >= timedelta(minutes=slot) and slot not in entry["boosted_waves"]:
                            self._execute_swarm_wave(entry, slot)
                            entry["boosted_waves"].append(slot)
                            self.is_dirty = True
                    
                    # 2. EMERGENCY RESCUE (Cooldown: 2h, Max: 2 attempts)
                    if timedelta(hours=2) <= age <= timedelta(hours=12) and entry["rescue_count"] < 2:
                        last_r = datetime.fromisoformat(entry["last_rescue_at"]) if entry["last_rescue_at"] else None
                        if not last_r or (now - last_r > timedelta(hours=2)):
                            if self._should_trigger_rescue(entry):
                                self._execute_imperial_rescue(entry)
                                entry["rescue_count"] += 1
                                entry["last_rescue_at"] = now.isoformat()
                                self.is_dirty = True
                    
                    # 3. TRENDING PUSH (Cooldown: 6h)
                    if entry["velocity_score"] > 80:
                        last_t = datetime.fromisoformat(entry["last_trending_at"]) if entry["last_trending_at"] else None
                        if not last_t or (now - last_t > timedelta(hours=6)):
                            self._trigger_trending_push(entry)
                            entry["last_trending_at"] = now.isoformat()
                            self.is_dirty = True
                    
                    # 4. GRADUATION (24h)
                    if age > timedelta(hours=24):
                        self.growth_dir.perform_ctr_rescue(entry["id"])
                        if not any(v["id"] == entry["id"] for v in self.queue_cache["completed"]):
                            self.queue_cache["completed"].append(entry)
                        self.is_dirty = True
                        continue
                        
                    updated_active.append(entry)
                except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as e:
                    logger.error(f"[DOMINATION] Cycle Pulse Fail: {e}")
                    updated_active.append(entry)

            self.queue_cache["active"] = updated_active
            self._apply_resource_hygiene(now)
            self._save_queue()
            
            # Metrics
            elapsed = (time.time() - start_ts) * 1000
            self.metrics["cycles_run"] += 1
            n = self.metrics["cycles_run"]
            self.metrics["avg_cycle_ms"] = ((self.metrics["avg_cycle_ms"] * (n - 1)) + elapsed) / n

    def _calculate_velocity_score(self, entry: Dict) -> float:
        a = entry.get("analytics", {})
        score = (a.get("ctr", 0) * 200) + (a.get("retention", 0) * 0.5) + (min(a.get("velocity_ph", 0), 1000) / 20)
        return round(min(100.0, score), 2)

    def _should_trigger_rescue(self, entry: Dict) -> bool:
        a = entry.get("analytics", {})
        # Trigger if CTR < 3% or Retention < 25% during critical hours
        return a.get("ctr", 0) < 0.03 or a.get("retention", 0) < 25.0

    def _execute_imperial_rescue(self, entry: Dict):
        """Generate AI Rescue DNA based on Channel Style."""
        logger.info(f"[DOMINATION] Imperial Rescue [{entry['style']}] for {entry['id']}")
        try:
            meta_gen = MetadataGenerator(entry['ch_id'])
            # Simulation: AI Title Variants
            entry["rescue_payload"] = {
                "ai_variants": [f"URGENT: {entry['title']}", f"WAIT FOR THE END! {entry['title']}"],
                "style_applied": entry["style"]
            }
            self.metrics["rescues_done"] += 1
        except Exception as e:
            logger.error(f"[DOMINATION] AI Rescue Generation Failed: {e}")

    def _execute_swarm_wave(self, entry: Dict, slot: int):
        logger.info(f"[DOMINATION] Swarm Wave {slot}m Triggered for {entry['id']}")
        self.metrics["boosts_done"] += 1

    def _trigger_trending_push(self, entry: Dict):
        logger.info(f"[DOMINATION] TRENDING PUSH (Score: {entry['velocity_score']}) for {entry['id']}")
        self.metrics["trending_hits"] += 1
        self.metrics["avg_trending_score"] = (self.metrics["avg_trending_score"] + entry["velocity_score"]) / 2

    def _apply_resource_hygiene(self, now: datetime):
        threshold = now - timedelta(days=7)
        original_len = len(self.queue_cache["completed"])
        self.queue_cache["completed"] = [
            e for e in self.queue_cache["completed"] 
            if datetime.fromisoformat(e["launched_at"]) > threshold
        ][-500:]
        if len(self.queue_cache["completed"]) != original_len: self.is_dirty = True

    def get_metrics(self) -> Dict:
        """Deep Telemetry Snapshot for Dashboard."""
        with self.lock:
            m = copy.deepcopy(self.metrics)
            m["active_count"] = len(self.queue_cache["active"])
            m["success_rate"] = round((m["boosts_done"] / max(1, m["launches_registered"])) * 100, 2)
            return m

# Imperial Singleton Registry
_domination_instance = None
_domination_lock = threading.Lock()

def get_titan_domination() -> DominationEngine:
    global _domination_instance
    with _domination_lock:
        if _domination_instance is None:
            _domination_instance = DominationEngine()
    return _domination_instance

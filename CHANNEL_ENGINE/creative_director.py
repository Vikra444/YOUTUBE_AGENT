"""
Titan-Creative Director V5: IMPERIAL Edition.
A/B Metadata Testing, Structured Thumbnail Concepting, and Multi-Platform Hooks.
"""
import os
import logging
import time
import copy
import threading
from typing import Dict, List, Optional, Any
from AI_ENGINE.metadata_generator import MetadataGenerator

# Configure Module Logging
logger = logging.getLogger("TitanCreative")
logger.setLevel(logging.INFO)

class CreativeDirector:
    def __init__(self, logger_instance: logging.Logger, channel_id: str, brand_info: Dict[str, Any]):
        self.logger = logger_instance
        self.channel_id = channel_id
        self.brand_info = brand_info
        self.lock = threading.Lock()
        self.metrics = {
            "missions": 0, "success": 0, "fails": 0, "avg_ms": 0.0, "last_run": None
        }

    def _score_metadata(self, meta: Dict[str, Any]) -> float:
        """Sovereign CTR-style scoring based on psychological triggers."""
        score = 0.0
        title = meta.get("title", "")
        # 1. Length Optimization (Sweet spot 50-70 chars)
        if 40 < len(title) < 75: score += 25
        # 2. Emotional Triggers
        triggers = ["😱", "🔥", "secret", "exposed", "mystery", "horror", "shocking"]
        if any(t in title.lower() for t in triggers): score += 30
        # 3. Capitalization Pacing
        if any(w.isupper() for w in title.split() if len(w) > 3): score += 20
        # 4. Brand Suffix
        if self.brand_info.get("suffix") in title: score += 25
        return min(100.0, score)

    def _generate_fallback_dna(self) -> Dict[str, Any]:
        """Branded fallback when AI engines are offline."""
        return {
            "title": f"New Horror Story | {self.brand_info.get('suffix', 'Titan Empire')}",
            "description": f"{self.brand_info.get('welcome_msg', '')}\n\n{self.brand_info.get('disclaimer', '')}",
            "tags": self.brand_info.get("seo_tags", ["horror", "mystery"])
        }

    async def produce_creative_dna(self, video_path: str, analysis: Dict[str, Any]) -> Dict[str, Any]:
        """Main Orchestration of Metadata, Thumbnails, and Platform Hooks."""
        start_ts = time.time()
        with self.lock: self.metrics["missions"] += 1
        
        try:
            self.logger.info(f"[Creative] Orchestrating Imperial DNA for {os.path.basename(video_path)}")
            meta_gen = MetadataGenerator(self.channel_id)
            summary = str(analysis.get('hook_score', 50))
            niche = self.brand_info.get('niche', 'horror')
            
            # 1. Generate A/B Metadata Variants
            pkg = meta_gen.generate_viral_package(summary, niche)
            titles = pkg.get('titles', [{'text': 'Horror Story', 'score': 50}])
            base_title = titles[0].get('text', 'Horror Story') if titles else 'Horror Story'
            variant_a = {
                "title": base_title,
                "description": self.brand_info.get('welcome_msg', ''),
                "tags": pkg.get('tags', [])
            }
            # Create variation for B
            variant_b = copy.deepcopy(variant_a)
            variant_b["title"] = f"SHOCKING: {variant_a['title']}"
            
            # 2. Scoring & Winner Selection
            score_a = self._score_metadata(variant_a)
            score_b = self._score_metadata(variant_b)
            winner = variant_a if score_a >= score_b else variant_b
            
            # 3. Structured Thumbnail Concepts
            thumb_winner = {
                "text": winner['title'][:25] + " 😱",
                "style": "high-contrast cinematic dark red",
                "focus": "main character fear / horror element"
            }
            thumb_backup = {
                "text": "क्या आप तैयार हैं? 🔥",
                "style": "suspenseful shadowy blue",
                "focus": "mysterious object / environment"
            }

            # 4. Final DNA Synthesis
            dna = {
                "metadata": winner,
                "metadata_ab": [variant_a, variant_b],
                "thumbnail_winner": thumb_winner,
                "thumbnail_backup": thumb_backup,
                "hooks": {
                    "youtube_short": f"Watch until the end! {winner['title']}",
                    "instagram_reel": f"Dark secrets revealed... #Horror #Viral",
                    "tiktok": f"Wait for the twist! 😱 {self.brand_info.get('handle', '')}"
                },
                "community_post": f"Coming tonight: {winner['title']}. Guess the twist in the comments! 👇",
                "creative_score": max(score_a, score_b),
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
            }

            elapsed = (time.time() - start_ts) * 1000
            with self.lock:
                self.metrics["success"] += 1
                self.metrics["last_run"] = dna["timestamp"]
                self.metrics["avg_ms"] = (self.metrics["avg_ms"] + elapsed) / 2 if self.metrics["avg_ms"] > 0 else elapsed

            return dna

        except (RuntimeError, ValueError, KeyError) as e:
            with self.lock: self.metrics["fails"] += 1
            self.logger.error(f"[Creative Fatal] Engine Failure: {e}")
            return {
                "metadata": self._generate_fallback_dna(),
                "status": "partial_fallback",
                "creative_score": 50.0
            }

    def get_metrics(self) -> Dict[str, Any]:
        with self.lock: return copy.deepcopy(self.metrics)

# Thread-Safe Instance Registry
_instances: Dict[str, CreativeDirector] = {}
_registry_lock = threading.Lock()

def get_creative_director(logger_instance: logging.Logger, channel_id: str, brand_info: Dict[str, Any]) -> CreativeDirector:
    with _registry_lock:
        if channel_id not in _instances:
            _instances[channel_id] = CreativeDirector(logger_instance, channel_id, brand_info)
        return _instances[channel_id]
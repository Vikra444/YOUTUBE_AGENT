"""
V9 TITAN OMEGA CORE: AUTONOMOUS VIRAL CLIP FACTORY
"The Neural Multiplier of Sovereign Media Empires."
"""
import os
import json
import logging
import subprocess
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple

# Titan Framework Bridges
from AI_ENGINE.perception_engine import PerceptionEngine
from AI_ENGINE.metadata_generator import MetadataGenerator
from AI_ENGINE.core_utils import TitanUtils, create_titan_logger

class ShortsExtractor:
    def __init__(self, channel_id: str):
        self.channel_id = channel_id
        self.logger = create_titan_logger(f"SHORTS_V9_OMEGA_{channel_id}")
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.perception = PerceptionEngine()
        self.meta_gen = MetadataGenerator(channel_id)
        
        # Telemetry
        self.status_p = os.path.join(self.base_dir, "MEMORY", f"shorts_status_{channel_id}.json")

    def extract_viral_shorts(self, video_path: str, count: int = 3) -> List[Dict]:
        """Orchestrates Viral Infiltration: Detects Hooks, Energy, and Moments."""
        self.logger.info(f"SCANNING FOR VIRAL GOLD | Video: {os.path.basename(video_path)}")
        
        vision_data = self.perception.analyze_viral_potential(video_path)
        if "error" in vision_data: return []

        viral_moments = sorted(vision_data.get('best_thumbnails', []), key=lambda x: x['score'], reverse=True)
        
        tasks = []
        for i in range(min(count, len(viral_moments))):
            moment = viral_moments[i]
            ts = moment['ts']
            
            # Dynamic Strategy: Hook Score determines platform prioritization
            platform = "youtube_shorts" if moment['score'] > 80 else "tiktok"
            
            task = {
                "id": f"{self.channel_id}_CLIP_{int(ts)}_{i}",
                "start": max(0, ts - 2), # Hook pre-roll
                "duration": 25, # High-retention sweet spot
                "hook_score": moment['score'],
                "platform": platform,
                "render_flags": ["FACE_TRACK", "LOOP_MODE", "AUDIO_POLISH"],
                "meta": self.meta_gen.generate_viral_package(f"Clip at {ts}", "Viral")
            }
            tasks.append(task)
            
        self.logger.info(f"TASK GENERATION COMPLETE | {len(tasks)} Viral Tasks Queued.")
        return tasks

    def generate_dynamic_crop_filter(self, video_path: str, start: float, duration: float) -> str:
        """Surgical Face-Tracking Crop: Keeps the subject centered (9:16)."""
        # Note: In production, this would use perception-detected face coords.
        # Fallback: Smart Center Crop with slight zoom.
        return "crop=ih*9/16:ih:iw/2-(ih*9/16/2):0,scale=1080:1920"

    def build_pacing_filter(self, duration: float) -> str:
        """Adds micro-stimulations (zooms) to maintain audience dopamine levels."""
        # Every 4 seconds, do a slight zoom punch
        return "zoompan=z='if(lte(mod(it,4),0.5),1.1,1.0)':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920"

    def get_export_preset(self, platform: str = "youtube_shorts") -> Dict:
        """Industrial Export Presets for Platform Dominance."""
        presets = {
            "youtube_shorts": {"vbitrate": "8M", "fps": 30, "audio_norm": -14},
            "tiktok": {"vbitrate": "6M", "fps": 60, "audio_norm": -12},
            "instagram_reels": {"vbitrate": "5M", "fps": 30, "audio_norm": -14}
        }
        return presets.get(platform, presets["youtube_shorts"])

    def render_short(self, input_path: str, task: Dict, output_dir: str):
        """High-Performance Surgical Render Factory."""
        short_id = task['id']
        out_path = os.path.join(output_dir, f"{short_id}.mp4")
        preset = self.get_export_preset(task.get('platform', 'youtube_shorts'))
        
        self._update_short_pulse(short_id, "RENDERING", 0)
        
        # Build Filter Chain
        crop = self.generate_dynamic_crop_filter(input_path, task['start'], task['duration'])
        pacing = self.build_pacing_filter(task['duration'])
        
        # Audio Polish: Loudnorm + Bass Boost
        audio_fx = f"loudnorm=I={preset['audio_norm']},bass=g=5"

        cmd = [
            "ffmpeg", "-y", "-ss", str(task['start']), "-t", str(task['duration']),
            "-i", input_path,
            "-vf", f"{crop},{pacing}",
            "-af", audio_fx,
            "-c:v", "h264_nvenc", "-preset", "p1", "-b:v", preset['vbitrate'],
            "-c:a", "aac", "-b:a", "192k",
            out_path
        ]

        try:
            subprocess.run(cmd, check=True, capture_output=True)
            self.logger.info(f"RENDER SUCCESS | {short_id} | GPU NVENC")
            self._update_short_pulse(short_id, "COMPLETE", 100)
            return out_path
        except Exception as e:
            self.logger.warning(f"GPU FAIL | Retrying with CPU fallback...")
            cmd[cmd.index("h264_nvenc")] = "libx264"
            subprocess.run(cmd, check=True)
            return out_path

    def _update_short_pulse(self, short_id: str, status: str, progress: int):
        status_data = {
            "short_id": short_id,
            "status": status,
            "progress": progress,
            "timestamp": datetime.now().isoformat()
        }
        TitanUtils.safe_save_json(self.status_p, status_data)

    # Backward Compatibility
    def get_shorts(self, path): return self.extract_viral_shorts(path)

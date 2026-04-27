"""
V15.6 TITAN CINEMA MICROFIX EDITION
Live Thermal Threading & Dynamic FPS Intelligence.
"Hardened Video Orchestration."
"""
import os
import time
import json
import logging
import threading
import subprocess
import tempfile
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple

# Titan Framework Video Core
from moviepy.editor import VideoFileClip, concatenate_videoclips, CompositeVideoClip, AudioFileClip, CompositeAudioClip
from moviepy.video.tools.subtitles import SubtitlesClip
from moviepy.video.VideoClip import TextClip

# Telemetry Logger
from proglog import TqdmProgressBarLogger

# Titan Framework Bridges
from CORE.exceptions import ResourceError, EngineError, GPUOverheatError

class TitanRenderLogger(TqdmProgressBarLogger):
    def __init__(self, progress_callback):
        super().__init__()
        self.progress_callback = progress_callback

    def callback(self, **kwargs):
        if 'bars' in kwargs and 't' in kwargs['bars']:
            bar = kwargs['bars']['t']
            progress = (bar['index'] / bar['total']) * 100 if bar['total'] > 0 else 0
            self.progress_callback(int(progress))

class CinemaAssembler:
    def __init__(self, channel_id: str, export_dir: str = "EXPORTS"):
        self.channel_id = channel_id
        self.export_dir = export_dir
        self.logger = self._setup_logger()
        self.pulse_p = os.path.join(self.export_dir, f"render_pulse_{channel_id}.json")
        self.lock = threading.Lock()
        self.stop_render_flag = threading.Event()
        
        os.makedirs(self.export_dir, exist_ok=True)
        self.encoder = self._detect_best_encoder()

    def _setup_logger(self):
        logger = logging.getLogger(f"TITAN_CINEMA_{self.channel_id}")
        logger.setLevel(logging.INFO)
        if not logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter('%(asctime)s | [CINEMA] | %(message)s'))
            logger.addHandler(handler)
        return logger

    def _detect_best_encoder(self) -> str:
        try:
            res = subprocess.run(["ffmpeg", "-encoders"], capture_output=True, text=True)
            if "h264_nvenc" in res.stdout: return "h264_nvenc"
            if "h264_qsv" in res.stdout: return "h264_qsv"
        except: pass
        return "libx264"

    def _thermal_monitor_loop(self):
        """Background thread monitoring GPU health during render."""
        while not self.stop_render_flag.is_set():
            if self.encoder == "h264_nvenc":
                try:
                    res = subprocess.run(["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader"], capture_output=True, text=True)
                    temp = int(res.stdout.strip())
                    if temp > 82: # Safety limit for background loop
                        self.logger.error(f"THERMAL ALERT: GPU at {temp}C. Emergency Stop Triggered.")
                        self.stop_render_flag.set()
                        break
                except: pass
            time.sleep(5)

    def produce_sovereign_video(self, main_path: str, intro_path=None, outro_path=None, bgm_path=None, quality="PREMIUM"):
        clips_to_close = []
        self.start_time = time.time()
        self.stop_render_flag.clear()
        
        # Start Thermal Monitor
        thermal_thread = threading.Thread(target=self._thermal_monitor_loop, daemon=True)
        thermal_thread.start()
        
        try:
            self._update_pulse(0, "INITIALIZING")
            
            main_clip = VideoFileClip(main_path)
            clips_to_close.append(main_clip)
            w, h = main_clip.size
            target_fps = main_clip.fps or 24
            
            sequence = []
            if intro_path and os.path.exists(intro_path):
                intro = VideoFileClip(intro_path).resized(width=w, height=h)
                sequence.append(intro.crossfadeout(0.5))
                clips_to_close.append(intro)
            
            sequence.append(main_clip)
            
            if outro_path and os.path.exists(outro_path):
                outro = VideoFileClip(outro_path).resized(width=w, height=h)
                sequence.append(outro.crossfadein(0.5))
                clips_to_close.append(outro)

            final_video = concatenate_videoclips(sequence, method="compose")
            
            if bgm_path and os.path.exists(bgm_path):
                bgm = AudioFileClip(bgm_path).volumex(0.12).set_duration(final_video.duration)
                final_audio = CompositeAudioClip([final_video.audio.volumex(1.0), bgm]) if final_video.audio else bgm
                final_video = final_video.set_audio(final_audio)
                clips_to_close.append(bgm)

            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = os.path.join(self.export_dir, f"{self.channel_id}_{ts}.mp4")
            
            def on_progress(p):
                if self.stop_render_flag.is_set(): raise GPUOverheatError("Emergency Thermal Shutdown during Render.")
                elapsed = time.time() - self.start_time
                eta = (elapsed / p * (100 - p)) if p > 0 else 0
                self._update_pulse(p, "RENDERING", eta=int(eta))

            self.logger.info(f"Production Started: {output_path} (FPS: {target_fps})")
            
            render_logger = TitanRenderLogger(on_progress)
            
            final_video.write_videofile(
                output_path,
                codec=self.encoder,
                audio_codec="aac",
                fps=target_fps,
                preset="medium" if quality == "PREMIUM" else "ultrafast",
                threads=8,
                logger=render_logger
            )
            
            # Post-Render Validation
            if not os.path.exists(output_path) or os.path.getsize(output_path) < 5000:
                raise EngineError("Final Validation Failed: Output file missing or too small.")
                
            self._update_pulse(100, "COMPLETED")
            return output_path

        except Exception as e:
            self._update_pulse(0, f"FAILED: {str(e)}")
            self.logger.error(f"Render Critical Error: {e}")
            raise EngineError(str(e))
        finally:
            self.stop_render_flag.set() # Stop thermal thread
            for clip in clips_to_close:
                try: clip.close()
                except: pass

    def _update_pulse(self, progress: int, state: str, eta: int = 0):
        data = {
            "channel_id": self.channel_id,
            "progress": progress,
            "state": state,
            "eta_sec": eta,
            "ts": datetime.now().isoformat()
        }
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(self.pulse_p))
        try:
            with os.fdopen(fd, 'w') as f:
                json.dump(data, f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.pulse_p)
        except:
            if os.path.exists(tmp): os.remove(tmp)

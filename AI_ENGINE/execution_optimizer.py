"""
V10 TITAN OMEGA CORE: AUTONOMOUS HARDWARE COMMANDER
"Sovereign Hardware Orchestration for Industrial Media Production."
"""
import os
import json
import subprocess
import psutil
import shutil
import logging
import threading
import time
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from AI_ENGINE.core_utils import TitanUtils, create_titan_logger

class ExecutionOptimizer:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:
            if not cls._instance:
                cls._instance = super(ExecutionOptimizer, cls).__new__(cls)
            return cls._instance

    def __init__(self):
        if hasattr(self, '_initialized'): return
        with self._lock:
            self._initialized = True
            self.logger = create_titan_logger("EXECUTION_V10_OMEGA")
            self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            self.benchmark_p = os.path.join(self.base_dir, "MEMORY", "render_benchmarks_v3.json")
            self.status_p = os.path.join(self.base_dir, "MEMORY", "execution_status.json")
            
            self.encoders = self._detect_all_encoders()
            bench_default = {"res_data": {}}
            if os.path.exists(self.benchmark_p):
                try:
                    with open(self.benchmark_p, 'r', encoding='utf-8') as f:
                        self.benchmarks = json.load(f)
                except Exception:
                    self.benchmarks = bench_default
            else:
                self.benchmarks = bench_default
            self.failed_encoders = set()

    def _detect_all_encoders(self) -> List[str]:
        """Surgical detection of entire hardware encoder chain."""
        available = ["libx264"]
        try:
            res = subprocess.run(["ffmpeg", "-encoders"], capture_output=True, text=True, timeout=5)
            if "h264_nvenc" in res.stdout: available.insert(0, "h264_nvenc")
            if "h264_qsv" in res.stdout: available.insert(1, "h264_qsv")
            if "h264_amf" in res.stdout: available.insert(2, "h264_amf")
        except: pass
        return available

    def get_gpu_metrics(self) -> Dict:
        """Real-time NVIDIA hardware probing."""
        metrics = {"temp": 0, "util": 0, "vram_used": 0, "vram_total": 1, "power": 0, "active": False}
        try:
            cmd = ["nvidia-smi", "--query-gpu=temperature.gpu,utilization.gpu,memory.used,memory.total,power.draw", "--format=csv,noheader,nounits"]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=2)
            if res.returncode == 0:
                vals = res.stdout.strip().split(", ")
                metrics = {
                    "temp": int(vals[0]),
                    "util": int(vals[1]),
                    "vram_used": int(vals[2]),
                    "vram_total": int(vals[3]),
                    "power": float(vals[4]),
                    "active": True
                }
        except: pass
        return metrics

    def validate_encoder(self, encoder: str) -> bool:
        """Forensic validation of chosen encoder via micro-ffmpeg test."""
        if encoder == "libx264": return True
        try:
            test_cmd = ["ffmpeg", "-f", "lavfi", "-i", "color=c=black:s=64x64:d=0.1", "-c:v", encoder, "-f", "null", "-"]
            subprocess.run(test_cmd, capture_output=True, timeout=3, check=True)
            return True
        except:
            self.logger.warning(f"ENCODER VALIDATION FAIL | {encoder}")
            return False

    def rotate_encoder(self) -> str:
        """Automatic fallback rotation: NVENC -> QSV -> AMF -> libx264."""
        for enc in self.encoders:
            if enc not in self.failed_encoders:
                if self.validate_encoder(enc): return enc
                self.failed_encoders.add(enc)
        return "libx264"

    def apply_thermal_guard(self, params: Dict, gpu: Dict) -> str:
        """Thermal Protection Logic: Downgrade or Fallback."""
        temp = gpu.get('temp', 0)
        if not gpu['active']: return "NORMAL"
        
        if temp >= 89:
            self.logger.critical(f"THERMAL SHUTDOWN | GPU {temp}C | Forcing CPU Fallback")
            params["encoder"] = "libx264"
            params["threads"] = max(1, params["threads"] // 2)
            return "LOCKDOWN"
        elif temp >= 85:
            self.logger.warning(f"THERMAL DOWNGRADE | GPU {temp}C | Slowing down")
            params["preset"] = "p1" if "nvenc" in params["encoder"] else "slow"
            return "DOWNGRADE"
        elif temp >= 80:
            self.logger.warning(f"THERMAL ALERT | GPU {temp}C")
            return "WARNING"
        return "NORMAL"

    def apply_vram_guard(self, params: Dict, gpu: Dict):
        """Prevents Out-Of-Memory crashes."""
        vram_pct = (gpu['vram_used'] / gpu['vram_total']) * 100 if gpu['vram_total'] > 0 else 0
        if vram_pct > 85:
            self.logger.warning(f"VRAM PRESSURE | {vram_pct:.1f}% used | Reducing Aggressiveness")
            params["preset"] = "p1" if "nvenc" in params["encoder"] else "veryfast"

    def get_optimal_params(self, resolution: str = "1080p", queue_depth: int = 0) -> Dict[str, Any]:
        """The Master V10 Execution Strategy Matrix."""
        gpu = self.get_gpu_metrics()
        cpu_usage = psutil.cpu_percent(interval=0.1)
        ram_free = psutil.virtual_memory().available / (1024**3)
        disk_free = shutil.disk_usage(self.base_dir).free / (1024**3)
        
        # 1. Base Strategy from Queue Depth
        mode = "BALANCED"
        if queue_depth <= 2: mode = "PREMIUM"
        elif queue_depth >= 11: mode = "SIEGE"
        elif queue_depth >= 6: mode = "BURST"

        # 2. System Pressure Overrides
        if cpu_usage > 90 or ram_free < 2 or disk_free < 5: 
            mode = "ECO"
            self.logger.warning(f"SYSTEM PRESSURE | Mode: {mode} | CPU: {cpu_usage}% | RAM: {ram_free:.1f}G | DISK: {disk_free:.1f}G")

        # 3. Hardware Rotation
        encoder = self.rotate_encoder()
        
        params = {
            "encoder": encoder,
            "threads": psutil.cpu_count(logical=True),
            "mode": mode,
            "preset": "p4" if "nvenc" in encoder else "medium",
            "crf": "23",
            "resolution": resolution,
            "ts": datetime.now().isoformat()
        }

        # 4. Final Guards
        thermal_state = self.apply_thermal_guard(params, gpu)
        self.apply_vram_guard(params, gpu)
        
        # 5. Telemetry Pulse
        self.write_status(params, gpu, cpu_usage, ram_free, queue_depth, thermal_state)
        
        self.logger.info(f"EXECUTION | Mode: {mode} | Encoder: {params['encoder']} | State: {thermal_state}")
        return params

    def write_status(self, params: Dict, gpu: Dict, cpu: float, ram: float, q: int, state: str):
        """Live industrial telemetry write."""
        status = {
            "encoder": params["encoder"],
            "mode": params["mode"],
            "cpu_usage": cpu,
            "ram_free_gb": round(ram, 2),
            "gpu_temp": gpu["temp"],
            "gpu_util": gpu["util"],
            "vram_used": gpu["vram_used"],
            "queue_depth": q,
            "state": state,
            "timestamp": datetime.now().isoformat()
        }
        TitanUtils.safe_save_json(self.status_p, status)

    def record_performance(self, resolution: str, duration: float, frames: int):
        """V3 Learning Engine."""
        fps = frames / max(0.1, duration)
        with self._lock:
            res_stats = self.benchmarks["res_data"].get(resolution, {"avg_fps": 30.0, "count": 0})
            res_stats["avg_fps"] = ((res_stats["avg_fps"] * res_stats["count"]) + fps) / (res_stats["count"] + 1)
            res_stats["count"] += 1
            res_stats["best_encoder"] = self.encoders[0]
            self.benchmarks["res_data"][resolution] = res_stats
            TitanUtils.safe_save_json(self.benchmark_p, self.benchmarks)

    def get_smart_eta(self, resolution: str, total_frames: int) -> float:
        """Smart ETA V2 with multipliers."""
        res_stats = self.benchmarks["res_data"].get(resolution, {"avg_fps": 30.0})
        avg_fps = res_stats["avg_fps"]
        
        # Adjust for 4K penalty
        if "4k" in resolution.lower() or "2160" in resolution: avg_fps *= 0.4
        
        return total_frames / avg_fps

    def get_params(self): return self.get_optimal_params()

# Singleton Instance Access
commander = ExecutionOptimizer()

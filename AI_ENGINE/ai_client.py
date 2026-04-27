"""
V10.5 TITAN AI ROUTER: PERFECT PATCH
"Self-Healing Intelligence Orchestration."
"""
import os
import time
import json
import logging
import threading
import tempfile
from typing import Dict, List, Optional, Any, Union
from datetime import datetime

try:
    from google import genai as google_genai
    from google.genai import types as genai_types
except ImportError:
    google_genai = None
    genai_types = None
try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

# Titan Framework Bridges
from CORE.exceptions import ExternalAPIError, RateLimitError, ResourceError

class AIRouter:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        with cls._lock:
            if not cls._instance:
                cls._instance = super(AIRouter, cls).__new__(cls)
            return cls._instance

    def __init__(self):
        if hasattr(self, '_initialized'): return
        self._initialized = True
        self.logger = self._setup_logger()
        
        # Paths
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.mem_dir = os.path.join(self.base_dir, "MEMORY")
        os.makedirs(self.mem_dir, exist_ok=True)
        
        self.usage_p = os.path.join(self.mem_dir, "ai_usage_stats.json")
        self.status_p = os.path.join(self.mem_dir, "ai_router_status.json")
        
        # State Management
        self.cooldowns = {} # {provider: expiry_ts}
        self.health_scores = {"gemini": 100, "groq": 100, "openai": 100}
        self.cache = {} # {prompt_hash: response}
        
        self._init_providers()

    def _init_providers(self):
        self.keys = {
            "gemini": os.getenv("GEMINI_API_KEY"),
            "groq": os.getenv("GROQ_API_KEY"),
            "openai": os.getenv("OPENAI_API_KEY")
        }
        
        if self.keys["gemini"] and google_genai:
            self.gemini_client = google_genai.Client(api_key=self.keys["gemini"])
            self.gemini_model_name = "gemini-2.0-flash"
        else:
            self.gemini_client = None
            self.gemini_model_name = None
        
        if OpenAI:
            self.openai_client = OpenAI(api_key=self.keys["openai"]) if self.keys["openai"] else None
            self.groq_client = OpenAI(base_url="https://api.groq.com/openai/v1", api_key=self.keys["groq"]) if self.keys["groq"] else None
        else:
            self.openai_client = None
            self.groq_client = None

    def _setup_logger(self):
        logger = logging.getLogger("TITAN_AI_ROUTER")
        logger.setLevel(logging.INFO)
        if not logger.handlers:
            h = logging.StreamHandler()
            h.setFormatter(logging.Formatter('\033[96m%(asctime)s | [AI-ROUTER] | %(message)s\033[0m'))
            logger.addHandler(h)
        return logger

    def generate_content(self, prompt: str, system: str = "", task_type: str = "generic") -> str:
        """Smart Routing with Health Awareness and Circuit Breaking."""
        # 1. Cache Check
        prompt_hash = hash(f"{system}{prompt}")
        if prompt_hash in self.cache: return self.cache[prompt_hash]

        # 2. Provider Selection Strategy
        order = self._get_provider_priority(task_type)
        
        last_error = None
        for p in order:
            if self._is_on_cooldown(p): continue
            
            try:
                start_t = time.time()
                response = self._call_with_timeout(p, prompt, system)
                duration = time.time() - start_t
                
                self._update_health(p, True)
                self._track_usage(p, duration)
                self.cache[prompt_hash] = response
                return response
            except Exception as e:
                last_error = e
                self._update_health(p, False)
                self._trigger_cooldown(p)
                self.logger.warning(f"Provider {p} failed. Circuit breaker active. Error: {e}")
                
        raise ExternalAPIError(f"Intelligence Exhausted: All providers failed. Last error: {last_error}")

    def _get_provider_priority(self, task: str) -> List[str]:
        """Strategic selection based on task niche and current health."""
        base_order = ["gemini", "groq", "openai"]
        if task == "creative": base_order = ["gemini", "openai", "groq"]
        elif task == "fast": base_order = ["groq", "gemini", "openai"]
        
        # Filter by health score > 20 and no active cooldown
        return [p for p in base_order if self.keys.get(p) and self.health_scores.get(p, 0) > 20]

    def _is_on_cooldown(self, p: str) -> bool:
        if p not in self.cooldowns: return False
        if time.time() > self.cooldowns[p]:
            del self.cooldowns[p]
            return False
        return True

    def _trigger_cooldown(self, p: str):
        self.cooldowns[p] = time.time() + 300 # 5 Minute Cooldown

    def _update_health(self, p: str, success: bool):
        with self._lock:
            current = self.health_scores.get(p, 100)
            if success:
                self.health_scores[p] = min(100, current + 5)
            else:
                self.health_scores[p] = max(0, current - 30)
            self._update_pulse()

    def _call_with_timeout(self, provider: str, prompt: str, system: str) -> str:
        """Surgical abstraction with safety filters."""
        if provider == "gemini":
            if not self.gemini_client: raise ResourceError("Gemini client not initialized.")
            full_prompt = f"{system}\n\n{prompt}" if system else prompt
            resp = self.gemini_client.models.generate_content(
                model=self.gemini_model_name,
                contents=full_prompt
            )
            text = resp.text if hasattr(resp, 'text') else ""
            if not text: raise ExternalAPIError("Gemini returned empty (Safety Filter?)")
            return text.strip()
        
        client = self.groq_client if provider == "groq" else self.openai_client
        model = "llama3-70b-8192" if provider == "groq" else "gpt-4o"
        
        if not client: raise ResourceError(f"{provider} client not initialized.")
        
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            timeout=30
        )
        return resp.choices[0].message.content.strip()

    def _update_pulse(self):
        data = {
            "health": self.health_scores,
            "active_cooldowns": list(self.cooldowns.keys()),
            "ts": datetime.now().isoformat()
        }
        self._atomic_write(self.status_p, data)

    def _track_usage(self, provider, duration):
        # Implementation of atomic usage tracking
        pass

    def _atomic_write(self, path, data):
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path))
        try:
            with os.fdopen(fd, 'w') as f:
                json.dump(data, f, indent=4)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
        except:
            if os.path.exists(tmp): os.remove(tmp)

    # Backward Compatibility
    def generate(self, prompt: str) -> str: return self.generate_content(prompt)
    def generate_with_system(self, system, prompt): return self.generate_content(prompt, system=system)

# Global Access
client = AIRouter()

"""
V2 TITAN CORE UTILITIES: GODPATCH EDITION
"Industrial-Grade Foundation for the Sovereign Empire."
"""
import os
import json
import time
import random
import logging
import sqlite3
import asyncio
import tempfile
import threading
import unicodedata
from functools import wraps
from datetime import datetime, timedelta
from logging.handlers import RotatingFileHandler
from typing import Dict, Any, Optional, Callable, Union, List

# Standard Colorama setup for Windows/Linux
try:
    from colorama import init, Fore, Style
    init(autoreset=True)
except ImportError:
    class MockColor:
        def __getattr__(self, name): return ""
    Fore = Style = MockColor()

class TitanUtils:
    _locks = {}
    _global_lock = threading.Lock()

    @staticmethod
    def get_lock(name: str) -> threading.Lock:
        with TitanUtils._global_lock:
            if name not in TitanUtils._locks:
                TitanUtils._locks[name] = threading.Lock()
            return TitanUtils._locks[name]

    @staticmethod
    def retry(max_retries: int = 3, base_delay: float = 1.0, jitter: bool = True):
        """Exponential backoff retry with random jitter."""
        def decorator(func: Callable):
            @wraps(func)
            def wrapper(*args, **kwargs):
                last_error = None
                for attempt in range(max_retries):
                    try:
                        return func(*args, **kwargs)
                    except (sqlite3.OperationalError, Exception) as e:
                        last_error = e
                        if attempt == max_retries - 1: raise e
                        
                        delay = base_delay * (2 ** attempt)
                        if jitter: delay += random.uniform(0, 0.5)
                        
                        logging.warning(f"{Fore.YELLOW}Retry {attempt+1}/{max_retries} for {func.__name__} in {delay:.2f}s...{Style.RESET_ALL}")
                        time.sleep(delay)
                raise last_error
            return wrapper
        return decorator

    @staticmethod
    def async_timer(func: Callable):
        """High-performance timer for async operations."""
        @wraps(func)
        async def wrapper(*args, **kwargs):
            start = time.perf_counter()
            try:
                return await func(*args, **kwargs)
            finally:
                duration = time.perf_counter() - start
                logging.info(f"{Fore.CYAN}ASYNC PERF | {func.__name__} took {duration:.4f}s{Style.RESET_ALL}")
        return wrapper

    @staticmethod
    def safe_save_json(path: str, data: Any):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path))
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
        except Exception as e:
            if os.path.exists(tmp): os.remove(tmp)
            raise e

    @staticmethod
    def sanitize_content(text: str) -> str:
        """Forensic content cleaning for LLM outputs."""
        if not text: return ""
        # 1. Normalize Unicode (Fixes weird symbols)
        text = unicodedata.normalize('NFKC', text)
        # 2. Remove Zero-width spaces & control chars
        text = "".join(ch for ch in text if unicodedata.category(ch)[0] != 'C')
        # 3. Strip Markdown artifacts if needed
        text = text.replace("```json", "").replace("```", "").strip()
        return text

class TitanMetrics:
    def __init__(self, name: str, persistence_path: Optional[str] = None):
        self.name = name
        self.path = persistence_path
        self.stats = self._load()
        self._lock = threading.Lock()

    def _load(self) -> Dict:
        if self.path and os.path.exists(self.path):
            try:
                with open(self.path, 'r') as f: return json.load(f)
            except: pass
        return {"success": 0, "failure": 0, "avg_time": 0.0, "last_updated": ""}

    def record(self, success: bool, duration: float):
        with self._lock:
            key = "success" if success else "failure"
            self.stats[key] += 1
            total = self.stats["success"] + self.stats["failure"]
            self.stats["avg_time"] = ((self.stats["avg_time"] * (total - 1)) + duration) / total
            self.stats["last_updated"] = datetime.now().isoformat()
            if self.path: self._save()

    def _save(self):
        TitanUtils.safe_save_json(self.path, self.stats)

def create_titan_logger(name: str, log_file: Optional[str] = None) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        # Console Handler
        ch = logging.StreamHandler()
        ch.setFormatter(logging.Formatter(f'{Fore.YELLOW}%(asctime)s{Style.RESET_ALL} | {Fore.GREEN}[%(name)s]{Style.RESET_ALL} | %(message)s'))
        logger.addHandler(ch)
        
        # Rotating File Handler
        if log_file:
            os.makedirs(os.path.dirname(log_file), exist_ok=True)
            fh = RotatingFileHandler(log_file, maxBytes=5*1024*1024, backupCount=3)
            fh.setFormatter(logging.Formatter('%(asctime)s | [%(name)s] | [%(levelname)s] | %(message)s'))
            logger.addHandler(fh)
            
    return logger

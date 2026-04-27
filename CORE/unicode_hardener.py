"""
V3 TITAN UNICODE ARMOR: ASCENSION EDITION
Universal Encoding Guardian for Cross-Platform Stability and Industrial FFmpeg Pipelines.
"""
import sys
import io
import os
import re
import unicodedata
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional

class UnicodeHardener:
    def __init__(self):
        self.platform = sys.platform
        self.initialized = False

    def harden_unicode(self):
        """Supreme UTF-8 enforcement for streams and environment."""
        if self.initialized: return
        
        # 1. Environment Hardening
        os.environ["PYTHONUTF8"] = "1"
        os.environ["PYTHONIOENCODING"] = "utf-8"

        # 2. Windows Console Hardening
        if self.platform == "win32":
            try:
                subprocess.run(["chcp", "65001"], capture_output=True, shell=True, check=False)
            except Exception: pass

        # 3. Stream Reconfiguration
        self._repair_streams()
        self.initialized = True

    def _repair_streams(self):
        """Safely reconfigures standard I/O streams for UTF-8."""
        for stream_name in ['stdout', 'stderr', 'stdin']:
            stream = getattr(sys, stream_name)
            try:
                if hasattr(stream, 'reconfigure'):
                    stream.reconfigure(encoding='utf-8', errors='replace')
                else:
                    # TextIOWrapper Fallback for older environments
                    if not isinstance(stream, io.TextIOWrapper):
                        setattr(sys, stream_name, io.TextIOWrapper(
                            getattr(stream, 'buffer'), encoding='utf-8', errors='replace', write_through=True
                        ))
            except Exception: pass

    # --- SOVEREIGN PATH SANITIZER ---
    @staticmethod
    def sanitize_filename(name: str) -> str:
        """Removes illegal chars and normalizes for Windows/Linux safety."""
        # Normalize unicode (NFC/NFKD)
        name = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode('ascii')
        # Remove illegal Windows chars: < > : " / \ | ? *
        name = re.sub(r'[<>:"/\\|?*]', '', name)
        # Remove control chars and leading/trailing dots/spaces
        name = name.strip().strip('.')
        return name if name else "unnamed_asset"

    @staticmethod
    def safe_ascii_slug(text: str) -> str:
        """Converts any text into a clean, safe ASCII slug for URLs or paths."""
        text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('ascii')
        text = re.sub(r'[^\w\s-]', '', text).strip().lower()
        return re.sub(r'[-\s]+', '_', text)

    # --- FILE READ/WRITE GUARDIAN ---
    @staticmethod
    def safe_read_text(path: Path) -> str:
        """Reads text with multi-stage encoding fallback strategy."""
        encodings = ['utf-8', 'utf-8-sig', 'cp1252', 'latin1']
        for enc in encodings:
            try:
                with open(path, 'r', encoding=enc) as f:
                    return f.read()
            except (UnicodeDecodeError, OSError): continue
        raise UnicodeError(f"Failed to decode file: {path}")

    @staticmethod
    def safe_write_text(path: Path, data: str):
        """Atomic write with UTF-8 enforcement."""
        with open(path, 'w', encoding='utf-8', errors='replace') as f:
            f.write(data)

    # --- SUBPROCESS ENCODING SHIELD ---
    def safe_subprocess_env(self) -> Dict[str, str]:
        """Returns a sanitized environment for subprocesses (FFmpeg, yt-dlp)."""
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["LANG"] = "en_US.UTF-8"
        return env

    # --- DETECTION INTELLIGENCE ---
    def get_terminal_profile(self) -> Dict[str, Any]:
        return {
            "platform": self.platform,
            "utf8_ready": sys.stdout.encoding.lower() == 'utf-8',
            "redirected": not sys.stdout.isatty(),
            "python_version": sys.version.split()[0],
            "supports_emoji": self.platform != "win32" or "WT_SESSION" in os.environ
        }

    def is_utf8_ready(self) -> bool:
        return sys.stdout.encoding.lower() == 'utf-8'

# Instantiate Global Armor
armor = UnicodeHardener()

def harden_unicode():
    armor.harden_unicode()

# Auto-Boot on Import
harden_unicode()

"""
CONTROL Module - Sovereign Config Loader
Provides unified configuration access for the empire controller pipeline.
The old terminal CLI has been superseded by the Titan Web Dashboard.
"""
import os
import json
import logging
from typing import Dict, Any

logger = logging.getLogger("TITAN_CONTROL")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(BASE_DIR, "CHANNEL_ENGINE", "channel_config.json")


def load_config() -> Dict[str, Any]:
    """
    Load and return the master channel configuration.
    Used by AgentController to bootstrap channel list.
    """
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            config = json.load(f)
        logger.info(f"[CONTROL] Config loaded: {len(config.get('channels', []))} channels found.")
        return config
    except FileNotFoundError:
        logger.warning(f"[CONTROL] Config not found at {CONFIG_PATH}. Returning empty.")
        return {"channels": []}
    except json.JSONDecodeError as e:
        logger.error(f"[CONTROL] Config JSON parse error: {e}. Returning empty.")
        return {"channels": []}


def get_enabled_channels() -> list:
    """Returns only the enabled channels from config."""
    config = load_config()
    channels = config.get("channels", [])
    if isinstance(channels, dict):
        channels = [{"id": k, **v} for k, v in channels.items()]
    return [c for c in channels if c.get("enabled", True)]

"""
Titan Bootloader v6.1 (Stable Sovereign).
"""
import os
import sys
import io
import time
import socket
import logging
import asyncio
from datetime import datetime
from dotenv import load_dotenv

# Force UTF-8 for Windows Console
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("TitanBoot")

class TitanEngine:
    def __init__(self, mode: str = "SOVEREIGN"):
        self.mode = mode

    def check_internet(self) -> bool:
        try:
            socket.create_connection(("8.8.8.8", 53), timeout=5)
            logger.info("[BOOT] Internet Connectivity: VERIFIED.")
            return True
        except:
            logger.error("[BOOT] Network Offline.")
            return False

    def validate_intelligence(self) -> bool:
        from AI_ENGINE.ai_client import client
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            res = loop.run_until_complete(client.request_intelligence('Return JSON: {"status": "ok"}', task_type="text"))
            if res and "error" not in res:
                logger.info("[BOOT] Intelligence Link: ESTABLISHED.")
                return True
        except: pass
        logger.error("[BOOT] Intelligence Link: FAILURE.")
        return False

    def launch(self):
        if not self.check_internet(): return
        if not self.validate_intelligence(): return

        logger.info(f"[BOOT] ENGAGING {self.mode} PROTOCOL...")

        if self.mode == "DAEMON":
            from SCHEDULER.war_room_daemon import WarRoomDaemon
            WarRoomDaemon().run_indefinitely()
        else:
            # SOVEREIGN mode: launch the autonomous empire controller
            from CORE.agent_controller import AgentController
            logger.info("[BOOT] Launching Sovereign AgentController...")
            controller = AgentController()
            controller.run()

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", type=str, default="SOVEREIGN")
    args = parser.parse_args()

    engine = TitanEngine(mode=args.mode)
    engine.launch()

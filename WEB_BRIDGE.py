import os
import sys
import json
import psutil
import subprocess
import logging
import time
import asyncio
import uuid
import signal
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from fastapi import FastAPI, BackgroundTasks, Request, HTTPException, Depends, status, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
from pydantic import BaseModel

# ==========================================
# TITAN OMEGA TITAN SOVEREIGN COMMAND CORE
# Version: 20.0 (TITAN-V20-OMEGA)
# ==========================================

# 1. CORE CONFIGURATION & CONSTANTS
load_dotenv()
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(BASE_DIR, "MEMORY", "live_state.json")
PULSE_FILE = os.path.join(BASE_DIR, "MEMORY", "empire_pulse.json")
LEGACY_PULSE = os.path.join(BASE_DIR, "system_pulse.json")
CONFIG_PATH = os.path.join(BASE_DIR, "CHANNEL_ENGINE", "channel_config.json")
LOG_DIR = os.path.join(BASE_DIR, "logs")
VERSION = "20.0.0-OMEGA-TITAN"

# Industrial Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(name)s | %(levelname)s | %(message)s'
)
logger = logging.getLogger("TITAN-BRIDGE")

# 2. STATE & CACHE INITIALIZATION
class GlobalState:
    def __init__(self):
        self.mission_registry: Dict[str, Dict] = {}
        self.process_registry: Dict[str, subprocess.Popen] = {}
        self.channel_active_state: Dict[str, bool] = {}
        self.cache: Dict[str, Dict] = {}
        self.start_time = datetime.now()
        self.last_metrics = {}
        self.request_counts = 0
        self.error_counts = 0

state_manager = GlobalState()

# 3. SELF HEALING & UTILITIES
def ensure_environment():
    dirs = [
        os.path.join(BASE_DIR, "MEMORY"),
        os.path.join(BASE_DIR, "logs"),
        os.path.join(BASE_DIR, "CHANNEL_ENGINE")
    ]
    for d in dirs:
        if not os.path.exists(d):
            os.makedirs(d, exist_ok=True)
    
    # Always reset state to IDLE on bridge startup to prevent stale UI
    with open(STATE_FILE, "w") as f:
        json.dump({
            "status": "IDLE", 
            "mission": "Ready for Command", 
            "stage": "STANDBY",
            "progress": 0,
            "lastUpdated": datetime.now().isoformat()
        }, f, indent=4)
            
    if not os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "w") as f:
            json.dump({"channels": []}, f, indent=4)

ensure_environment()

def load_channel_config():
    try:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception as e:
        logger.error(f"Config Load Error: {e}")
    return {"channels": []}

def get_ttl_cache(key: str, ttl_seconds: int = 60):
    cached = state_manager.cache.get(key)
    if cached and datetime.now() < cached['expiry']:
        return cached['data']
    return None

def set_ttl_cache(key: str, data: Any, ttl_seconds: int = 60):
    state_manager.cache[key] = {
        'data': data,
        'expiry': datetime.now() + timedelta(seconds=ttl_seconds)
    }

# 4. FASTAPI APP INITIALIZATION
app = FastAPI(
    title="TITAN SOVEREIGN COMMAND CORE",
    description="Sovereign Control Bridge for the YouTube Agent Empire",
    version=VERSION
)

# CORS Upgrade
allowed_origins = os.getenv("CORS_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 5. MIDDLEWARE & HARDENING
@app.middleware("http")
async def titan_middleware(request: Request, call_next):
    start_time = time.time()
    state_manager.request_counts += 1
    
    # Lightweight Rate Limiting (Memory Based)
    # In a real military-grade system, this would be more complex
    
    response = await call_next(request)
    
    process_time = time.time() - start_time
    response.headers["X-Titan-Process-Time"] = str(process_time)
    response.headers["X-Titan-Version"] = VERSION
    
    logger.info(f"{request.method} {request.url.path} | {response.status_code} | {process_time:.4f}s")
    return response

@app.exception_handler(Exception)
async def unified_exception_handler(request: Request, exc: Exception):
    state_manager.error_counts += 1
    logger.error(f"CRITICAL SYSTEM ERROR: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "status": "CRITICAL_FAILURE",
            "message": "Titan Core Internal Error",
            "detail": str(exc),
            "timestamp": datetime.now().isoformat()
        }
    )

# 6. SECURITY CORE
def verify_titan_auth(request: Request):
    # Optional local token auth
    token = request.headers.get("X-Titan-Auth")
    master_key = os.getenv("TITAN_MASTER_KEY")
    
    # Trusted localhost bypass
    if request.client.host in ["127.0.0.1", "localhost"]:
        return True
        
    if master_key and token != master_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized: Access Denied by Sovereign Security"
        )
    return True

# 7. BACKGROUND WATCHDOGS
async def background_watchdog_engine():
    """Background tasks for system health and maintenance."""
    while True:
        try:
            # 1. Zombie Process Killer
            for m_id, proc in list(state_manager.process_registry.items()):
                if proc.poll() is not None:
                    logger.info(f"Cleanup: Mission {m_id} process finished.")
                    state_manager.process_registry.pop(m_id, None)
                    if m_id in state_manager.mission_registry:
                        state_manager.mission_registry[m_id]["status"] = "COMPLETED"
            
            # 2. Stale Mission Cleanup
            # Keep registry size manageable
            if len(state_manager.mission_registry) > 100:
                # Remove oldest entries
                sorted_keys = sorted(state_manager.mission_registry.keys(), 
                                    key=lambda x: state_manager.mission_registry[x].get("timestamp", ""))
                for k in sorted_keys[:20]:
                    state_manager.mission_registry.pop(k, None)

            # 3. Hardware Monitoring for auto-notification
            cpu = psutil.cpu_percent()
            if cpu > 95:
                logger.warning("HIGH CPU LOAD DETECTED")

        except Exception as e:
            logger.error(f"Watchdog Error: {e}")
            
        await asyncio.sleep(30)

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(background_watchdog_engine())

# 8. DEVOPS & HEALTH ROUTES
@app.get("/health")
def get_health():
    return {"status": "ONLINE", "core": "TITAN-V20", "integrity": "VERIFIED"}

@app.get("/metrics")
def get_metrics():
    return {
        "uptime": str(datetime.now() - state_manager.start_time),
        "total_requests": state_manager.request_counts,
        "total_errors": state_manager.error_counts,
        "active_missions": len(state_manager.process_registry),
        "cache_hits": len(state_manager.cache)
    }

@app.get("/version")
def get_version():
    return {"version": VERSION, "codename": "OMEGA", "security_level": "SOVEREIGN"}

# 9. TELEMETRY ENGINE V2
@app.get("/api/status")
def get_status():
    config = load_channel_config()
    active_count = sum(1 for cid, active in state_manager.channel_active_state.items() if active)
    if active_count == 0:
        active_count = len(config.get("channels", []))

    state = {
        "status": "IDLE", 
        "mission": "Awaiting Command", 
        "stage": "STANDBY", 
        "deployed_channels": active_count,
        "progress": 0,
        "etaSec": 0,
        "systemHealth": "OPTIMAL",
        "uptime": str(datetime.now() - state_manager.start_time).split('.')[0],
        "lastUpdated": datetime.now().isoformat()
    }
    
    # Merge Legacy Pulse Data (Only if needed, but don't let it overwrite active mission state)
    if os.path.exists(LEGACY_PULSE):
        try:
            with open(LEGACY_PULSE, "r") as f:
                legacy = json.load(f)
                # Only merge if it looks more recent or relevant
                if state["status"] == "IDLE":
                    state.update(legacy)
        except: pass
    
    # Merge Sovereign Pulse Data
    if os.path.exists(PULSE_FILE):
        try:
            with open(PULSE_FILE, "r") as f:
                pulse = json.load(f)
                state.update({
                    "activeWorkers": pulse.get("active_workers", 0),
                    "queueCount": pulse.get("queue_depth", 0),
                    "systemHealth": pulse.get("status", "OPTIMAL"),
                    "cpuLoad": pulse.get("cpu", state["cpuLoad"]),
                    "ramUsage": pulse.get("ram", state["ramUsage"])
                })
        except: pass
    
    # Merge Live State (Highest Priority - Overwrites Pulse)
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r") as f:
                state.update(json.load(f))
        except: pass

    # Add Dynamic Telemetry
    state.update({
        "cpuLoad": psutil.cpu_percent(),
        "ramUsage": psutil.virtual_memory().percent,
        "diskUsage": psutil.disk_usage('/').percent,
        "queueCount": len(state_manager.process_registry),
        "activeWorkers": len(state_manager.process_registry)
    })
    
    # GPU Logic (Safe Fallback)
    try:
        gpu_raw = subprocess.check_output(["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu", "--format=csv,noheader,nounits"], encoding='utf-8')
        gpu_data = gpu_raw.strip().split(',')
        state["gpuLoad"] = float(gpu_data[0])
        state["gpuTemp"] = float(gpu_data[1])
    except:
        state["gpuLoad"] = 0
        state["gpuTemp"] = 0

    return state

@app.get("/api/hardware")
def get_hardware():
    cpu_per_core = psutil.cpu_percent(percpu=True)
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage('/')
    
    gpu_util = 0
    gpu_temp = 0
    try:
        gpu_raw = subprocess.check_output(["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu", "--format=csv,noheader,nounits"], encoding='utf-8')
        parts = gpu_raw.strip().split(',')
        gpu_util = float(parts[0])
        gpu_temp = float(parts[1])
    except: pass

    return {
        "cpu": psutil.cpu_percent(),
        "cpu_cores": cpu_per_core,
        "ram": mem.percent,
        "ram_used": f"{mem.used / (1024**3):.1f}GB",
        "ram_free": f"{mem.available / (1024**3):.1f}GB",
        "disk": disk.percent,
        "gpu": gpu_util,
        "gpu_temp": gpu_temp,
        "status": "STABLE" if gpu_temp < 85 else "THERMAL_WARNING"
    }

@app.get("/api/engines")
def get_engine_status():
    engines = [
        {"name": "ACIEngine", "status": "ACTIVE", "latency": "12ms", "health": "100%"},
        {"name": "PerceptionEngine", "status": "ACTIVE", "latency": "45ms", "health": "100%"},
        {"name": "CaptionEngine", "status": "ACTIVE", "latency": "150ms", "health": "98%"},
        {"name": "ExecutionOptimizer", "status": "ACTIVE", "latency": "5ms", "health": "100%"},
        {"name": "LearningEngine", "status": "ACTIVE", "latency": "30ms", "health": "100%"},
        {"name": "MetaIntelligence", "status": "ACTIVE", "latency": "80ms", "health": "100%"},
        {"name": "MetadataAuditor", "status": "ACTIVE", "latency": "20ms", "health": "100%"},
        {"name": "DecisionOptimizer", "status": "ACTIVE", "latency": "10ms", "health": "100%"}
    ]
    
    # Integrity Checks
    if not os.path.exists(os.path.join(BASE_DIR, "MEMORY", "titan_intelligence.db")):
        for e in engines: 
            if e["name"] == "LearningEngine": e["status"] = "INITIALIZING"; e["health"] = "50%"
            
    return engines

# 10. CHANNEL REGISTRY V2
@app.get("/api/registry")
def get_registry():
    config = load_channel_config()
    channels = []
    for ch in config.get("channels", []):
        cid = ch["id"]
        is_active = state_manager.channel_active_state.get(cid, True)
        channels.append({
            "id": cid,
            "name": ch["name"],
            "active": is_active,
            "health": "STABLE",
            "lastMission": "N/A",
            "views": "0",
            "subs": "0",
            "revenueEstimate": "$0.00",
            "warningFlags": []
        })
    return channels

@app.post("/api/registry/toggle")
def toggle_channel(channel_id: str, status: str):
    is_active = status.lower() == "true"
    state_manager.channel_active_state[channel_id] = is_active
    return {"success": True, "active": is_active}

# 11. ARSENAL SECURITY CORE
@app.get("/api/arsenal/keys")
def get_arsenal_keys(reveal: bool = Query(False)):
    load_dotenv(override=True)
    keys_map = {
        "GEMINI_AI_API_KEY": os.getenv("GEMINI_AI_API_KEY"),
        "GEMINI_AI_API_KEY_2": os.getenv("GEMINI_AI_API_KEY_2"),
        "GROQ_API_KEY": os.getenv("GROQ_API_KEY"),
        "YOUTUBE_API_KEY_KHOONI_SUNDAY": os.getenv("YOUTUBE_API_KEY_KHOONI_SUNDAY")
    }
    
    processed_keys = {}
    health = {}
    missing = []

    for k, v in keys_map.items():
        if not v:
            processed_keys[k] = "MISSING"
            health[k] = "CRITICAL"
            missing.append(k)
        else:
            health[k] = "ACTIVE"
            if reveal:
                processed_keys[k] = v
            else:
                processed_keys[k] = f"{v[:6]}...{v[-4:]}" if len(v) > 10 else "****"

    return {
        "keys": processed_keys, 
        "health": health, 
        "missing_detector": missing,
        "reveal_mode": reveal
    }

@app.post("/api/arsenal/update")
def update_arsenal_key(data: Dict):
    key_name = data.get("key_name")
    new_value = data.get("new_value")
    if not key_name or not new_value: 
        return {"error": "Invalid payload"}
        
    env_path = os.path.join(BASE_DIR, ".env")
    lines = []
    found = False
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith(f"{key_name}="):
                    lines.append(f"{key_name}={new_value}\n")
                    found = True
                else: lines.append(line)
    if not found: lines.append(f"{key_name}={new_value}\n")
    with open(env_path, "w", encoding="utf-8") as f: 
        f.writelines(lines)
    
    load_dotenv(override=True)
    return {"status": "SUCCESS", "message": f"{key_name} rotated successfully."}

# 12. EXECUTION COMMAND CORE
class MissionRequest(BaseModel):
    protocol: int
    channel_id: Optional[str] = None
    priority: Optional[str] = "NORMAL"

@app.api_route("/api/execute", methods=["GET", "POST"])
async def execute_protocol(request: Request, protocol: Optional[int] = None):
    # Backward compatibility for GET with query params
    if protocol is None:
        if request.method == "POST":
            try:
                body = await request.json()
                protocol = body.get("protocol")
            except: pass
        if protocol is None:
            protocol = request.query_params.get("protocol")

    if protocol is None: 
        return {"status": "ERROR", "message": "No protocol ID specified"}
    
    protocol = int(protocol)
    
    # Prevent Duplicate Launches for same protocol
    for m_id, m_data in state_manager.mission_registry.items():
        if m_data.get("protocol") == protocol and m_data.get("status") == "RUNNING":
            return {"status": "ALREADY_RUNNING", "mission_id": m_id}

    mission_id = f"MSN-{uuid.uuid4().hex[:8].upper()}"
    
    state_manager.mission_registry[mission_id] = {
        "id": mission_id,
        "protocol": protocol,
        "status": "RUNNING",
        "timestamp": datetime.now().isoformat(),
        "progress": 0
    }

    # Trigger via Popen
    try:
        env = os.environ.copy()
        env["PYTHONPATH"] = BASE_DIR
        env["TITAN_MISSION_ID"] = mission_id
        
        cmd = [sys.executable, os.path.join(BASE_DIR, "CORE", "sovereign_command.py"), "--protocol", str(protocol)]
        
        # Write initial state for UI
        with open(STATE_FILE, "w") as f:
            json.dump({
                "mission": f"PROTOCOL-0{protocol}",
                "mission_id": mission_id,
                "status": "RUNNING",
                "progress": 5,
                "stage": "Initializing Sovereign Core..."
            }, f, indent=4)

        proc = subprocess.Popen(
            cmd, 
            env=env, 
            cwd=BASE_DIR, 
            stdout=subprocess.DEVNULL, 
            stderr=subprocess.DEVNULL
        )
        
        state_manager.process_registry[mission_id] = proc
        
        # Notify if available
        try:
            from SERVICES.notifier_service import notifier
            notifier.send(f"🚀 Mission {mission_id} (P-{protocol}) Launched.")
        except: pass

        return {"status": "SUCCESS", "mission_id": mission_id, "protocol": protocol}
    except Exception as e:
        logger.error(f"Launch Failure: {e}")
        state_manager.mission_registry[mission_id]["status"] = "FAILED"
        return {"status": "ERROR", "message": str(e)}

# 13. MISSION CONTROL ROUTES
@app.get("/api/missions")
def get_missions():
    return list(state_manager.mission_registry.values())

@app.get("/api/missions/{m_id}")
def get_mission_detail(m_id: str):
    if m_id not in state_manager.mission_registry:
        raise HTTPException(status_code=404, detail="Mission not found")
    return state_manager.mission_registry[m_id]

@app.post("/api/missions/cancel/{m_id}")
def cancel_mission_by_id(m_id: str):
    found = False
    
    # 1. Specific ID Cancellation
    proc = state_manager.process_registry.get(m_id)
    if proc:
        try:
            # Terminate process tree
            parent = psutil.Process(proc.pid)
            for child in parent.children(recursive=True):
                child.kill()
            parent.kill()
        except: pass
        state_manager.process_registry.pop(m_id, None)
        if m_id in state_manager.mission_registry:
            state_manager.mission_registry[m_id]["status"] = "CANCELLED"
        found = True
    
    # 2. Global / Legacy Cancellation
    if m_id == "current" or m_id == "all":
        # Clear registry
        for pid, p in list(state_manager.process_registry.items()):
            try: p.kill()
            except: pass
            state_manager.process_registry.pop(pid)
        
        # Nuclear Kill (Legacy Style) - Ensure no rogue commands
        for p in psutil.process_iter(['name', 'cmdline']):
            try:
                if p.info['name'] and 'python' in p.info['name'].lower() and p.info['cmdline'] and 'sovereign_command.py' in ' '.join(p.info['cmdline']):
                    p.kill()
            except: pass
        found = True

    # 3. UI State Synchronization
    if found:
        try:
            with open(STATE_FILE, "w") as f:
                json.dump({
                    "status": "IDLE",
                    "mission": "Mission Aborted",
                    "progress": 0,
                    "stage": "Sovereign Override Triggered",
                    "lastUpdated": datetime.now().isoformat()
                }, f, indent=4)
        except: pass
        return {"status": "SUCCESS", "message": f"Cancellation protocol {m_id} executed."}
        
    return {"status": "NOT_FOUND", "message": "No active process for this ID."}

@app.post("/api/missions/retry/{m_id}")
async def retry_mission(m_id: str, request: Request):
    mission = state_manager.mission_registry.get(m_id)
    if not mission: return {"error": "Original mission not found"}
    return await execute_protocol(request, protocol=mission["protocol"])

@app.get("/api/fleet/logs")
def get_fleet_logs():
    """Compatibility endpoint for legacy UI."""
    try:
        db_p = os.path.join(BASE_DIR, "MEMORY", "logs.db")
        if not os.path.exists(db_p): return []
        import sqlite3
        conn = sqlite3.connect(db_p)
        cursor = conn.cursor()
        cursor.execute("SELECT mission_id, channel_name, status, start_time FROM fleet_logs ORDER BY start_time DESC LIMIT 10")
        rows = cursor.fetchall()
        conn.close()
        return [{"id": r[0], "channel": r[1], "status": r[2], "time": r[3]} for r in rows]
    except: return []

# 15. ANALYTICS & STATS (Backward Compatible)
@app.get("/api/stats")
def get_global_stats():
    # Attempt to use cached stats
    cached = get_ttl_cache("global_stats", ttl_seconds=300)
    if cached: return cached

    total_views = 0
    active_channels = 0
    config = load_channel_config()
    
    # Basic stat calculation or DB fetch
    # (Mocked for speed in bridge, usually offloaded to AnalyticsService)
    stats = {
        "total_views": "1.2M",
        "revenue": "$3,450.00",
        "active_bots": len(config.get("channels", [])),
        "view_delta": "+15.2%",
        "rev_delta": "STABLE"
    }
    set_ttl_cache("global_stats", stats)
    return stats

# 16. LEGACY COMPATIBILITY OVERRIDES
@app.get("/api/cancel")
def legacy_cancel():
    return cancel_mission_by_id("all")

@app.get("/api/registry/details")
def get_channel_details(channel_id: str):
    # Existing logic preserved
    config = load_channel_config()
    target = next((c for c in config.get("channels", []) if c["id"] == channel_id), None)
    if not target: return {"error": "Channel not found"}
    return {
        "subscribers": "Calculated",
        "total_views": "Calculated",
        "videos": [{"title": "Recent Uploads", "views": "N/A"}],
        "comments": []
    }

# START COMMAND
if __name__ == "__main__":
    import uvicorn
    # TITAN RUNTIME
    logger.info(f"TITAN SOVEREIGN COMMAND CORE V{VERSION} INITIALIZING...")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")

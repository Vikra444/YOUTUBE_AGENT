"""
V10 TITAN IMPERIAL UPLOADER EDITION
Global Distribution Gatekeeper
"Revenue Never Sleeps."
"""
import os
import json
import time
import hashlib
import sqlite3
import tempfile
import logging
import threading
from datetime import datetime, date
from typing import Dict, List, Optional, Any, Tuple

from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

# Titan Framework Bridges
from CORE.exceptions import ExternalAPIError, RateLimitError, SecurityError

def get_authenticated_service(cred_path: str, service_name="youtube", version="v3"):
    """Sovereign Authentication Bridge with Multi-Channel support."""
    scopes = [
        "https://www.googleapis.com/auth/youtube.upload",
        "https://www.googleapis.com/auth/youtube.force-ssl"
    ]
    token_p = os.path.join(os.path.dirname(cred_path), "token.json")
    creds = None
    
    if os.path.exists(token_p):
        creds = Credentials.from_authorized_user_file(token_p, scopes)
    
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(cred_path, scopes)
            creds = flow.run_local_server(port=0)
        with open(token_p, "w") as token:
            token.write(creds.to_json())
            
    return build(service_name, version, credentials=creds)

class YouTubeUploader:
    def __init__(self, channel_id: str, credentials_path: str):
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.channel_id = channel_id
        self.credentials_path = credentials_path
        self.logger = self._setup_logger()
        
        # Paths
        self.live_p = os.path.join(self.base_dir, "MEMORY", "upload_live.json")
        self.history_db = os.path.join(self.base_dir, "MEMORY", "upload_history.db")
        self.sessions_p = os.path.join(self.base_dir, "MEMORY", "upload_sessions.json")
        self.quota_p = os.path.join(self.base_dir, "MEMORY", "quota_tracker.json")
        
        self.lock = threading.Lock()
        self.youtube = get_authenticated_service(credentials_path)
        self._init_history_db()

    def _setup_logger(self):
        logger = logging.getLogger("IMPERIAL_UPLOADER")
        logger.setLevel(logging.INFO)
        if not logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter('%(asctime)s | [IMPERIAL] | %(message)s'))
            logger.addHandler(handler)
        return logger

    def _init_history_db(self):
        with sqlite3.connect(self.history_db) as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS uploads (hash TEXT PRIMARY KEY, video_id TEXT, ts TEXT)")

    def _save_atomic_json(self, path: str, data: Any):
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path))
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
        except OSError:
            if os.path.exists(tmp): os.remove(tmp)

    def _get_file_hash(self, path: str) -> str:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                h.update(chunk)
        return h.hexdigest()

    def upload_video(self, video_path: str, metadata: dict, schedule_time: Optional[str] = None) -> Optional[str]:
        """True Resumable Imperial Upload with Progress Tracking."""
        try:
            # 1. Duplicate Shield
            file_hash = self._get_file_hash(video_path)
            with sqlite3.connect(self.history_db) as conn:
                res = conn.execute("SELECT video_id FROM uploads WHERE hash=?", (file_hash,)).fetchone()
                if res:
                    self.logger.warning(f"Duplicate detected! Already uploaded as {res[0]}")
                    return res[0]

            # 2. Metadata Governor
            if not self._validate_metadata(metadata):
                raise SecurityError("Metadata contains risky content. Blocked.")

            # 3. Preparation
            body = {
                'snippet': {
                    'title': metadata.get('title', 'Untitled'),
                    'description': metadata.get('description', ''),
                    'tags': metadata.get('tags', []),
                    'categoryId': metadata.get('category', '24')
                },
                'status': {
                    'privacyStatus': 'private' if schedule_time else 'public',
                    'selfDeclaredMadeForKids': False
                }
            }
            if schedule_time:
                body['status']['publishAt'] = schedule_time

            # 4. Resumable Chunk Uploader
            media = MediaFileUpload(video_path, chunksize=1024*1024*5, resumable=True) # 5MB Chunks
            request = self.youtube.videos().insert(part=','.join(body.keys()), body=body, media_body=media)
            
            response = None
            start_time = time.time()
            self.logger.info(f"Imperial Upload Initiated: {os.path.basename(video_path)}")

            while response is None:
                status, response = request.next_chunk()
                if status:
                    progress = int(status.progress() * 100)
                    elapsed = time.time() - start_time
                    speed = (status.resumable_progress / 1024 / 1024) / elapsed if elapsed > 0 else 0
                    self._update_live_telemetry(video_path, progress, speed)
                    self.logger.info(f"Progress: {progress}% | Speed: {speed:.2f} MB/s")

            video_id = response.get('id')
            self.logger.info(f"Upload Success! Video ID: {video_id}")

            # 5. Post-Upload Automation
            self._record_success(file_hash, video_id)
            self._attach_thumbnail(video_id, video_path)
            
            if metadata.get('playlist_id'):
                self.add_to_playlist(video_id, metadata['playlist_id'])
            
            return video_id

        except Exception as e:
            self.logger.error(f"Upload Failed: {e}")
            return None

    def _validate_metadata(self, meta: dict) -> bool:
        risky_words = ["hack", "crack", "free money", "scam"]
        full_text = f"{meta.get('title', '')} {meta.get('description', '')}".lower()
        return not any(w in full_text for w in risky_words)

    def _update_live_telemetry(self, path, progress, speed):
        data = {
            "channel_id": self.channel_id,
            "filename": os.path.basename(path),
            "progress": progress,
            "speed_mbps": round(speed, 2),
            "ts": datetime.now().isoformat()
        }
        self._save_atomic_json(self.live_p, data)

    def _record_success(self, file_hash, video_id):
        with sqlite3.connect(self.history_db) as conn:
            conn.execute("INSERT INTO uploads (hash, video_id, ts) VALUES (?,?,?)",
                         (file_hash, video_id, datetime.now().isoformat()))

    def _attach_thumbnail(self, video_id, video_path):
        thumb_path = video_path.rsplit('.', 1)[0] + ".jpg"
        if os.path.exists(thumb_path):
            try:
                self.youtube.thumbnails().set(videoId=video_id, media_body=MediaFileUpload(thumb_path)).execute()
                self.logger.info("Custom Thumbnail Attached.")
            except Exception as e:
                self.logger.warning(f"Thumbnail failed: {e}")

    def add_to_playlist(self, video_id, playlist_id):
        try:
            self.youtube.playlistItems().insert(part="snippet", body={
                "snippet": {
                    "playlistId": playlist_id,
                    "resourceId": {"kind": "youtube#video", "videoId": video_id}
                }
            }).execute()
            self.logger.info(f"Added to Playlist: {playlist_id}")
        except: pass

    def post_and_pin_comment(self, video_id, text):
        try:
            res = self.youtube.commentThreads().insert(part="snippet", body={
                "snippet": {
                    "videoId": video_id,
                    "topLevelComment": {"snippet": {"textOriginal": text}}
                }
            }).execute()
            comment_id = res['snippet']['topLevelComment']['id']
            # Pinning requires special permissions/manual for some APIs, usually done via Web
            self.logger.info(f"Sentient Comment Posted: {comment_id}")
        except: pass

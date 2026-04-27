"""
V6 TITAN SOVEREIGN EXCEPTIONS: ASCENSION EDITION
Industrial-grade Exception Framework with Severity, Retry Intelligence, and Forensic Support.
"""
from datetime import datetime
from typing import Optional, Dict, Any
import traceback

# --- SOVEREIGN CONSTANTS ---
class Severity:
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"

class Action:
    RETRY = "RETRY"
    THROTTLE = "THROTTLE"
    HOLD = "HOLD"
    DISABLE_CHANNEL = "DISABLE_CHANNEL"
    LOCKDOWN = "LOCKDOWN"

class TitanBaseError(Exception):
    """Base class for all Titan Empire exceptions with forensic intelligence."""
    def __init__(
        self, 
        message: str, 
        channel_id: Optional[str] = None, 
        mission_id: Optional[str] = None,
        severity: str = Severity.MEDIUM,
        suggested_action: str = Action.HOLD,
        retryable: bool = False,
        retry_delay_sec: int = 60,
        max_retries: int = 3
    ):
        super().__init__(message)
        self.message = message
        self.channel_id = channel_id
        self.mission_id = mission_id
        self.timestamp = datetime.now().isoformat()
        self.severity = severity
        self.suggested_action = suggested_action
        self.retryable = retryable
        self.retry_delay_sec = retry_delay_sec
        self.max_retries = max_retries
        self.trace = traceback.format_exc()
        self.classification = "UNKNOWN"

    def to_dict(self) -> Dict[str, Any]:
        """Exports the exception as a dictionary for industrial logging."""
        return {
            "type": self.__class__.__name__,
            "message": self.message,
            "channel_id": self.channel_id,
            "mission_id": self.mission_id,
            "timestamp": self.timestamp,
            "severity": self.severity,
            "classification": self.classification,
            "suggested_action": self.suggested_action,
            "retryable": self.retryable,
            "traceback": self.trace
        }

    def __str__(self) -> str:
        """Forensic readable formatting."""
        return f"[{self.severity}] {self.__class__.__name__}: {self.message} (Channel: {self.channel_id}, Mission: {self.mission_id})"

# --- CATEGORY: RESOURCE ERRORS ---
class ResourceError(TitanBaseError):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.classification = "RESOURCE"
        self.suggested_action = Action.THROTTLE

class GPUOverheatError(ResourceError): pass
class StorageCriticalError(ResourceError): pass
class RAMExhaustedError(ResourceError): pass
class CPUOverloadError(ResourceError): pass
class VRAMCriticalError(ResourceError): pass

# --- CATEGORY: CONFIG & SCHEMA ERRORS ---
class ConfigError(TitanBaseError):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.classification = "CONFIG"
        self.severity = Severity.HIGH
        self.suggested_action = Action.DISABLE_CHANNEL

class ChannelSchemaError(ConfigError): pass
class UnauthorizedConfigMutationError(ConfigError): 
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.severity = Severity.CRITICAL
        self.suggested_action = Action.LOCKDOWN

# --- CATEGORY: EXECUTION & ENGINE ERRORS ---
class EngineError(TitanBaseError):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.classification = "ENGINE"
        self.retryable = True

class RenderTimeoutError(EngineError): pass
class EngineCrashError(EngineError): pass
class MetadataGenerationError(EngineError): pass
class UploadPackagingError(EngineError): pass
class ValidationError(EngineError):
    """Raised when content or asset fails an integrity or compliance check."""
    pass
class DuplicateContentError(EngineError):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.retryable = False
        self.suggested_action = Action.HOLD

# --- CATEGORY: API & EXTERNAL ERRORS ---
class ExternalAPIError(TitanBaseError):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.classification = "EXTERNAL"
        self.retryable = True

class QuotaExceededError(ExternalAPIError):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.retryable = False
        self.severity = Severity.HIGH
        self.suggested_action = Action.HOLD

class AuthExpiredError(ExternalAPIError):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.severity = Severity.HIGH
        self.suggested_action = Action.DISABLE_CHANNEL

class RateLimitError(ExternalAPIError):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.retry_delay_sec = 3600 # 1 hour default

class UploadRejectedError(ExternalAPIError):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.retryable = False

class NetworkStallError(ExternalAPIError): pass

# --- CATEGORY: SECURITY & INTEGRITY ERRORS ---
class SecurityError(TitanBaseError):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.classification = "SECURITY"
        self.severity = Severity.CRITICAL
        self.suggested_action = Action.LOCKDOWN

class UnauthorizedEngineError(SecurityError): pass
class ConfigTamperError(SecurityError): pass
class VaultTamperError(SecurityError): pass

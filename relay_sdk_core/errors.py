"""Neutral error taxonomy + visible error log (single responsibility).

Rule (Sit): SDK must never crash on weird input and never swallow an
error silently. Every failure is classified into a neutral code,
recorded in the error log, and surfaced to the caller/state machine.
No transport vocabulary in codes shown to integrators.
"""
import threading, time
from collections import deque

CODES = {
    "invalid_input": "input failed validation",
    "decode_failed": "payload could not be decoded",
    "verify_failed": "signature or integrity check failed",
    "crypto_failed": "decryption failed; session aborted",
    "transport_unavailable": "connection unavailable",
    "timeout": "operation timed out",
    "peer_rejected": "peer rejected the message",
    "quota_exceeded": "quota exceeded",
    "internal": "internal error (see error log)",
}


class RelayError(Exception):
    """Classified, integrator-visible error. code is neutral/stable."""
    def __init__(self, code, detail=""):
        self.code = code if code in CODES else "internal"
        self.detail = str(detail)[:200]
        super().__init__(f"{self.code}: {self.detail}" if self.detail else self.code)

    def to_dict(self):
        return {"error_code": self.code, "error": CODES[self.code],
                "detail": self.detail}


class ErrorLog:
    """Bounded in-memory ring; last errors always inspectable."""
    def __init__(self, cap=200):
        self._q = deque(maxlen=cap)
        self._lock = threading.Lock()

    def record(self, where, exc):
        entry = {"ts": time.time(), "where": where,
                 "type": type(exc).__name__, "detail": str(exc)[:200],
                 "code": getattr(exc, "code", None) or classify(exc)}
        with self._lock:
            self._q.append(entry)
        print(f"[error] {where}: {entry['code']} {entry['type']}: {entry['detail']}",
              flush=True)
        return entry

    def entries(self):
        with self._lock:
            return list(self._q)

    def clear(self):
        with self._lock:
            self._q.clear()


ERROR_LOG = ErrorLog()


def classify(exc):
    name = type(exc).__name__
    if name in ("CryptoFailure", "ProcessingDecryptFailure"):
        return "crypto_failed"
    if name in ("Reject", "CamouflageError", "CoverTrafficError",
                "CertificateError", "EpochError", "ValueError"):
        return "invalid_input"
    if name in ("ConnectionError", "OSError"):
        return "transport_unavailable"
    if name == "TimeoutError":
        return "timeout"
    if name == "QuotaExceeded":
        return "quota_exceeded"
    if name in ("KeyError", "TypeError", "AttributeError", "IndexError",
                "UnicodeDecodeError", "JSONDecodeError", "binascii.Error"):
        return "decode_failed"
    return "internal"


def guard(where, fn, default=None):
    """Run fn; on failure record + return default. Never silent, never crash.
    Use only where continuing is safe (callbacks, heartbeat, cleanup)."""
    try:
        return fn()
    except Exception as e:
        ERROR_LOG.record(where, e)
        return default

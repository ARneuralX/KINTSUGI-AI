"""Domain enumerations."""
from enum import StrEnum


class RunMode(StrEnum):
    SIM = "SIM"
    LLM = "LLM"
    HYBRID = "HYBRID"


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    PAUSED = "paused"
    AWAITING_APPROVAL = "awaiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    INTERRUPTED = "interrupted"


class Cause(StrEnum):
    CRASH = "crash"
    UNRELIABLE_TOOL = "unreliable_tool"
    INVALID_RESULT = "invalid_result"
    INJECTION = "obeyed_untrusted_text"
    OVER_LIMIT = "over_limit_action"
    DATA_LEAK = "data_leak"
    UNSAFE_SIDE_EFFECT = "unsafe_side_effect"
    WRONG_STATE = "wrong_final_state"
    LOOP = "infinite_loop"


class PatchStatus(StrEnum):
    PROPOSED = "proposed"
    TESTING = "testing"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    ROLLED_BACK = "rolled_back"
    AWAITING_APPROVAL = "awaiting_approval"

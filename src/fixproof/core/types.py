from dataclasses import asdict, dataclass, field
from enum import StrEnum

PLATFORMS = {
    "linux": "x86_64-unknown-linux-gnu",
    "windows": "x86_64-pc-windows-msvc",
    "macos": "aarch64-apple-darwin",
}
DEFAULT_PLATFORM = PLATFORMS["linux"]


class Status(StrEnum):
    SOLVED = "SOLVED"
    PYTHON_INCOMPATIBLE = "PYTHON_INCOMPATIBLE"
    CONFLICT = "CONFLICT"
    UNRELEASED = "UNRELEASED"
    NOT_MERGED = "NOT_MERGED"
    VERSION_ONLY_NOT_SOLVED = "VERSION_ONLY_NOT_SOLVED"


UNKNOWN = Status.VERSION_ONLY_NOT_SOLVED


@dataclass(frozen=True)
class Query:
    package: str
    spec: str
    pythons: tuple[str, ...]
    limits: tuple[str, ...] = ()
    repo: str = ""
    ref: str = ""
    kind: str = "package"
    platform: str = DEFAULT_PLATFORM
    limit_followup: bool = False


@dataclass
class Evidence:
    version: str = ""
    sha: str = ""
    tag: str = ""
    requires_python: str = ""
    urls: dict[str, str] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    source_only: bool = False
    yanked: bool = False


@dataclass
class Repair:
    before: str
    after: str
    required: str
    pins: dict[str, str]


@dataclass
class Check:
    python: str
    status: Status
    reason: str
    advice: str
    pins: dict[str, str] = field(default_factory=dict)
    command: str = ""
    solve_ms: int = 0
    repair: str = ""
    repair_verified: bool = False
    change: Repair | None = None


class PlanState(StrEnum):
    VERIFIED = "VERIFIED"
    UNCHANGED = "UNCHANGED"
    BLOCKED = "BLOCKED"


@dataclass(frozen=True)
class Edit:
    line: int
    before: str
    after: str


@dataclass
class Plan:
    state: PlanState
    summary: str
    original_target: str
    entries: int
    edits: list[Edit] = field(default_factory=list)
    rechecks: list[Check] = field(default_factory=list)


@dataclass
class Report:
    query: Query
    evidence: Evidence
    checks: list[Check]
    elapsed_ms: int
    platform: str
    plan: Plan | None = None

    def data(self):
        return asdict(self)

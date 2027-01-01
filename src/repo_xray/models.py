"""Data shared by terminal and report renderers."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ScanConfig:
    exclusions: tuple[str, ...] = ()
    max_depth: int | None = None
    max_file_bytes: int = 1_048_576
    respect_gitignore: bool = True

    def __post_init__(self) -> None:
        if self.max_depth is not None and self.max_depth < 0:
            raise ValueError("max_depth must be nonnegative")
        if self.max_file_bytes < 1:
            raise ValueError("max_file_bytes must be positive")


@dataclass
class Evidence:
    name: str
    path: str
    detail: str


@dataclass
class Dependency:
    name: str
    kind: str
    path: str


@dataclass
class Finding:
    kind: str
    path: str
    line: int | None = None
    detail: str = ""


@dataclass
class Skipped:
    path: str
    reason: str
    directory: bool = False


@dataclass
class FileRecord:
    path: str
    size: int
    status: str


@dataclass
class ImportAnalysis:
    circular_status: str = "Not checked"
    modules: dict[str, str] = field(default_factory=dict)
    edges: list[tuple[str, str]] = field(default_factory=list)
    cycles: list[list[str]] = field(default_factory=list)


@dataclass
class HistoryAnalysis:
    status: str = "Not checked"
    head: str | None = None
    detail: str = ""


@dataclass
class ScanResult:
    project: str
    timestamp: str
    tool_version: str
    schema_version: str
    languages: dict[str, int]
    technologies: list[Evidence]
    directories: list[str]
    structure_roles: dict[str, str]
    files: list[FileRecord]
    dependencies: list[Dependency]
    entry_points: list[Evidence]
    tests: list[Evidence]
    health: list[Finding]
    imports: ImportAnalysis
    history: HistoryAnalysis
    skipped: list[Skipped]
    coverage: dict[str, int]
    limitations: list[str]

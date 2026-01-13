"""
Pydantic models for API requests and responses.
"""

from datetime import datetime
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


# =============================================================================
# Repository Analysis Models
# =============================================================================

class AnalyzeRequest(BaseModel):
    """Request to analyze a repository."""
    force_reclone: bool = Field(
        default=False,
        description="Force re-clone even if repo exists"
    )
    force_reindex: bool = Field(
        default=False,
        description="Force re-index even if embeddings exist"
    )


class AnalysisStatus(BaseModel):
    """Status of repository analysis."""
    status: str  # "not_started", "cloning", "parsing", "embedding", "complete", "error"
    progress: float = Field(default=0.0, ge=0.0, le=100.0)
    message: str = ""
    classes_parsed: int = 0
    entities_found: int = 0
    services_found: int = 0
    repositories_found: int = 0
    controllers_found: int = 0
    tables_found: int = 0
    embeddings_stored: int = 0


class ClassSummary(BaseModel):
    """Summary of a Java class."""
    name: str
    package: str
    type: str  # "class", "interface", "enum"
    annotations: List[str] = []
    is_entity: bool = False
    is_service: bool = False
    is_repository: bool = False
    is_controller: bool = False
    table_name: Optional[str] = None
    method_count: int = 0
    field_count: int = 0


class TableSummary(BaseModel):
    """Summary of a database table."""
    name: str
    entity_class: Optional[str] = None
    column_count: int = 0
    source: str = "unknown"


class RepositorySummary(BaseModel):
    """Summary of analyzed repository."""
    clone_url: str
    branch: str
    total_classes: int
    entities: List[ClassSummary] = []
    services: List[ClassSummary] = []
    repositories: List[ClassSummary] = []
    controllers: List[ClassSummary] = []
    tables: List[TableSummary] = []
    last_analyzed: Optional[datetime] = None


# =============================================================================
# Chat/Q&A Models
# =============================================================================

class ChatMessage(BaseModel):
    """A chat message."""
    role: str = Field(..., pattern="^(user|assistant|system)$")
    content: str


class ChatRequest(BaseModel):
    """Request for chat/Q&A."""
    question: str = Field(..., min_length=1, max_length=2000)
    filter_type: Optional[str] = Field(
        default=None,
        pattern="^(entity|service|repository|controller)$",
        description="Filter results to specific component type"
    )
    n_results: int = Field(default=5, ge=1, le=20)


class SourceInfo(BaseModel):
    """Information about a source code chunk."""
    content: str
    file_path: str
    class_name: str = ""
    chunk_type: str = ""
    relevance_rank: int = 0


class ChatResponse(BaseModel):
    """Response from chat/Q&A."""
    answer: str
    sources: List[SourceInfo] = []
    query: str


# =============================================================================
# Flow Diagram Models
# =============================================================================

class FlowNode(BaseModel):
    """A node in a flow diagram."""
    id: str
    label: str
    type: str  # "controller", "service", "repository", "entity", "table"
    metadata: Dict[str, Any] = {}


class FlowEdge(BaseModel):
    """An edge in a flow diagram."""
    source: str
    target: str
    label: str = ""


class FlowDiagram(BaseModel):
    """Flow diagram data."""
    nodes: List[FlowNode] = []
    edges: List[FlowEdge] = []
    tables: List[str] = []
    mermaid_code: str = ""


class FlowRequest(BaseModel):
    """Request for flow diagram."""
    question: str = Field(..., min_length=1)
    include_tables: bool = True


class FlowResponse(BaseModel):
    """Response with flow diagram."""
    answer: str
    flow: FlowDiagram
    sources: List[Dict[str, Any]] = []


# =============================================================================
# Log Analysis Models
# =============================================================================

class LogAnalysisRequest(BaseModel):
    """Request for log analysis."""
    error_log: str = Field(..., min_length=1, description="Error log content")
    timestamp: Optional[str] = Field(default=None, description="Timestamp to search for")


class RemoteLogRequest(BaseModel):
    """Request to analyze remote log file."""
    host: str
    port: int = 22
    username: str
    password: str
    log_file_path: str
    timestamp: Optional[str] = None
    error_pattern: Optional[str] = None
    context_lines: int = Field(default=50, ge=10, le=500)


class LogAnalysisResponse(BaseModel):
    """Response from log analysis."""
    analysis: str
    error_info: Dict[str, str] = {}
    related_code: List[Dict[str, Any]] = []
    affected_tables: List[str] = []
    root_cause: str = ""
    suggested_fixes: List[str] = []


# =============================================================================
# Health/Status Models
# =============================================================================

class HealthResponse(BaseModel):
    """API health status."""
    status: str = "ok"
    version: str = "1.0.0"
    repository_analyzed: bool = False
    embeddings_count: int = 0
    llm_loaded: bool = False

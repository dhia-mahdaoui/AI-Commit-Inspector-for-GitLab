from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

class DiffChunk(BaseModel):
    """Represents a single chunk of a diff, typically from a single file."""
    file_path: str
    diff_content: str
    # Optional: add line numbers or other metadata if needed
    # start_line: Optional[int] = None
    # end_line: Optional[int] = None

class CommitContext(BaseModel):
    """
    Represents the context for a given commit, including repository details,
    diffs, and other metadata.
    """
    project_id: int
    commit_sha: str
    repo_url: str
    repo_name: str
    branch_name: str
    diffs: List[DiffChunk]
    mr_id: Optional[str] = None
    mr_title: Optional[str] = None
    mr_description: Optional[str] = None

class Issue(BaseModel):
    """Represents a single issue found by a tool (e.g., SAST)."""
    file_path: str
    line: int
    severity: str # e.g., 'critical', 'high', 'medium', 'low'
    description: str
    rule_id: Optional[str] = None
    tool: str # e.g., 'snyk', 'custom-linter'

class RetrievalResult(BaseModel):
    """Represents a single retrieved document chunk for RAG."""
    file_path: str
    content: str
    score: float
    metadata: Dict[str, Any] = Field(default_factory=dict)

class ParsedLLMOutput(BaseModel):
    """A structured representation of the LLM's analysis."""
    summary_of_changes: str
    potential_issues_and_risks: List[str] = Field(default_factory=list)
    security_analysis: str
    suggestions_for_improvement: List[str] = Field(default_factory=list)

class LLMResponse(BaseModel):
    """Represents the final analysis response, including structured and raw output."""
    analysis: Optional[ParsedLLMOutput] = None
    raw_output: str
    sast_issues: List[Issue] = Field(default_factory=list)

class StatusResponse(BaseModel):
    """Represents the response for the /status/{commit_sha} endpoint."""
    commit_sha: str
    status: str # e.g., 'pending', 'in_progress', 'complete', 'failed'
    analysis: Optional[LLMResponse] = None
    error_message: Optional[str] = None

"""
Quality Audit Models - Adapted from AI-Nova-Writing-Assistant server/src/services/audit/auditSchemas.ts
Provides Pydantic-compatible schemas for chapter assessment and audit reporting.
"""

from pydantic import BaseModel, Field, model_validator
from typing import Optional, List, Dict, Any, Literal
from enum import Enum


# ==================== ENUMS ====================
AuditType = Literal["continuity", "character", "plot", "mode_fit"]
SeverityLiteral = Literal["low", "medium", "high", "critical"]
ContinueRecommendationLiteral = Literal["continue", "suggest_repair", "full_audit"]


class AuditTypeEnum(str, Enum):
    continuity = "continuity"
    character = "character"
    plot = "plot"
    mode_fit = "mode_fit"


class SeverityEnum(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class ContinueRecommendationEnum(str, Enum):
    continue_ = "continue"
    suggest_repair = "suggest_repair"
    full_audit = "full_audit"


# ==================== MODELS ====================


class QualityScorePartial(BaseModel):
    """Optional partial quality score fields."""
    coherence: Optional[int] = Field(default=None, ge=0, le=100)
    repetition: Optional[int] = Field(default=None, ge=0, le=100)
    pacing: Optional[int] = Field(default=None, ge=0, le=100)
    voice: Optional[int] = Field(default=None, ge=0, le=100)
    engagement: Optional[int] = Field(default=None, ge=0, le=100)
    overall: Optional[int] = Field(default=None, ge=0, le=100)


class ReviewIssue(BaseModel):
    """A single detected issue in a chapter."""
    severity: SeverityEnum
    category: str  # coherence, repetition, pacing, voice, engagement, logic
    evidence: str = Field(..., min_length=1)
    fix_suggestion: str = Field(..., min_length=1)


class AuditIssueOutput(BaseModel):
    """Simplified audit issue for output."""
    severity: SeverityEnum
    code: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    evidence: str = Field(..., min_length=1)
    fix_suggestion: str = Field(..., min_length=1)


class AuditReportOutput(BaseModel):
    """A complete audit report for one audit type."""
    audit_type: AuditTypeEnum
    overall_score: Optional[int] = Field(default=None, ge=0, le=100)
    summary: Optional[str] = None
    issues: Optional[List[AuditIssueOutput]] = Field(default_factory=list)


class FullAuditOutput(BaseModel):
    """Full audit result including all sections."""
    score: Optional[QualityScorePartial] = None
    issues: Optional[List[ReviewIssue]] = Field(default_factory=list)
    audit_reports: Optional[List[AuditReportOutput]] = Field(default_factory=list)


class LightAuditOutput(BaseModel):
    """Light assessment result with continuation recommendation."""
    score: QualityScorePartial = Field(default_factory=QualityScorePartial)
    summary: Optional[str] = None
    issues: List[ReviewIssue] = Field(default_factory=list)
    continue_recommendation: ContinueRecommendationEnum = ContinueRecommendationEnum.continue_
    should_run_full_audit: bool = False
    trigger_reasons: List[str] = Field(default_factory=list)


class LightAuditAssessment(BaseModel):
    """Combined light assessment with full score and detailed reports."""
    score: Any  # Will be defined later
    issues: List['ReviewIssue']
    summary: str
    continue_recommendation: ContinueRecommendationEnum
    should_run_full_audit: bool
    trigger_reasons: List[str]
    audit_reports: List[AuditReportOutput]


class QualityScore(BaseModel):
    """Complete quality score object (all dimensions)."""
    coherence: int = Field(ge=0, le=100)
    repetition: int = Field(ge=0, le=100)
    pacing: int = Field(ge=0, le=100)
    voice: int = Field(ge=0, le=100)
    engagement: int = Field(ge=0, le=100)
    overall: int = Field(ge=0, le=100)

    @model_validator(mode='after')
    def validate_overall(self):
        if self.overall == 0:
            self.overall = round((self.coherence + self.repetition + self.pacing + self.voice + self.engagement) / 5)
        return self


# Legacy category mapping for backward compatibility
LEGACY_CATEGORY_MAP: Dict[AuditTypeEnum, str] = {
    AuditTypeEnum.continuity: "coherence",
    AuditTypeEnum.character: "logic",
    AuditTypeEnum.plot: "pacing",
    AuditTypeEnum.mode_fit: "coherence",
}


def normalize_severity(sev: str) -> SeverityEnum:
    """Normalize severity string to enum."""
    try:
        return SeverityEnum(sev.lower())
    except ValueError:
        return SeverityEnum.medium


def normalize_score(score_dict: dict) -> "QualityScore":
    """Create QualityScore from dict, filling missing dims with 0."""
    return QualityScore(
        coherence=score_dict.get('coherence', 0),
        repetition=score_dict.get('repetition', 0),
        pacing=score_dict.get('pacing', 0),
        voice=score_dict.get('voice', 0),
        engagement=score_dict.get('engagement', 0),
        overall=score_dict.get('overall', 0),
    )

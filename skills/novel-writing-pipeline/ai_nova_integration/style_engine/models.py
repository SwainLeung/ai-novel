"""
Style Engine Models - Adapted from AI-Nova-Writing-Assistant 
server/src/prompting/prompts/style/style.promptSchemas.ts

Provides Pydantic-compatible schemas for style detection and anti-AI rule management.
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, Literal
from enum import Enum


# ==================== ENUMS ====================
StyleRuleType = Literal["style", "character", "forbidden", "risk", "encourage"]
AntiAiRuleTypeLiteral = Literal["forbidden", "risk", "encourage"]
SeverityLiteral = Literal["low", "medium", "high"]
StyleGroupLiteral = Literal["narrative", "language", "dialogue", "rhythm", "fingerprint"]
StyleDecisionLiteral = Literal["keep", "weaken", "remove"]


class StyleRuleTypeEnum(str, Enum):
    style = "style"
    character = "character"
    forbidden = "forbidden"
    risk = "risk"
    encourage = "encourage"


class AntiAiRuleTypeEnum(str, Enum):
    forbidden = "forbidden"
    risk = "risk"
    encourage = "encourage"


class SeverityEnum(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"


class StyleGroupEnum(str, Enum):
    narrative = "narrative"
    language = "language"
    dialogue = "dialogue"
    rhythm = "rhythm"
    fingerprint = "fingerprint"


class StylePresetKeyEnum(str, Enum):
    imitate = "imitate"
    balanced = "balanced"
    transfer = "transfer"


class StyleDecisionEnum(str, Enum):
    keep = "keep"
    weaken = "weaken"
    remove = "remove"


# ==================== MODELS ====================


class StyleRuleObject(BaseModel):
    """Generic style rule object with passthrough for arbitrary fields."""
    class Config:
        extra = 'allow'


class StyleFeature(BaseModel):
    """A single style feature that can be detected or enforced."""
    id: str = Field(..., min_length=1)
    group: StyleGroupEnum = Field(...)
    label: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    evidence: str = Field(..., min_length=1)
    importance: float
    imitationValue: float
    transferability: float
    fingerprintRisk: float
    keepRulePatch: StyleRuleObject
    weakenRulePatch: Optional[StyleRuleObject] = None

    class Config:
        extra = 'allow'


class StylePresetDecision(BaseModel):
    """Decision about a single style feature in a preset."""
    featureId: str = Field(..., min_length=1)
    decision: StyleDecisionEnum = Field(...)


class StylePreset(BaseModel):
    """A preset configuration of style decisions."""
    key: StylePresetKeyEnum = Field(...)
    label: str = Field(..., min_length=1)
    summary: str = Field(..., min_length=1)
    decisions: List[StylePresetDecision] = Field(min_length=1, max_length=3)


class StyleProfileExtraction(BaseModel):
    """Extracted style profile from analysis."""
    name: Optional[str] = None
    description: Optional[str] = None
    analysisMarkdown: Optional[str] = None
    summary: Optional[str] = None
    features: Optional[List[StyleFeature]] = None


class StyleGeneratedProfile(BaseModel):
    """AI-generated style profile with rules per domain."""
    name: Optional[str] = None
    description: Optional[str] = None
    analysisMarkdown: Optional[str] = None
    summary: Optional[str] = None
    narrativeRules: Optional[StyleRuleObject] = None
    characterRules: Optional[StyleRuleObject] = None
    languageRules: Optional[StyleRuleObject] = None
    rhythmRules: Optional[StyleRuleObject] = None


class StyleProfileMetadata(BaseModel):
    """Metadata about a style profile."""
    category: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    applicableGenres: List[str] = Field(default_factory=list)


class StyleProfileAntiAiSelection(BaseModel):
    """Selection of anti-AI rules for this profile."""
    antiAiRuleKeys: List[str] = Field(default_factory=list)


class StyleProfileSanitizeForGeneration(BaseModel):
    """Sanitized profile ready for generation prompts."""
    writingGuidance: List[str] = Field(default_factory=list, min_length=1)
    forbiddenEntities: List[str] = Field(default_factory=list, min_length=1)
    sourceRiskSummary: Optional[str] = None


class StyleDetectionViolation(BaseModel):
    """A single detected style violation."""
    ruleId: Optional[str] = None
    ruleName: str = Field(..., min_length=1)
    ruleType: StyleRuleTypeEnum = Field(...)
    severity: SeverityEnum = Field(...)
    issueCategory: Optional[str] = None  # style_expression or story_structure
    excerpt: str = Field(..., min_length=1)
    reason: str = Field(..., min_length=1)
    suggestion: str = Field(..., min_length=1)
    canAutoRewrite: bool = False


class StyleDetectionPayload(BaseModel):
    """Result of style detection analysis."""
    riskScore: Optional[int] = Field(None, ge=0, le=100)
    summary: Optional[str] = None
    violations: Optional[List[StyleDetectionViolation]] = Field(default_factory=list)
    canAutoRewrite: bool = False


class StyleRecommendation(BaseModel):
    """Style profile recommendations."""
    summary: str = Field(..., min_length=1)
    candidates: List[Dict[str, Any]] = Field(
        min_length=1, 
        max=3,
        default_factory=list
    )
    # Each candidate should have: styleProfileId, fitScore, recommendationReason, caution


class AntiAiRuleDraftFields(BaseModel):
    """Draft field definition for an anti-AI rule."""
    key: Optional[str] = Field(default="", trim_whitespace=True)
    name: str = Field(..., min_length=1)
    type: AntiAiRuleTypeEnum = Field(...)
    severity: SeverityEnum = Field(...)
    description: str = Field(..., min_length=1)
    detectPatterns: List[str] = Field(default_factory=list, max_items=12)
    promptInstruction: Optional[str] = None
    rewriteSuggestion: Optional[str] = None


class AntiAiRuleAiDraft(BaseModel):
    """AI-generated anti-AI rule with rationale."""
    draft: AntiAiRuleDraftFields = Field(...)
    rationale: Optional[str] = None
    safetyNotes: List[str] = Field(default_factory=list, max_items=6)


# ==================== UTILITIES ====================


def normalize_style_rule_type(rt: str) -> StyleRuleTypeEnum:
    """Normalize style rule type string to enum."""
    try:
        return StyleRuleTypeEnum(rt.lower())
    except ValueError:
        return StyleRuleTypeEnum.style


def validate_freshness_check(style_rules_list: list) -> bool:
    """Validate that the style rules list contains required fields."""
    if not style_rules_list:
        return False
    
    required_keys = {'id', 'group', 'label', 'description', 'evidence'}
    return all(all(k in r for k in required_keys) for r in style_rules_list if isinstance(r, dict))


def build_violation_vocabulary(violation: StyleDetectionViolation) -> Dict[str, Any]:
    """Build a dict representation of a violation for reporting."""
    return {
        "rule_id": violation.ruleId,
        "rule_name": violation.ruleName,
        "rule_type": violation.ruleType.value if hasattr(violation.ruleType, 'value') else violation.ruleType,
        "severity": violation.severity.value if hasattr(violation.severity, 'value') else violation.severity,
        "issue_category": violation.issueCategory,
        "excerpt": violation.excerpt[:200],
        "reason": violation.reason[:200],
        "suggestion": violation.suggestion[:200],
        "can_auto_rewrite": violation.canAutoRewrite
    }

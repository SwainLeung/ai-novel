"""
Quality Audit Utilities - Integration helpers for AI-Nova audit schemas
with existing Novel pipeline systems.
"""

from typing import Optional, List, Dict, Any
from .models import (
    QualityScorePartial, ReviewIssue, LightAuditOutput, 
    FullAuditOutput, AuditReportOutput, SeverityEnum, 
    ContinueRecommendationEnum, LEGACY_CATEGORY_MAP
)


def create_review_issue(severity: str, category: str, evidence: str, fix_suggestion: str) -> ReviewIssue:
    """Create a ReviewIssue from string values."""
    return ReviewIssue(
        severity=SeverityEnum(severity.lower()),
        category=category,
        evidence=evidence,
        fix_suggestion=fix_suggestion
    )


def create_audit_report(audit_type: str, overall_score: int = None, 
                        summary: str = None, issues: List[ReviewIssue] = None) -> Dict[str, Any]:
    """Create an audit report dictionary compatible with existing systems."""
    report: Dict[str, Any] = {
        "audit_type": audit_type,
        "overall_score": overall_score,
        "summary": summary,
        "issues": []
    }
    
    if issues:
        for issue in issues:
            report["issues"].append({
                "severity": issue.severity.value,
                "code": f"AI_NOVA_{issue.category.upper()}_ISSUE",
                "description": f"Issue found: {issue.evidence[:100]}...",
                "evidence": issue.evidence[:500],
                "fix_suggestion": issue.fix_suggestion[:500]
            })
    
    return report


def light_assessment_to_dict(assessment: LightAuditOutput) -> Dict[str, Any]:
    """Convert LightAuditOutput to a serializable dict format."""
    return {
        "score": assessment.score.model_dump(mode="json") if assessment.score else {},
        "summary": assessment.summary,
        "issues": [
            {
                "severity": i.severity.value,
                "category": i.category,
                "evidence": i.evidence,
                "fix_suggestion": i.fix_suggestion
            } for i in assessment.issues
        ],
        "continue_recommendation": assessment.continue_recommendation.value,
        "should_run_full_audit": assessment.should_run_full_audit,
        "trigger_reasons": assessment.trigger_reasons,
        "audit_reports": [
            {
                "audit_type": r.audit_type.value if hasattr(r, 'audit_type') else r.get("audit_type"),
                "overall_score": r.overall_score,
                "summary": r.summary,
                "issues": [
                    {
                        "severity": iv.get("severity", ""),
                        "code": iv.get("code", ""),
                        "description": iv.get("description", ""),
                        "evidence": iv.get("evidence", ""),
                        "fix_suggestion": iv.get("fix_suggestion", "")
                    } for iv in r.issues or []
                ]
            } for r in (assessment.audit_reports or [])
        ]
    }


def full_audit_to_dict(full_output: FullAuditOutput) -> Dict[str, Any]:
    """Convert FullAuditOutput to serializable dict."""
    result: Dict[str, Any] = {}
    
    if full_output.score:
        result["score"] = full_output.score.model_dump(mode="json")
    
    if full_output.issues:
        result["issues"] = [
            {
                "severity": i.severity.value,
                "category": i.category,
                "evidence": i.evidence,
                "fix_suggestion": i.fix_suggestion
            } for i in full_output.issues
        ]
    
    if full_output.audit_reports:
        result["audit_reports"] = [
            {
                "audit_type": r.audit_type.value if hasattr(r, 'audit_type') else r.get("audit_type", ""),
                "overall_score": r.overall_score,
                "summary": r.summary,
                "issues": [
                    {
                        "severity": iv.get("severity", iv.get("severity", "")),
                        "code": iv.get("code", ""),
                        "description": iv.get("description", ""),
                        "evidence": iv.get("evidence", ""),
                        "fix_suggestion": iv.get("fix_suggestion", "")
                    } for iv in (r.issues or [])
                ] if isinstance(r, dict) else []
            } for r in full_output.audit_reports
        ]
    
    return result


def convert_legacy_category(legacy_type: AuditTypeEnum) -> str:
    """Convert legacy audit type to current category mapping."""
    return LEGACY_CATEGORY_MAP.get(legacy_type, "coherence")


def merge_quality_scores(existing: Optional[QualityScorePartial], 
                          new: QualityScorePartial) -> QualityScorePartial:
    """Merge two quality score partials, taking max values for each dimension."""
    if not existing:
        return new
    
    merged = QualityScorePartial()
    dimensions = ["coherence", "repetition", "pacing", "voice", "engagement", "overall"]
    
    for dim in dimensions:
        old_val = getattr(existing, dim, None)
        new_val = getattr(new, dim, None)
        if old_val is not None and new_val is not None:
            setattr(merged, dim, max(old_val, new_val))
        elif new_val is not None:
            setattr(merged, dim, new_val)
        elif old_val is not None:
            setattr(merged, dim, old_val)
    
    return merged

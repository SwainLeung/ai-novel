"""
AI-Nova Quality Integration Example - Bridge between AI-Nova schemas and existing pipeline

This module shows how to incorporate AI-Nova's quality audit style engine into your 
existing novel writing pipeline (quality_gate_v2.py, nwd_utils.py).
"""

from typing import Optional, List, Dict, Any
from .quality_audit.models import (
    QualityScorePartial, ReviewIssue, LightAuditOutput, FullAuditOutput,
    SeverityEnum, ContinueRecommendationEnum, LEGACY_CATEGORY_MAP
)
from .style_engine.models import (
    StyleDetectionViolation, StyleDetectionPayload, StyleRuleTypeEnum, SeverityEnum as StyleSeverityEnum
)


class QualityIntegrationBridge:
    """Bridge class connecting AI-Nova quality systems with existing pipeline."""
    
    def __init__(self):
        self.legacy_category_map = LEGACY_CATEGORY_MAP
    
    def convert_to_review_issue(self, issue_type: str, severity: str, evidence: str, 
                                fix_suggestion: str) -> ReviewIssue:
        """Convert raw issue data to a ReviewIssue model."""
        return ReviewIssue(
            severity=SeverityEnum(severity.lower()),
            category=issue_type,
            evidence=evidence,
            fix_suggestion=fix_suggestion
        )
    
    def light_assessment_result(self, score: Dict[str, int], issues: List[ReviewIssue],
                               summary: str = "", trigger_reasons: List[str] = None) -> Dict[str, Any]:
        """Create a light assessment result dict compatible with existing workflow."""
        if trigger_reasons is None:
            trigger_reasons = []
        
        # Determine recommendation based on issues and scores
        any_high = any(i.severity.value in ['high', 'critical'] for i in issues)
        should_repair = any_high or not score.get('overall', 0) > 60
        
        return {
            "score": QualityScorePartial(**score),
            "issues": issues,
            "summary": summary,
            "continue_recommendation": ContinueRecommendationEnum.suggest_repair if should_repair else ContinueRecommendationEnum.continue_,
            "should_run_full_audit": should_repair,
            "trigger_reasons": trigger_reasons,
            "audit_reports": []
        }
    
    def integrate_style_detection(self, style_payload: StyleDetectionPayload) -> List[ReviewIssue]:
        """Integrate style detection violations into review issues."""
        issues = []
        
        if style_payload.violations:
            for violation in style_payload.violations:
                issue_type = violation.issueCategory or "style_expression"
                
                issue = ReviewIssue(
                    severity=violation.severity,
                    category=issue_type,
                    evidence=f"Style violation: {violation.ruleName} - {violation.excerpt[:100]}...",
                    fix_suggestion=f"{violation.suggestion} (rule_id: {violation.ruleId or 'unknown'})"
                )
                issues.append(issue)
        
        return issues
    
    def merge_quality_scores(self, existing: Optional[QualityScorePartial], 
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
            else:
                setattr(merged, dim, old_val)
        
        return merged
    
    def check_ai_fingerprint_risk(self, style_feature) -> bool:
        """Check if a style feature has high fingerprint risk (>70)."""
        if hasattr(style_feature, 'fingerprintRisk'):
            return style_feature.fingerprintRisk > 70
        return False


def example_integration_flow(chapter_content: str, chapter_id: str, novel_id: str):
    """
    Example of how this bridge would be used in your existing workflow.
    This connects the new AI-Nova components with your current nwd_utils/quality_gate system.
    """
    bridge = QualityIntegrationBridge()
    
    # Step 1: Run existing quality checks (your current logic)
    current_issues = []  # Would come from quality_gate_v2.py analysis
    
    # Step 2: Run style detection (would call LLM with style engine prompts)
    # style_payload = run_style_detection_model(chapter_content)
    style_payload = StyleDetectionPayload(
        riskScore=45,
        summary="Some style concerns detected",
        violations=[
            StyleDetectionViolation(
                ruleId="dash_zero",
                ruleType=StyleRuleTypeEnum.forbidden,
                severity=SeverityEnum.high,
                issueCategory="style_expression",
                excerpt="Found em dash in text",
                reason="Em dashes are strong AI indicators",
                suggestion="Replace em dashes with commas or periods",
                canAutoRewrite=True
            )
        ],
        canAutoRewrite=True
    )
    
    # Step 3: Convert style violations to review issues
    style_issues = bridge.integrate_style_detection(style_payload)
    current_issues.extend(style_issues)
    
    # Step 4: Create light assessment
    assessment_data = bridge.light_assessment_result(
        score={
            "coherence": 85,
            "repetition": 70,
            "pacing": 75,
            "voice": 80,
            "engagement": 78,
            "overall": 78
        },
        issues=current_issues,
        summary=f"Chapter {chapter_id} quality review complete",
        trigger_reasons=["style_violations_detected", "moderate_pacing_concerns"]
    )
    
    # Step 5: Decide whether to proceed or need repair
    if assessment_data["should_run_full_audit"]:
        print(f"Chapter {chapter_id} needs full audit + repair")
        # Trigger your repair workflow
    else:
        print(f"Chapter {chapter_id} approved for next stage")
    
    return assessment_data


# Export bridge functions for reuse in existing modules
__all__ = [
    'QualityIntegrationBridge',
    'example_integration_flow',
]

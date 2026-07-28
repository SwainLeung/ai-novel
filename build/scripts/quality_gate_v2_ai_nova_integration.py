"""Compatibility adapter for the AI-Nova style engine.

The main quality gate already owns the production integration in
``deepseek_style_integration.py``.  This module keeps a small reusable adapter
for callers that need to append style findings to an existing report.
"""

from pathlib import Path
import sys
from typing import Any, Dict, Optional


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_DIR = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

try:
    from skills.novel_writing_pipeline.ai_nova_integration import QualityIntegrationBridge
    from skills.novel_writing_pipeline.ai_nova_integration.style_engine.models import (
        StyleDetectionPayload,
    )
except ImportError:  # pragma: no cover - supports lightweight fallback use
    QualityIntegrationBridge = None
    StyleDetectionPayload = Any


def run_style_detection_integration(
    body: str,
    *,
    use_llm: bool = False,
) -> Optional[StyleDetectionPayload]:
    """Run the canonical style detector used by ``quality_gate_v2.py``.

    ``use_llm=False`` is deterministic and does not require network access.
    The old misspelled function name remains available as a compatibility alias.
    """
    try:
        from deepseek_style_integration import (
            dry_run_style_check,
            run_style_detection_llm,
        )
    except ImportError:
        return None

    return run_style_detection_llm(body) if use_llm else dry_run_style_check(body)


def add_style_issues_to_report(
    report: Dict[str, Any],
    style_payload: Optional[StyleDetectionPayload],
) -> None:
    """Append normalized style findings to a legacy quality report in place."""
    issues = report.setdefault("issues", [])
    if not style_payload or not style_payload.violations:
        return

    if QualityIntegrationBridge:
        bridge = QualityIntegrationBridge()
        for issue in bridge.integrate_style_detection(style_payload):
            severity = getattr(issue.severity, "value", issue.severity)
            issues.append({
                "level": "WARNING" if severity in {"high", "critical"} else "INFO",
                "category": f"style_{issue.category}",
                "message": f"风格违规: {issue.evidence[:100]}",
                "suggestion": issue.fix_suggestion[:200],
                "auto_fixable": False,
            })
        return

    for violation in style_payload.violations:
        severity = getattr(violation.severity, "value", violation.severity)
        issues.append({
            "level": "WARNING" if severity in {"high", "critical"} else "INFO",
            "category": f"style_{violation.issueCategory or 'expression'}",
            "message": f"风格违规: {violation.excerpt[:100]}",
            "suggestion": violation.suggestion[:200] if violation.suggestion else "请检查风格",
            "auto_fixable": violation.canAutoRewrite,
        })


# Preserve callers that imported the original typo before this adapter was fixed.
run_style_detection_integraiton = run_style_detection_integration


__all__ = [
    "add_style_issues_to_report",
    "run_style_detection_integration",
    "run_style_detection_integraiton",
]

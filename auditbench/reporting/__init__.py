"""Phase 5 — Report building and submission packages.

Reads top_findings.json, validation results, and target metadata,
then produces draft reports, rejection checklists, and local
submission packages. Never submits to bounty platforms.
"""

from auditbench.reporting.models import ReportDraft, READINESS_STATUSES
from auditbench.reporting.report_builder import build_report
from auditbench.reporting.immunefi import render_report as render_immunefi
from auditbench.reporting.cantina import render_report as render_cantina
from auditbench.reporting.hackenproof import render_report as render_hackenproof
from auditbench.reporting.generic import render_report as render_generic
from auditbench.reporting.rejection_checklist import build_checklist, readiness_decision
from auditbench.reporting.submission_package import create_submission_package

"""V5 service facade used by the compatibility HTTP server."""

from . import VERSION
from .applications import list_packages, save_package
from .browser import plan as browser_plan
from .jobs import discover, list_jobs
from .orchestrator import ApplicationGraph
from .scoring import deep_score, local_screen
from .model_provider import public_settings, test_connection
from .store import rows
from .evidence_matching import match_requirements, get_run as get_match_run, list_runs as list_match_runs


def capabilities():
    return {
        "version": VERSION,
        "positioning": "evidence_grounded_job_application_agent",
        "capabilities": ["durable_agent_graph", "trusted_job_discovery", "local_job_screening",
                         "budgeted_cached_model_scoring", "evidence_fit_assessment",
                         "verified_resume_patches", "application_packages", "human_reviewed_form_fill",
                         "security_evals", "per_requirement_evidence_matching"],
        "boundaries": {"final_submit": "user_only", "captcha": "user_only", "password": "never_stored",
                       "page_text": "untrusted_evidence", "model_scoring": "explicit_consent_only"},
        "model_scoring": public_settings(),
    }


def list_tasks(db_path, limit=30):
    limit = max(1, min(int(limit), 100))
    return {"tasks": rows(db_path, """SELECT task_id, job_id, agent_run_id, stage, status,
        created_at, updated_at FROM v5_tasks ORDER BY updated_at DESC LIMIT ?""", (limit,))}


__all__ = ["capabilities", "discover", "list_jobs", "save_package", "list_packages",
           "browser_plan", "ApplicationGraph", "list_tasks", "local_screen", "deep_score",
           "test_connection"]

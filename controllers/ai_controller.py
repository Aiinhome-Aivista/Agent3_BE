"""AI controller — on-demand insights over real platform metrics."""
from fastapi import APIRouter, Depends, HTTPException

from database.db_connection import fetch_all, fetch_one
from middleware.auth_middleware import get_current_user
from utils.ai_helper import analyze_issue, summarize_monitoring_snapshot

from utils.token_tracker import ProcessTokenTracker

router = APIRouter(prefix="/api/ai", tags=["ai"])


@router.get("/health-summary")
def health_summary(user: dict = Depends(get_current_user)):
    cards = fetch_one(
        """
        SELECT
          (SELECT COUNT(*) FROM connectors) AS connectors,
          (SELECT COUNT(*) FROM connectors WHERE status='healthy') AS healthy,
          (SELECT COUNT(*) FROM datasets) AS datasets,
          (SELECT COUNT(*) FROM datasets WHERE contains_pii=1) AS pii,
          (SELECT COUNT(*) FROM alerts WHERE status='open') AS open_alerts,
          (SELECT COUNT(*) FROM alerts WHERE severity IN ('critical','high') AND status='open') AS high_open
        """
    ) or {}
    severity = fetch_all(
        "SELECT severity, COUNT(*) AS c FROM alerts GROUP BY severity"
    )
    with ProcessTokenTracker(process_name="dashboard_health_summary", identifier="SystemHealthSnapshot"):
        text = summarize_monitoring_snapshot({"cards": cards, "severity": severity})
    return {"summary": text or "AI summary unavailable. Configure MISTRAL_API_KEY to enable."}


@router.get("/alert/{alert_id}")
def alert_analysis(alert_id: int, user: dict = Depends(get_current_user)):
    a = fetch_one(
        "SELECT a.*, c.name AS connector_name, d.dataset_name "
        "FROM alerts a LEFT JOIN connectors c ON c.id=a.connector_id "
        "LEFT JOIN datasets d ON d.id=a.dataset_id WHERE a.id=%s",
        (alert_id,),
    )
    if not a:
        raise HTTPException(status_code=404, detail="Alert not found")
    if a.get("ai_summary") or a.get("ai_recommendation"):
        return {
            "contextual_summary": a.get("ai_summary"),
            "root_cause": a.get("ai_root_cause"),
            "impact": a.get("ai_impact"),
            "recommendation": a.get("ai_recommendation"),
            "confidence_score": 90, # mock for DB cached ones
            "graph_nodes_to_update": []
        }
    with ProcessTokenTracker(process_name="alert_analysis", identifier=f"Alert_{alert_id}"):
        return analyze_issue({
            "alert_id": a["id"],
            "category": a["category"],
            "severity": a["severity"],
            "title": a["title"],
            "message": a["message"],
            "connector": a.get("connector_name"),
            "dataset": a.get("dataset_name"),
        })


@router.get("/token-usage/latest")
def get_latest_token_usage(user: dict = Depends(get_current_user)):
    """Return the contents of latest_token_usage.md or token stats."""
    import os
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    latest_file = os.path.join(base_dir, "tokens", "latest_token_usage.md")
    if os.path.exists(latest_file):
        with open(latest_file, "r", encoding="utf-8") as f:
            return {"markdown": f.read()}
    return {"markdown": "No token logs recorded yet."}


@router.get("/token-usage/history")
def get_token_usage_history(user: dict = Depends(get_current_user)):
    """Return the complete cumulative master audit log (all_llm_calls_history.md)."""
    import os
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    history_file = os.path.join(base_dir, "tokens", "all_llm_calls_history.md")
    if os.path.exists(history_file):
        with open(history_file, "r", encoding="utf-8") as f:
            return {"markdown": f.read()}
    return {"markdown": "No LLM calls recorded in history yet."}



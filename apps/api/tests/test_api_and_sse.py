"""API integration, SSE replay, secret redaction, and export tests."""

import time

from fastapi.testclient import TestClient

from app.core.logging import redact_secrets


def test_health_ready_config_and_methodology(client: TestClient) -> None:
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["provider_mode"] == "mock"

    ready = client.get("/api/v1/ready")
    assert ready.status_code == 200
    assert ready.json()["database"] == "connected"

    cfg = client.get("/api/v1/config/status")
    assert cfg.status_code == 200
    body = cfg.json()
    assert body["is_demo_mode"] is True
    assert body["macro_prompt_version"] == "2.0"
    assert body["macro_regime_inference_enabled"] is True
    assert "gemini_api_key" not in str(body).lower()

    meth = client.get("/api/v1/methodology/reliability")
    assert meth.status_code == 200
    assert meth.json()["formula_version"] == "1.0"
    assert len(meth.json()["dimensions"]) == 5


def test_secret_redaction_strips_tokens_and_db_passwords() -> None:
    raw = "Authorization: Bearer secret-token-12345 postgresql+psycopg://user:supersecret@localhost/db"
    redacted = redact_secrets(raw)
    assert "secret-token-12345" not in redacted
    assert "supersecret" not in redacted
    assert "[REDACTED]" in redacted


def test_create_run_validation_errors(client: TestClient) -> None:
    bad_ticker = client.post(
        "/api/v1/research-runs",
        json={
            "ticker": "INVALID TICKER!",
            "research_question": "What are the main drivers and risks?",
            "mode": "quick",
        },
    )
    assert bad_ticker.status_code == 400
    assert bad_ticker.json()["error"]["code"] == "VALIDATION_ERROR"

    short_question = client.post(
        "/api/v1/research-runs",
        json={"ticker": "AAPL", "research_question": "Too short", "mode": "quick"},
    )
    assert short_question.status_code == 400

    missing_run = client.get("/api/v1/research-runs/00000000-0000-0000-0000-000000000000")
    assert missing_run.status_code == 404
    assert missing_run.json()["error"]["code"] == "RUN_NOT_FOUND"


def test_end_to_end_run_report_events_sse_and_export(client: TestClient) -> None:
    created = client.post(
        "/api/v1/research-runs",
        json={
            "ticker": "demo",
            "research_question": "Analyze revenue durability, margins, and macro risks for DEMO.",
            "mode": "deep",
        },
    )
    assert created.status_code == 201
    payload = created.json()
    run_id = payload["id"]
    assert payload["ticker"] == "DEMO"
    assert payload["status"] == "queued"

    # Wait briefly for background async task to finish mock execution
    final_status = "queued"
    for _ in range(40):
        detail = client.get(f"/api/v1/research-runs/{run_id}")
        assert detail.status_code == 200
        final_status = detail.json()["status"]
        if final_status in {"completed", "failed"}:
            break
        time.sleep(0.05)

    assert final_status == "completed"

    report_res = client.get(f"/api/v1/research-runs/{run_id}/report")
    assert report_res.status_code == 200
    report = report_res.json()
    assert report["is_demo"] is True
    assert report["coverage_percent"] == 100
    assert report["reliability"]["overall_score"] > 0
    assert len(report["evidence"]) >= 5
    assert len(report["claims"]) >= 4
    assert len(report["disagreements"]) >= 1
    assert report["macro_analysis"] is not None
    assert report["macro_analysis"]["separation_enforced"] is True
    assert report["macro_analysis"]["data_status"] == "complete"
    assert len(report["macro_analysis"]["observed_indicators"]) == 3
    assert report["macro_analysis"]["inferred_regime"]["claim_type"] == "interpretation"

    macro_agent = next(a for a in report["agents"] if a["agent_type"] == "macro")
    assert macro_agent["macro_analysis"] is not None

    # History listing and filter
    history = client.get("/api/v1/research-runs?ticker=DEMO&status=completed")
    assert history.status_code == 200
    assert history.json()["total"] >= 1

    # Persisted event replay
    events_res = client.get(f"/api/v1/research-runs/{run_id}/events")
    assert events_res.status_code == 200
    events = events_res.json()
    assert events[0]["event_type"] == "run.queued"
    assert events[-1]["event_type"] == "run.completed"
    macro_progress = [
        e for e in events if e["event_type"] == "agent.progress" and e["agent_type"] == "macro"
    ]
    assert len(macro_progress) == 1
    assert macro_progress[0]["payload"]["data_status"] == "complete"
    macro_completed = [
        e for e in events if e["event_type"] == "agent.completed" and e["agent_type"] == "macro"
    ]
    assert len(macro_completed) == 1
    assert macro_completed[0]["payload"]["separation_enforced"] is True

    # SSE stream replay with Last-Event-ID
    sse_res = client.get(
        f"/api/v1/research-runs/{run_id}/stream",
        headers={"Last-Event-ID": "1"},
    )
    assert sse_res.status_code == 200
    assert "text/event-stream" in sse_res.headers["content-type"]
    assert "event: run.completed" in sse_res.text
    assert "event: run.queued" not in sse_res.text

    # Markdown export
    md_res = client.get(f"/api/v1/research-runs/{run_id}/export.md")
    assert md_res.status_code == 200
    assert "DEMO DATA" in md_res.text
    assert "Evidence Sources" in md_res.text
    assert "Macroeconomic Separation (Observed Data vs. Inferred Regime)" in md_res.text
    assert "Inferred Market Regime (Interpretation" in md_res.text

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.config import settings
from app.models import KbDocument
from app.seed import KB_SEED_SPECS, seed_database


async def _login_admin(client: AsyncClient) -> dict[str, str]:
    resp = await client.post(
        "/api/v1/auth/login",
        json={
            "email": settings.googly_admin_email,
            "password": settings.googly_admin_password,
        },
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.mark.asyncio
async def test_devfest_seed_counts_no_pii_and_idempotency(
    client: AsyncClient, test_session_factory
) -> None:
    """Verify DevFest Nepal 2026 seeded counts, zero PII CSV/XLSX data, and re-seed idempotency."""
    admin_headers = await _login_admin(client)

    # 1. KB documents: 15 seeded docs, all published, zero CSV/XLSX PII files
    kb_resp = await client.get("/api/v1/kb", headers=admin_headers)
    assert kb_resp.status_code == 200
    kb_data = kb_resp.json()
    assert kb_data["total"] == len(KB_SEED_SPECS) == 15

    async with test_session_factory() as session:
        docs = (await session.execute(select(KbDocument))).scalars().all()
        assert len(docs) == 15
        for doc in docs:
            src = (doc.source_path or "").lower()
            assert not src.endswith(".csv"), f"PII CSV must not be seeded: {src}"
            assert not src.endswith(".xlsx"), f"PII XLSX must not be seeded: {src}"
            assert "attendees.csv" not in src
            assert "registrations.csv" not in src

    # 2. Skills: exactly 6 built-in skills
    skills_resp = await client.get("/api/v1/skills", headers=admin_headers)
    assert skills_resp.status_code == 200
    skills_data = skills_resp.json()
    assert skills_data["total"] == 6
    assert all(s["is_builtin"] is True for s in skills_data["items"])
    assert {s["slug"] for s in skills_data["items"]} == {
        "public-copy",
        "speaker-ops",
        "handbooks-and-pdfs",
        "social-media-designer",
        "sponsor-outreach",
        "logistics-runsheet",
    }

    # 3. Curated references: 24 official links
    refs_resp = await client.get("/api/v1/references", headers=admin_headers)
    assert refs_resp.status_code == 200
    assert refs_resp.json()["total"] == 24

    # 4. Global memories: 26 (10 guardrails + 6 open decisions + 10 resolved decisions)
    mem_resp = await client.get("/api/v1/memories?scope=global", headers=admin_headers)
    assert mem_resp.status_code == 200
    mem_items = mem_resp.json()["items"]
    assert len(mem_items) == 26
    guardrails = [m for m in mem_items if m["category"] == "guardrail"]
    open_decs = [m for m in mem_items if m["category"] == "open_decision"]
    resolved_decs = [m for m in mem_items if m["category"] == "resolved_decision"]
    assert len(guardrails) == 10
    assert len(open_decs) == 6
    assert len(resolved_decs) == 10

    # 5. Starter social designs: 2 presets
    designs_resp = await client.get("/api/v1/social-designs", headers=admin_headers)
    assert designs_resp.status_code == 200
    assert designs_resp.json()["total"] == 2

    # 6. Idempotency: calling seed_database again inserts zero duplicate records
    async with test_session_factory() as session:
        rerun_counts = await seed_database(session)
    assert rerun_counts == {
        "workspace_settings": 0,
        "users": 0,
        "event_spaces": 0,
        "kb_documents": 0,
        "skills": 0,
        "references": 0,
        "memories": 0,
        "social_designs": 0,
    }


@pytest.mark.asyncio
async def test_kb_search_revisions_and_approval_workflow(client: AsyncClient) -> None:
    """Verify KB search, non-admin pending_review creation, admin approval, and revision history."""
    admin_headers = await _login_admin(client)

    org_reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "kb.organizer@gdgkathmandu.org",
            "password": "organizer-password-2026",
            "full_name": "Sita Organizer",
        },
    )
    assert org_reg.status_code == 201
    org_headers = {"Authorization": f"Bearer {org_reg.json()['access_token']}"}

    # Search seeded KB for Brit Cafe / Siman Giri / Thug Check
    search_siman = await client.get("/api/v1/kb?q=Siman+Giri", headers=org_headers)
    assert search_siman.status_code == 200
    assert search_siman.json()["total"] >= 1
    assert any(d["slug"] == "dec5-speakers" for d in search_siman.json()["items"])

    search_brit = await client.get("/api/v1/kb?q=Brit+Cafe", headers=org_headers)
    assert search_brit.status_code == 200
    assert search_brit.json()["total"] >= 1

    # Non-admin proposes a KB doc -> forced to status=pending_review and evidence_tag=draft
    create_resp = await client.post(
        "/api/v1/kb",
        headers=org_headers,
        json={
            "title": "Islington College Wi-Fi Fallback Plan",
            "category": "Event Operations",
            "evidence_tag": "published",
            "status": "published",
            "content_md": "# Wi-Fi Fallback\nKeep 4G backup routers ready in LT-04, LT-05, LT-06.",
            "tags": ["wifi", "logistics", "dec5"],
            "change_note": "Initial logistics draft",
        },
    )
    assert create_resp.status_code == 201
    doc = create_resp.json()
    slug = doc["slug"]
    assert doc["status"] == "pending_review"
    assert doc["evidence_tag"] == "draft"
    assert doc["version"] == 1

    # Organizer edits their pending doc -> creates revision v2
    edit_resp = await client.patch(
        f"/api/v1/kb/{slug}",
        headers=org_headers,
        json={
            "content_md": "# Wi-Fi Fallback\nKeep 4G/5G backup routers in LT-04, LT-05, LT-06, and Brit Cafe.",
            "change_note": "Added Brit Cafe coverage",
        },
    )
    assert edit_resp.status_code == 200
    assert edit_resp.json()["version"] == 2
    assert edit_resp.json()["status"] == "pending_review"

    # Non-admin cannot approve
    deny_approve = await client.post(
        f"/api/v1/kb/{slug}/approve",
        headers=org_headers,
        json={"evidence_tag": "organizer_provided"},
    )
    assert deny_approve.status_code == 403

    # Admin approves -> transitions to published + organizer_provided + revision v3
    approve_resp = await client.post(
        f"/api/v1/kb/{slug}/approve",
        headers=admin_headers,
        json={"evidence_tag": "organizer_provided", "change_note": "Confirmed by Logistics Lead"},
    )
    assert approve_resp.status_code == 200
    approved = approve_resp.json()
    assert approved["status"] == "published"
    assert approved["evidence_tag"] == "organizer_provided"
    assert approved["version"] == 3

    # Revision history contains all 3 versions
    revs_resp = await client.get(f"/api/v1/kb/{slug}/revisions", headers=admin_headers)
    assert revs_resp.status_code == 200
    revs = revs_resp.json()["items"]
    assert revs_resp.json()["total"] == 3
    versions = {r["version"] for r in revs}
    assert versions == {1, 2, 3}

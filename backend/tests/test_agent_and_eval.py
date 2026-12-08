from __future__ import annotations

from app.agents.llm_provider import LLMResponse, ToolCallRequest
from app.agents.orchestrator import run_agent_turn
from app.models.agent import Conversation
from app.models.user import User
from app.tools.registry import execute_allowlisted_tool


class MockedLLMProvider:
    provider_label = "mocked:test-llm"

    def __init__(self) -> None:
        self.step = 0

    def generate(self, *, system_prompt: str, conversation_turns: list[dict]) -> LLMResponse:
        self.step += 1
        if self.step == 1:
            return LLMResponse(
                tool_calls=[
                    ToolCallRequest(
                        id="call-1",
                        name="search_jobs",
                        arguments={"query": "Python", "mode": "hybrid", "limit": 3},
                    )
                ],
                provider_label=self.provider_label,
            )
        return LLMResponse(
            text="I found grounded Python roles using search_jobs.",
            provider_label=self.provider_label,
        )


def test_tool_argument_validation_and_allowlist(db_session):
    user = User(
        email="tooltest@example.com",
        password_hash="hash",
        full_name="Tool Tester",
        role="user",
    )
    db_session.add(user)
    db_session.commit()

    # Unknown tool rejected
    res_bad, trace_bad = execute_allowlisted_tool(
        db_session,
        user_id=user.id,
        conversation_id=None,
        tool_name="run_arbitrary_sql",
        raw_arguments={"sql": "DROP TABLE jobs"},
    )
    assert "error" in res_bad
    assert trace_bad["status"] == "rejected"

    # Invalid arguments caught by Pydantic
    res_val, trace_val = execute_allowlisted_tool(
        db_session,
        user_id=user.id,
        conversation_id=None,
        tool_name="search_jobs",
        raw_arguments={"mode": "invalid_mode", "limit": 999},
    )
    assert "error" in res_val
    assert trace_val["status"] == "validation_error"

    # Preference update requires user_confirmed=True
    res_unconf, _ = execute_allowlisted_tool(
        db_session,
        user_id=user.id,
        conversation_id=None,
        tool_name="update_user_preferences",
        raw_arguments={"remote_only": True, "user_confirmed": False},
    )
    assert res_unconf["requires_confirmation"] is True


def test_agent_mocked_tool_loop_and_missing_api_key_handling(client, db_session):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "agentuser@example.com", "password": "Password123!", "full_name": "Agent User"},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    user_id = reg.json()["user"]["id"]
    headers = {"Authorization": f"Bearer {token}"}

    conv_resp = client.post("/api/v1/conversations", headers=headers, json={"title": "Test Chat"})
    assert conv_resp.status_code == 201
    conv_id = conv_resp.json()["id"]

    # Without API key and without deterministic fallback -> explicit unconfigured notice
    msg_unconf = client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        headers=headers,
        json={"content": "Find Python roles", "use_deterministic_fallback": False},
    )
    assert msg_unconf.status_code == 200
    assert msg_unconf.json()["provider_label"] == "unconfigured"

    # Deterministic fallback runs real tools clearly labeled
    msg_det = client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        headers=headers,
        json={"content": "Remember that I prefer startups. Find Python roles", "use_deterministic_fallback": True},
    )
    assert msg_det.status_code == 200
    assert msg_det.json()["provider_label"] == "deterministic-tool-runner"
    assert len(msg_det.json()["tool_trace"]) >= 2

    # Mocked LLM provider executes native tool loop cleanly
    conv_obj = db_session.get(Conversation, conv_id)
    assert conv_obj is not None
    events = list(
        run_agent_turn(
            db_session,
            user_id=user_id,
            conversation_id=conv_id,
            user_message="Search Python jobs",
            provider_override=MockedLLMProvider(),
        )
    )
    done = next(e for e in events if e["type"] == "done")
    assert done["provider_label"] == "mocked:test-llm"
    assert done["tool_trace"][0]["tool_name"] == "search_jobs"

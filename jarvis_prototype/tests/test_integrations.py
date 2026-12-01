import io
import json
import os
import stat
import pytest
from unittest.mock import patch

from jarvis.assistant import Session, handle
from jarvis.assistant.ai import ask
from jarvis.assistant.speech import Speaker
from jarvis import mcp_server, preferences, rag
from jarvis import memory, secrets


def _response(value):
    return io.BytesIO(json.dumps(value).encode())


def test_profile_preferences_are_persisted_and_normalized(tmp_path, monkeypatch):
    settings_file = tmp_path / "settings.json"
    monkeypatch.setattr(preferences, "PREFERENCES_FILE", settings_file)
    preferences.save({
        **preferences.DEFAULTS,
        "profile_name": "  Alex  ",
        "profile_nickname": "  @alex_dev  ",
        "profile_about": "  Designer and developer  ",
        "profile_image": "/tmp/avatar.png",
        "profile_created_at": "2026-12-01",
    })

    loaded = preferences.load()
    assert loaded["profile_name"] == "Alex"
    assert loaded["profile_nickname"] == "alex_dev"
    assert loaded["profile_about"] == "Designer and developer"
    assert loaded["profile_image"] == "/tmp/avatar.png"
    assert loaded["profile_created_at"] == "2026-12-01"


def test_personality_preference_is_validated(tmp_path, monkeypatch):
    settings_file = tmp_path / "settings.json"
    monkeypatch.setattr(preferences, "PREFERENCES_FILE", settings_file)
    preferences.save({**preferences.DEFAULTS, "personality": "Analyst"})
    assert preferences.load()["personality"] == "Analyst"

    preferences.save({**preferences.DEFAULTS, "personality": "Unreasonable"})
    assert preferences.load()["personality"] == "Gentleman"

    preferences.save({
        **preferences.DEFAULTS,
        "profile_name": " " + "A" * 70 + " ",
        "profile_nickname": "@" + "n" * 40,
        "profile_about": "B" * 170,
        "profile_image": 42,
        "profile_created_at": "not-a-date",
    })
    loaded = preferences.load()
    assert loaded["profile_name"] == "A" * 60
    assert loaded["profile_nickname"] == "n" * 30
    assert loaded["profile_about"] == "B" * 160
    assert loaded["profile_image"] == ""
    assert loaded["profile_created_at"] == ""


def test_local_knowledge_add_search_and_clear(user):
    assert rag.add_text(user.uid, "Project notes", "The deployment uses a blue-green release strategy.") == 1
    result = rag.search(user.uid, "blue-green deployment")
    assert result[0]["title"] == "Project notes"
    assert "release strategy" in result[0]["text"]
    assert handle("knowledge list", Session(user, Speaker(enabled=False))) == "Local knowledge: Project notes"
    rag.clear(user.uid)
    assert rag.search(user.uid, "deployment") == []


def test_knowledge_store_is_private_on_posix(user):
    if os.name != "posix":
        return
    rag.add_text(user.uid, "Private", "This should stay local.")
    path = rag._path(user.uid)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700


def test_memory_store_is_private_on_posix(user):
    if os.name != "posix":
        return
    assert memory.remember(user.uid, "Keep this private.")
    path = memory._path(user.uid)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700


@pytest.mark.skipif(os.name != "posix" or not hasattr(os, "O_NOFOLLOW"), reason="requires POSIX no-follow")
def test_ai_key_loader_rejects_symlink(tmp_path, monkeypatch):
    secret_file = tmp_path / "secret"
    secret_file.write_text("not-a-real-key", encoding="utf-8")
    key_path = tmp_path / "anthropic_api_key"
    key_path.symlink_to(secret_file)
    monkeypatch.setattr("jarvis.secrets.config.AI_KEY_FILE", key_path)
    assert secrets.load_ai_key() == ""


def test_elevenlabs_key_store_is_private_and_removable(tmp_path, monkeypatch):
    key_path = tmp_path / "elevenlabs_api_key"
    monkeypatch.setattr("jarvis.secrets.config.ELEVENLABS_KEY_FILE", key_path)
    secrets.save_elevenlabs_key("  test-elevenlabs-key  ")

    assert secrets.load_elevenlabs_key() == "test-elevenlabs-key"
    if os.name == "posix":
        assert stat.S_IMODE(key_path.stat().st_mode) == 0o600
        assert stat.S_IMODE(key_path.parent.stat().st_mode) == 0o700
    secrets.delete_elevenlabs_key()
    assert secrets.load_elevenlabs_key() == ""


def test_knowledge_command_saves_user_text(user):
    session = Session(user, Speaker(enabled=False))
    assert handle("knowledge add Runbook: Restart the worker after a config update.", session).startswith("Saved locally")
    assert "Restart the worker" in handle("knowledge search config", session)


def test_rag_is_not_sent_online_without_permission(user, monkeypatch, tmp_path):
    monkeypatch.setattr(preferences, "PREFERENCES_FILE", tmp_path / "settings.json")
    rag.add_text(user.uid, "Private notes", "The private deployment token is stored in the company vault.")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
    with patch("jarvis.assistant.ai.urllib.request.urlopen", return_value=_response({
        "content": [{"type": "text", "text": "Done."}],
    })) as urlopen:
        ask("Where is the deployment token?", Session(user, Speaker(enabled=False)))
    payload = json.loads(urlopen.call_args.args[0].data)
    assert "company vault" not in json.dumps(payload)
    assert "search_local_knowledge" not in json.dumps(payload)
    assert "not-a-real-key" not in json.dumps(payload)


def test_rag_is_included_only_after_explicit_permission(user, monkeypatch, tmp_path):
    monkeypatch.setattr(preferences, "PREFERENCES_FILE", tmp_path / "settings.json")
    preferences.save({**preferences.DEFAULTS, "include_knowledge_online": True})
    rag.add_text(user.uid, "Deployment", "Roll back by restoring the previous release.")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
    with patch("jarvis.assistant.ai.urllib.request.urlopen", return_value=_response({
        "content": [{"type": "text", "text": "Use the previous release."}],
    })) as urlopen:
        ask("How do I roll back a release?", Session(user, Speaker(enabled=False)))
    payload = json.loads(urlopen.call_args.args[0].data)
    assert "previous release" in payload["system"]
    assert "search_local_knowledge" in json.dumps(payload)


def test_anthropic_function_call_round_trip(user, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
    session = Session(user, Speaker(enabled=False))
    tool_use = {
        "stop_reason": "tool_use",
        "content": [{"type": "tool_use", "id": "tool-1", "name": "calculate",
                     "input": {"expression": "6 * 7"}}],
    }
    final = {"stop_reason": "end_turn", "content": [{"type": "text", "text": "42"}]}
    with patch(
        "jarvis.assistant.ai.urllib.request.urlopen",
        side_effect=[_response(tool_use), _response(final)],
    ) as urlopen:
        assert ask("What is six times seven?", session) == "42"
    assert urlopen.call_count == 2
    followup = json.loads(urlopen.call_args_list[1].args[0].data)
    tool_result = followup["messages"][-1]["content"][0]
    assert tool_result["tool_use_id"] == "tool-1"
    assert tool_result["content"] == "42"
    assert session.history[-1] == {"role": "assistant", "content": "42"}


def test_analysis_mode_uses_structured_prompt(user, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
    monkeypatch.setattr(
        preferences, "load",
        lambda: {**preferences.DEFAULTS, "personality": "Executive"},
    )
    with patch("jarvis.assistant.ai.urllib.request.urlopen", return_value=_response({
        "content": [{"type": "text", "text": "Analysis"}],
    })) as urlopen:
        assert ask("A short report", Session(user, Speaker(enabled=False)), task_mode="analysis") == "Analysis"
    payload = json.loads(urlopen.call_args.args[0].data)
    assert "evidence, assumptions or uncertainty" in payload["system"]
    assert "never in every reply" in payload["system"]
    assert "Selected personality: Executive" in payload["system"]
    assert "Lead with the outcome" in payload["system"]
    assert payload["max_tokens"] == 1800


def test_mcp_lists_and_calls_only_safe_tools():
    listed = mcp_server._dispatch({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert {tool["name"] for tool in listed["result"]["tools"]} == {"calculate", "current_datetime"}
    result = mcp_server._dispatch({
        "jsonrpc": "2.0", "id": 2, "method": "tools/call",
        "params": {"name": "calculate", "arguments": {"expression": "2 + 3"}},
    })
    assert result["result"]["content"][0]["text"] == "5"
    invalid = mcp_server._dispatch({
        "jsonrpc": "2.0", "id": 3, "method": "tools/call",
        "params": {"name": "run_shell", "arguments": {"command": "whoami"}},
    })
    assert invalid["result"]["isError"] is True


def test_mcp_stdio_emits_json_rpc_lines():
    input_stream = io.StringIO('{"jsonrpc":"2.0","id":1,"method":"ping"}\n')
    output_stream = io.StringIO()
    mcp_server.serve(input_stream, output_stream)
    assert json.loads(output_stream.getvalue())["result"] == {}

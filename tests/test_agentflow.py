"""Offline integration checks; run via python -m unittest discover -s tests -v."""
import os
import tempfile
import time
import unittest
from unittest.mock import patch

# Configuration must be set before importing app packages.
temp = tempfile.TemporaryDirectory()
os.environ.update(DEMO_MODE="true", DATABASE_PATH=os.path.join(temp.name, "test.db"),
                  JWT_SECRET="test-only-secret-" * 4, COOKIE_SECURE="false", TAVILY_API_KEY="")

from fastapi.testclient import TestClient
from app.main import app
from app.workflow.orchestrator import run_workflow

HEADERS = {"X-AgentFlow-Request": "1"}


class WorkflowTests(unittest.TestCase):
    def test_demo_workflow(self):
        log = []
        out = run_workflow("Compare agent orchestration patterns.", lambda stage, msg, **k: log.append(stage))
        self.assertTrue(out["approved"])
        self.assertEqual(out["rounds"], 2)
        self.assertEqual(out["calls"], 0)
        self.assertEqual(len(out["plan"]), 3)
        self.assertIn("offline demonstration", out["report"].lower())
        self.assertEqual(out["sources"], [])
        self.assertIn("researcher", log)

    def test_hard_cap(self):
        with patch("app.agents.critic.run", return_value=(False, "needs revision")):
            result = run_workflow("Test bounded revision behaviour.")
        self.assertFalse(result["approved"])
        self.assertEqual(result["rounds"], 3)

    def test_invalid_source_ids(self):
        from app.agents.critic import run
        ok, feedback = run("goal", "Unsupported source [S99]", [], 1, None)
        self.assertFalse(ok)
        self.assertIn("S99", feedback)

    def test_groq_sdk_adapter_with_mock_transport(self):
        import json
        import httpx
        from types import SimpleNamespace
        from groq import Groq
        from app.llm import LLM
        seen = []
        def handler(request):
            seen.append(json.loads(request.content))
            return httpx.Response(200, json={"id":"mock-response","object":"chat.completion",
                "created":0,"model":"mock-model","choices":[{"index":0,"finish_reason":"stop",
                "message":{"role":"assistant","content":"{\"approved\":true}"}}]})
        client = Groq(api_key="test-only", http_client=httpx.Client(transport=httpx.MockTransport(handler), trust_env=False))
        with patch("app.llm.settings",SimpleNamespace(demo=False,groq_key="test-only",model="mock-model")), patch("app.llm.Groq",return_value=client):
            llm=LLM()
            try:
                self.assertEqual(llm.json("Review.","Candidate."), {"approved":True})
                self.assertEqual(llm.calls,1)
                self.assertEqual(seen[0]["response_format"],{"type":"json_object"})
            finally:
                llm.close()

    def test_mocked_live_agents(self):
        # Test live-agent control flow deterministically; no real provider calls.
        from types import SimpleNamespace
        fake_settings = SimpleNamespace(demo=False)
        class FakeLLM:
            calls = 0
            def json(self, system, user, max_tokens=1200):
                self.calls += 1
                if "subtasks" in system:
                    return {"tasks": ["Research concept", "Review evidence", "Describe limitations"]}
                return {"approved": True, "feedback": "Report cites supplied evidence."}
            def chat(self, system, user, max_tokens=1200):
                self.calls += 1
                return "Evidence supports the example [S1]."
        sample = [{"title":"Example", "url":"https://example.org", "snippet":"Example evidence."}]
        with patch("app.agents.planner.settings",fake_settings), patch("app.agents.researcher.settings",fake_settings), patch("app.agents.writer.settings",fake_settings), patch("app.agents.critic.settings",fake_settings), patch("app.agents.researcher.search",return_value=sample):
            out=run_workflow("Test a sourced research workflow.", llm=FakeLLM())
        self.assertTrue(out["approved"])
        self.assertEqual(out["calls"], 6)
        self.assertEqual(len(out["sources"]),1)
        self.assertIn("[S1]",out["report"])


class ApiTests(unittest.TestCase):
    def test_end_to_end_and_privacy(self):
        with TestClient(app) as client, TestClient(app) as second:
            self.assertEqual(client.get("/health").status_code, 200)
            for path in ("/", "/static/style.css", "/static/script.js", "/api/config"):
                self.assertEqual(client.get(path).status_code, 200)
            self.assertIn("script-src 'self'", client.get("/").headers["Content-Security-Policy"])
            self.assertEqual(client.get("/api/tasks").status_code, 401)
            self.assertEqual(client.post("/api/register",json={"name":"Alice","email":"alice@example.com","password":"long-demo-password"}).status_code,403)
            self.assertEqual(client.post("/api/register",headers=HEADERS,json={"name":"Alice","email":"alice@example.com","password":"long-demo-password"}).status_code,200)
            self.assertEqual(client.get("/api/me").json()["name"],"Alice")
            self.assertEqual(client.post("/api/tasks",headers=HEADERS,json={"goal":"short"}).status_code,422)
            r=client.post("/api/tasks",headers=HEADERS,json={"goal":"Investigate benefits of research agents."})
            self.assertEqual(r.status_code,202,r.text)
            task_id=r.json()["id"]
            for _ in range(100):
                task=client.get(f"/api/tasks/{task_id}").json()
                if task["status"] not in ("queued","running"):break
                time.sleep(.05)
            self.assertEqual(task["status"],"completed",task)
            self.assertEqual(task["rounds"],2)
            self.assertTrue(task["events"])
            self.assertEqual(len(client.get("/api/tasks").json()),1)
            pdf=client.get(f"/api/tasks/{task_id}/pdf")
            self.assertEqual(pdf.status_code,200)
            self.assertTrue(pdf.content.startswith(b"%PDF"))
            self.assertEqual(second.post("/api/register",headers=HEADERS,json={"name":"Bob","email":"bob@example.com","password":"another-demo-password"}).status_code,200)
            self.assertEqual(second.get("/api/tasks").json(),[])
            self.assertEqual(second.get(f"/api/tasks/{task_id}").status_code,404)
            self.assertEqual(second.get(f"/api/tasks/{task_id}/pdf").status_code,404)
            self.assertEqual(second.delete(f"/api/tasks/{task_id}",headers=HEADERS).status_code,404)
            self.assertEqual(client.post("/api/logout",headers=HEADERS).status_code,200)
            self.assertEqual(client.get("/api/me").status_code,401)
            self.assertEqual(client.post("/api/login",headers=HEADERS,json={"email":"alice@example.com","password":"incorrect-password"}).status_code,401)
            self.assertEqual(client.post("/api/login",headers=HEADERS,json={"email":"alice@example.com","password":"long-demo-password"}).status_code,200)
            self.assertEqual(client.delete(f"/api/tasks/{task_id}",headers=HEADERS).status_code,200)
            self.assertEqual(client.get("/api/tasks").json(),[])


if __name__ == "__main__":
    unittest.main()

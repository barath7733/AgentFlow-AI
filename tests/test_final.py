import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from io import BytesIO

TEMP = tempfile.TemporaryDirectory()
os.environ["LOCAL_DATABASE_PATH"] = str(Path(TEMP.name) / "test.db")
os.environ["JWT_SECRET"] = "test-only-secret-not-for-deployment-123456"
from fastapi.testclient import TestClient
from app.main import app
from app.workflow.orchestrator import run_workflow
from app.agents import researcher, critic, writer
from app.database import Session, Task, User, engine
from app.jobs import interrupt_stale
from app.config import settings
from app.tools.pdf_generator import make_pdf

HEADER={"X-AgentFlow-Request":"1"}

class GraphTests(unittest.TestCase):
    def test_workflow_and_score(self):
        events=[]
        result=run_workflow("Compare RAG and fine-tuning",lambda *a,**kw:events.append((a,kw)))
        self.assertTrue(result["approved"])
        self.assertEqual(result["score"],100)
        self.assertEqual(result["calls"],4)
        self.assertEqual(len(events),8)
        self.assertIn("| Source | Evidence type |",result["report"])
    def test_missing_evidence(self):
        result=run_workflow("Describe zebrafish chromosome inheritance")
        self.assertFalse(result["approved"])
        self.assertEqual(result["rounds"],1)
        self.assertIn("No relevant evidence",result["report"])
    def test_user_notes(self):
        result=run_workflow("Explain photosynthesis",evidence="Photosynthesis converts light energy into chemical energy.")
        self.assertTrue(result["approved"])
        self.assertEqual(result["sources"][0]["kind"],"User-provided note")
    def test_dedup_and_irrelevant(self):
        sources=researcher.run("Explain photosynthesis","Photosynthesis uses light.\n\nPhotosynthesis uses light.\n\nThe sidewalk is grey.")
        self.assertEqual(len(sources),1)
        self.assertGreater(sources[0]["relevance"],0)
    def test_invalid_citation(self):
        result=critic.run(writer.run("RAG",researcher.run("RAG"))+" [S99]",researcher.run("RAG"))
        self.assertFalse(result["approved"])
        self.assertLess(result["score"],100)
    def test_bounded_revision(self):
        with patch("app.agents.critic.run",return_value={"approved":False,"feedback":"Revision required","score":25,"checks":[]}):
            result=run_workflow("Compare RAG and fine-tuning")
        self.assertEqual(result["rounds"],settings.review_rounds)
        self.assertEqual(result["calls"],2+2*settings.review_rounds)
    def test_revision_can_recover(self):
        with patch("app.agents.critic.run", side_effect=[{"approved":False,"feedback":"Revise","score":50,"checks":[]},{"approved":True,"feedback":"Passed","score":100,"checks":[]}]):
            result=run_workflow("Compare RAG and fine-tuning")
        self.assertTrue(result["approved"])
        self.assertEqual(result["rounds"],2)
    def test_pdf_escapes_markup(self):
        data=make_pdf({"goal":"Test <script> & text", "status":"completed","mode":"offline","rounds":1,"score":100,
                       "report":"# Heading\n\n**Bold** <script> & [S1]\n\n| Column | Value |\n|---|---|\n| A | B |",
                       "review":"PASS\nPASS","sources":[{"id":"S1","title":"A & B","snippet":"Example <text>","kind":"Local"}]})
        self.assertTrue(data.startswith(b"%PDF"))
        self.assertGreater(len(data),1500)

class APITests(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(app)
        self.client.__enter__()
        self.email=f"{time.time_ns()}@example.test"
        self.assertEqual(self.client.post("/api/register",headers=HEADER,json={"name":"Demo","email":self.email,"password":"strong-test-password"}).status_code,200)
    def tearDown(self):
        self.client.__exit__(None,None,None)
    def submit(self, goal="Compare RAG and fine-tuning", evidence=""):
        response=self.client.post("/api/tasks",headers=HEADER,json={"goal":goal,"evidence":evidence})
        self.assertEqual(response.status_code,202,response.text)
        id=response.json()["id"]
        for _ in range(200):
            task=self.client.get("/api/tasks/"+id).json()
            if task["status"] not in {"queued","running"}:
                return task
            time.sleep(.025)
        self.fail("Task did not finish")
    def test_full_workflow_pdf_history_delete(self):
        task=self.submit()
        self.assertEqual(task["status"],"completed")
        self.assertEqual(task["score"],100)
        self.assertEqual(task["calls"],4)
        self.assertEqual(len([e for e in task["events"] if e["type"]=="finish"]),4)
        pdf=self.client.get("/api/tasks/"+task["id"]+"/pdf")
        self.assertEqual(pdf.status_code,200)
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        self.assertEqual(self.client.get("/api/tasks").json()[0]["id"],task["id"])
        self.assertEqual(self.client.delete("/api/tasks/"+task["id"],headers=HEADER).status_code,200)
        self.assertEqual(self.client.get("/api/tasks/"+task["id"]).status_code,404)
    def test_auth_and_csrf(self):
        self.assertEqual(self.client.post("/api/tasks",json={"goal":"Compare RAG and fine-tuning"}).status_code,403)
        self.assertEqual(self.client.post("/api/logout",headers=HEADER).status_code,200)
        self.assertEqual(self.client.get("/api/me").status_code,401)
        self.assertEqual(self.client.post("/api/login",headers=HEADER,json={"email":self.email,"password":"strong-test-password"}).status_code,200)
    def test_isolation(self):
        task=self.submit()
        other=TestClient(app)
        self.assertEqual(other.post("/api/register",headers=HEADER,json={"name":"Other","email":f"other{time.time_ns()}@example.test","password":"strong-test-password"}).status_code,200)
        self.assertEqual(other.get("/api/tasks").json(),[])
        self.assertEqual(other.get("/api/tasks/"+task["id"]).status_code,404)
        self.assertEqual(other.get("/api/tasks/"+task["id"]+"/pdf").status_code,404)
        self.assertEqual(other.delete("/api/tasks/"+task["id"],headers=HEADER).status_code,404)
    def test_bad_input(self):
        self.assertEqual(self.client.post("/api/tasks",headers=HEADER,json={"goal":"short"}).status_code,422)
        self.assertEqual(self.client.post("/api/tasks",headers=HEADER,json={"goal":"Valid objective","evidence":"x"*12001}).status_code,422)
    def test_failure_preserves_draft(self):
        with patch("app.agents.critic.run",side_effect=RuntimeError("injected failure")):
            task=self.submit()
        self.assertEqual(task["status"],"failed")
        self.assertTrue(task["report"])
        self.assertEqual(self.client.get("/api/tasks/"+task["id"]+"/pdf").status_code,200)
        self.assertNotIn("injected failure", task["error"])
    def test_stale_recovery(self):
        with Session.begin() as db:
            user=db.query(User).filter_by(email=self.email).one()
            db.add(Task(id="stale-"+user.id,user_id=user.id,goal="Stale task",mode="offline",model="Local",status="running"))
        interrupt_stale()
        tasks=self.client.get("/api/tasks").json()
        self.assertEqual(tasks[0]["status"],"failed")
    def test_no_sources_can_export(self):
        task=self.submit("Describe a zebrafish chromosome")
        self.assertEqual(task["status"],"unapproved")
        self.assertEqual(self.client.get("/api/tasks/"+task["id"]+"/pdf").status_code,200)

def tearDownModule():
    engine.dispose()
    TEMP.cleanup()

if __name__=="__main__":
    unittest.main()

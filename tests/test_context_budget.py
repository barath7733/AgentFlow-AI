import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from groq import Groq
from app.context import brief_sources, fit_payload
from app.llm import LLM, AgentError


def response(content="OK"):
    return {"id":"mock","object":"chat.completion","created":0,"model":"mock",
            "choices":[{"index":0,"finish_reason":"stop","message":{"role":"assistant","content":content}}]}


class ContextBudgetTests(unittest.TestCase):
    def test_compaction_preserves_json_and_source_ids(self):
        sources=[{"id":f"S{i}","title":"Test title","snippet":"ஆராய்ச்சி "*200,"url":"https://example.org"} for i in range(1,10)]
        payload=json.dumps({"goal":"Compare RAG systems","sources":sources,"notes":["research "*1000]*3},ensure_ascii=False)
        compact=fit_payload(payload,3800)
        self.assertLessEqual(len(compact.encode()),3800)
        parsed=json.loads(compact)
        self.assertEqual([s["id"] for s in parsed["sources"]],[s["id"] for s in sources])
        self.assertTrue(parsed["context_compacted"])
        self.assertEqual(parsed["goal"],"Compare RAG systems")
        self.assertNotIn("url",brief_sources(sources)[0])
        self.assertIn("url",sources[0])

    def test_413_retries_with_reduced_context_and_budget(self):
        seen=[]
        def handler(request):
            seen.append(json.loads(request.content))
            if len(seen)==1:
                return httpx.Response(413,json={"error":{"message":"request too large"}})
            return httpx.Response(200,json=response("Report completed [S1]."))
        client=Groq(api_key="test-only",http_client=httpx.Client(transport=httpx.MockTransport(handler),trust_env=False),max_retries=0)
        with patch("app.llm.settings", SimpleNamespace(demo=False, groq_key="test-only",model="openai/gpt-oss-120b")), patch("app.llm.Groq",return_value=client):
            llm=LLM()
            events=[]
            llm.on_retry=events.append
            try:
                out=llm.chat("Write a short report",json.dumps({"goal":"Compare RAG","notes":["long notes "*1000]*3,"sources":[{"id":"S1","snippet":"Evidence "*1000}]}),max_tokens=4200)
                self.assertIn("[S1]",out)
                self.assertEqual(llm.calls,2)
                self.assertLess(len(seen[1]["messages"][1]["content"].encode()),len(seen[0]["messages"][1]["content"].encode()))
                self.assertLess(seen[1]["max_completion_tokens"],seen[0]["max_completion_tokens"])
                self.assertEqual(seen[0]["reasoning_effort"],"low")
                self.assertEqual(json.loads(seen[1]["messages"][1]["content"])["sources"][0]["id"],"S1")
                self.assertIn("reducing context",events[0])
            finally:
                llm.close()

    def test_429_honors_retry_after(self):
        calls=[]
        def handler(request):
            calls.append(request)
            if len(calls)==1:
                return httpx.Response(429,headers={"Retry-After":"12"},json={"error":{"message":"rate limit"}})
            return httpx.Response(200,json=response())
        client=Groq(api_key="test-only",http_client=httpx.Client(transport=httpx.MockTransport(handler),trust_env=False),max_retries=0)
        with patch("app.llm.settings", SimpleNamespace(demo=False, groq_key="test-only",model="openai/gpt-oss-120b")), patch("app.llm.Groq",return_value=client), patch("app.llm.time.sleep") as sleep:
            llm=LLM()
            try:
                self.assertEqual(llm.chat("System","User"),"OK")
                sleep.assert_called_once_with(12.0)
            finally:
                llm.close()

    def test_repeated_413_stops(self):
        def handler(request):
            return httpx.Response(413,json={"error":{"message":"request too large"}})
        client=Groq(api_key="test-only",http_client=httpx.Client(transport=httpx.MockTransport(handler),trust_env=False),max_retries=0)
        with patch("app.llm.settings", SimpleNamespace(demo=False, groq_key="test-only",model="openai/gpt-oss-120b")), patch("app.llm.Groq",return_value=client):
            llm=LLM()
            try:
                with self.assertRaisesRegex(AgentError,"after two automatic reductions"):
                    llm.chat("System","Long input "*1000)
                self.assertEqual(llm.calls,3)
            finally:
                llm.close()

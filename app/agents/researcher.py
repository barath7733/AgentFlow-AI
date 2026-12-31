"""Small, explicit local corpus, plus user-supplied evidence. No web retrieval."""
import re

CORPUS = [
    ("Agent orchestration", "agent agents agentic multi orchestration planner researcher writer critic langgraph architecture", "A multi-agent workflow assigns distinct responsibilities to components, such as planning a task, collecting evidence, drafting a report, and reviewing it. An orchestrator passes shared state between these components and determines the next step."),
    ("Bounded review and reliability", "agent agents agentic orchestration critic revision review workflow error testing reliability architecture", "A conditional review loop can return a draft to its writer after a failed check. A maximum iteration count prevents endless retries. Preserving the most recent usable draft makes failures easier to diagnose."),
    ("Agent evaluation", "agent agents agentic orchestration ai software testing evaluation advantages limitations", "Agent evaluation can include task completion, evidence coverage, latency, and failure recovery. A split workflow makes intermediate results inspectable, but additional stages introduce coordination overhead and do not guarantee factual accuracy."),
    ("Retrieval-augmented generation", "rag retrieval augmented generation vector search documents architecture fine tuning finetuning", "Retrieval-augmented generation retrieves relevant passages from a knowledge collection and supplies them as context for an answer. Updating the collection can make new material available without training the underlying model."),
    ("Fine-tuning", "rag fine tuning finetuning model training compare", "Fine-tuning adjusts model parameters using a training dataset. It can improve task-specific behavior and output conventions, but does not automatically keep factual knowledge current. It is distinct from retrieving evidence at answer time."),
    ("RAG evaluation", "rag retrieval citations source accuracy limitations benefits", "Retrieval quality and answer grounding should be evaluated separately. Irrelevant passages, incomplete collections, and unsupported claims can reduce answer quality even when a retrieval pipeline runs successfully."),
    ("Learning support", "ai agent agents education learning student tutoring", "An educational assistant can organize study material, propose practice questions, and help students identify gaps in understanding. Teachers and learners should check generated explanations against course materials."),
    ("Education privacy and evaluation", "education learning student ai privacy limitations", "Educational systems should minimize collection of personal data and support human review. Evaluation can compare explanations against a course rubric rather than relying only on generated confidence."),
    ("Cloud hosting trade-offs", "cloud hosting deploy deployment server compute architecture scalability", "Hosting decisions typically compare resource needs, operational complexity, scaling, and availability. A small application may use a single web service, while heavier workloads can benefit from separate worker processes."),
    ("Deployment safeguards", "cloud hosting deploy deployment server database secrets reliability", "Application deployment should protect secrets, persist important data, monitor health, and account for process restarts. Load tests and explicit resource limits help reveal bottlenecks before broader use."),
]
STOP = set("a an and are as at be by compare explain for from how in is it of on or the to with what which why its provide report research include including reliable sources structured".split())

def words(s):
    return set(re.findall(r"[a-z0-9]+", s.casefold())) - STOP

def run(goal, evidence=""):
    query = words(goal)
    candidates = []
    for title, tags, snippet in CORPUS:
        shared = query & words(tags)
        # Avoid treating a generic 'AI' match as topic-level relevance.
        if shared - {"ai", "architecture", "limitations", "advantages", "benefits", "reliability", "privacy", "testing"}:
            candidates.append((len(shared), title, snippet, "Built-in study note"))
    for i, block in enumerate(re.split(r"\n\s*\n", evidence.strip()), 1):
        if block.strip():
            for j in range(0, len(block), 1200):
                chunk = " ".join(block[j:j+1200].split())
                if chunk:
                    candidates.append((len(query & words(chunk)), f"Supplied evidence {i}" + (f" · part {j//1200+1}" if len(block)>1200 else ""), chunk, "User-provided note"))
    seen = set()
    selected = []
    for score, title, snippet, kind in sorted(candidates, key=lambda x: (-x[0], x[1])):
        key = " ".join(snippet.casefold().split())
        if key in seen or score == 0:
            continue
        seen.add(key)
        selected.append({"id": f"S{len(selected)+1}", "title": title, "snippet": snippet, "kind": kind, "relevance": score, "url": ""})
        if len(selected) == 8:
            break
    return selected

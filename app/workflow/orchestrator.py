from time import perf_counter
from app.config import settings
from langgraph.graph import StateGraph, START, END
from app.agents import planner, researcher, writer, critic
from app.workflow.state import AgentState

def run_workflow(goal, publish=lambda *a, **kw: None, evidence=""):
    """Bounded, locally executed graph. All progress events are public status data."""
    calls = 0
    def node(name, fn):
        def execute(state):
            nonlocal calls
            calls += 1
            start = perf_counter()
            publish(name, f"{name.title()} started.", calls=calls, event_type="start")
            result = fn(state)
            changes = dict(result)
            if "feedback" in changes: changes["review"] = changes.pop("feedback")
            changes.pop("approved", None)
            changes.pop("checks", None)
            publish(name, f"{name.title()} finished.", calls=calls, event_type="finish",
                    duration_ms=round((perf_counter()-start)*1000), **changes)
            return result
        return execute
    def plan(state):
        return {"plan": planner.run(state["goal"])}
    def research(state):
        return {"sources": researcher.run(state["goal"], state.get("evidence",""))}
    def write(state):
        return {"report": writer.run(state["goal"], state["sources"], state.get("feedback",""))}
    def review(state):
        result = dict(critic.run(state["report"], state["sources"]))
        result.pop("checks", None)
        result["rounds"] = state.get("rounds", 0) + 1
        return result
    def route(state):
        # No evidence: revisions cannot improve the result. Return an honest draft.
        if state["approved"] or not state["sources"] or state["rounds"] >= settings.review_rounds:
            return "end"
        return "revise"
    graph = StateGraph(AgentState)
    for name, fn in [("planner",plan),("researcher",research),("writer",write),("critic",review)]:
        graph.add_node(name,node(name,fn))
    graph.add_edge(START,"planner")
    graph.add_edge("planner","researcher")
    graph.add_edge("researcher","writer")
    graph.add_edge("writer","critic")
    graph.add_conditional_edges("critic",route,{"end":END,"revise":"writer"})
    result = graph.compile().invoke({"goal":goal,"evidence":evidence,"rounds":0}, config={"recursion_limit":20})
    result["calls"] = calls
    return result

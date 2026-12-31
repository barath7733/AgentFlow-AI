def run(goal):
    topic = " ".join(goal.split())
    return [
        f"Identify definitions and relevant concepts for: {topic}",
        "Retrieve matching evidence and identify its practical implications.",
        "Summarize findings, limitations, and gaps in the available evidence.",
    ]

"""Run the local workflow from the terminal: python -m app.demo "Goal"."""
import argparse

from app.workflow.orchestrator import run_workflow


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("goal", nargs="?", default="Compare AI agent orchestration patterns.")
    args = parser.parse_args()
    output = run_workflow(args.goal, lambda stage, message, **changes: print(f"[{stage}] {message}"))
    print("\nStatus:", "Structural checks passed" if output["approved"] else "Unapproved")
    print("Rounds:", output["rounds"], "| Agent steps:", output["calls"])
    print("\n" + output["report"])


if __name__ == "__main__":
    main()

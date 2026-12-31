import re

def clean(s):
    # Treat supplied text as text, not executable or structural markup.
    s = re.sub(r"[\[【(［]s(\d+)[\]】)］]", r"source \1", str(s), flags=re.I)
    return re.sub(r"[\x00-\x1f\x7f]", " ", s).replace("**", "").replace("`", "'").replace("|", "¦").replace("[", "(").replace("]", ")").strip()

def run(goal, sources, feedback=""):
    sections = ["# Research brief", f"**Objective:** {clean(goal)}", "## Overview",
        "This local evidence brief is assembled from matching study notes and any supplied material. It is not a live web or language-model research report.",
        "## Findings"]
    if sources:
        for s in sources:
            sections.extend([f"### {clean(s['title'])}", f"{clean(s['snippet'])} [{s['id']}]"])
    else:
        sections.append("No relevant evidence was found in the local collection. Add a relevant note or excerpt before drawing conclusions.")
    sections.extend(["## Evidence summary", "| Source | Evidence type |", "| --- | --- |"])
    for s in sources:
        sections.append(f"| {clean(s['title'])} [{s['id']}] | {clean(s['kind'])} |")
    if not sources:
        sections.append("| None | No matching material |")
    sections.extend(["## Limitations", "- The local collection is small; a keyword match cannot establish truth or full relevance.",
                     "- Source material may be incomplete. User-supplied notes have not been independently verified.",
                     "## Conclusion", "Review the listed evidence against the original question and verify any claims before relying on this brief." if sources else "The available material does not support a conclusion."])
    if feedback and sources:
        sections.extend(["## Revision note", "The report was regenerated from the selected sources and the required sections were retained."])
    return "\n\n".join(sections[:sections.index("## Evidence summary")]) + "\n\n" + "\n".join(sections[sections.index("## Evidence summary"):])

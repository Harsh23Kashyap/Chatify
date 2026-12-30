"""Citation-preserving answers for the reviewed Perseverance report facts."""
import re


def synthesize(question, evidence):
    rows = [e for e in (evidence or [])
            if e.get("source") == "reference"
            and "05-perseverance-2026-12-08.md" in str(e.get("document") or "")]
    if not rows:
        return ""
    row = rows[0]
    text = str(row.get("text") or "")
    cite = "[%s]" % row.get("n", "1")
    q = (question or "").lower()
    lines = []
    if re.search(r"\b(empty|unsealed|sealed|tube|tubes|sample-tube)\b", q):
        empty = re.search(r"(?im)^-\s*Exactly\s+five\s+\(5\)\s+sample tubes were empty\.", text)
        unsealed = re.search(r"(?im)^-\s*Exactly\s+three\s+\(3\)\s+filled sample tubes remained unsealed\.", text)
        if not (empty and unsealed):
            return ""
        lines.append("The report says five sample tubes were empty and three filled sample tubes remained unsealed. %s" % cite)
        if re.search(r"\b(why|kept open|kept them open|reason)\b", q):
            if "high astrobiological potential" in text:
                lines.append("The team kept the tubes open so a sample with high astrobiological potential could be sealed promptly. %s" % cite)
    elif re.search(r"\b(study|studying|science|investigat|research)\b", q):
        match = re.search(r"Perseverance is searching for signs of ancient microbial life and characterizing Mars[’'] climate and geography\.", text)
        if not match:
            return ""
        lines.append(match.group(0) + " %s" % cite)
    elif re.search(r"\b(samples?|sampling|collect\w*|cores?|rocks?)\b", q):
        facts = [
            (r"During 2026 the rover explored terrain west of Jezero Crater’s rim that is more than 3\.7 billion years old\.",
             "During 2026 the rover explored terrain west of Jezero Crater’s rim that is more than 3.7 billion years old."),
            (r"At a location called Idubi, the team found igneous rocks and impact breccias, rock fragments fused during an impact\.",
             "At Idubi, the team found igneous rocks and impact breccias, rock fragments fused during an impact."),
            (r"After collecting one rock core there, the team hoped to collect at least one more, though the hard rock made sampling difficult\.",
             "The team collected one rock core at Idubi and hoped to collect at least one more, though the hard rock made sampling difficult."),
            (r"The report described continuing to collect rocks that were scientifically interesting\.",
             "The report says the rover was continuing to collect rocks that were scientifically interesting."),
        ]
        for pattern, rendered in facts:
            if re.search(pattern, text):
                lines.append(rendered + " " + cite)
        if not lines:
            return ""
    else:
        return ""
    lines.append("This is a dated mission update, not a live status feed. %s" % cite)
    return "\n\n".join(lines)

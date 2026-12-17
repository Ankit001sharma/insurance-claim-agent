"""Turns the researchers' findings in the case file into the text the decider reads."""

SOURCE_TITLES = {"record": "Proven by the records",
                 "insurer_claim": "Only claimed by the insurer (no record backs it)",
                 "patient_claim": "Only claimed by the policyholder (no record backs it)"}


def render(medical: dict | None, policy: dict | None) -> str:
    lines = ["RESEARCH BRIEFING (prepared by the team; every quote below has been checked)"]
    if medical:
        lines.append("Medical evidence:")
        for source, title in SOURCE_TITLES.items():
            items = [f for f in medical.get("findings", []) if f["source"] == source]
            if items:
                lines.append(f"  {title}:")
                lines += [f"  - [{f['point']}] {f['finding']} (quote: \"{f['quote']}\")" for f in items]
        if medical.get("missing"):
            lines.append("  Not in the records at all: " + "; ".join(medical["missing"]))
    if policy and policy.get("passages"):
        lines.append("Policy and regulations found:")
        for p in policy["passages"]:
            lines.append(f"  - [{p['rule']}] helps {p['helps']}: \"{p['quote']}\" "
                         f"(chunk_id {p['chunk_id']}, {p.get('document')}, p.{p.get('page')})"
                         + (f" - {p['applies_because']}" if p.get("applies_because") else ""))
    return "\n".join(lines) if len(lines) > 1 else ""


JUDGE_NOTE = """YOUR ROLE: you are the judge. Decide as an Insurance Ombudsman would, on the evidence, not on
which side argued more. Records outweigh claims; a point that rests only on what a party says is weak.
The insurer must prove the exclusion it relies on, and the policyholder must show the stay and
treatment the claim is for. A point the other side conceded counts against the side that made the
concession. Many rejections are valid: accept when the records support the insurer."""


def _quote(c: dict | None) -> str:
    if not c:
        return ""
    where = f"chunk_id {c['chunk_id']}" if c.get("chunk_id") else "case"
    return f' ({where}: "{c["quote"]}")'


def render_debate(patient: dict | None, insurer: dict | None,
                  patient_reply: dict | None = None, insurer_reply: dict | None = None) -> str:
    """The debate as the judge reads it. P1.. are the patient's points, I1.. the insurer's."""
    if not (patient or insurer):
        return ""
    lines = ["THE DEBATE (every quote below has been checked; points whose quote failed were removed)"]
    for label, tag, side in (("Policyholder's advocate", "P", patient), ("Insurer's counsel", "I", insurer)):
        if not side:
            continue
        lines.append(f"{label}:")
        if not side["points"]:
            lines.append("  (no point survived the quote check)")
        for i, p in enumerate(side["points"], 1):
            lines.append(f"  {tag}{i} [{p['ground']}] {p['claim']}{_quote(p['citation'])}")
        if side.get("weakness"):
            lines.append(f"  Admits the other side's best argument is: {side['weakness']}")
    for label, tag, reply in (("Insurer's counsel", "P", insurer_reply), ("Policyholder's advocate", "I", patient_reply)):
        if not reply or not (reply["answers"] or reply["concedes"]):
            continue
        lines.append(f"{label} replies:")
        if reply["concedes"]:
            lines.append("  Concedes " + ", ".join(f"{tag}{n}" for n in reply["concedes"]))
        for a in reply["answers"]:
            note = " (its quote could not be found, so it is unsupported)" if a["unsupported_quote"] else ""
            lines.append(f"  On {tag}{a['to']}: {a['response']}{_quote(a['citation'])}{note}")
    lines.append("")
    lines.append(JUDGE_NOTE)
    return "\n".join(lines)

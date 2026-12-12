"""Conservative product decision derived from validated evidence, never used for scoring."""

import re


def decision(trace):
    result = trace.get("result")
    if not result:
        return {
            "verdict": "Needs review",
            "issues": ["No valid grounded response."],
            "explanation": "",
        }
    answer = result["answer"]
    issues = list(result["issues"])
    for role in result["missing_roles"]:
        issues.append(f"{role} record lacks a resolved citation.")
    for clause in answer["clauses"]:
        calc = clause["calculation"]
        if calc and calc["operation"] == "cycles" and clause["status"] == "contradicted":
            issues.append(
                "The listed phases do not confirm the claimed course. Check whether later cycles were omitted."
            )
        if clause["status"] == "unknown" or clause["missing_fields"]:
            issues.extend(clause["missing_fields"])
        if not calc:
            # Do not surface a generated number absent from the cited rows.
            text = " ".join(result["citations"][k]["quote"] for k in clause["row_keys"])

            def numbers(s):
                return set(re.findall(r"(?<!\w)\d+(?:\.\d+)?", s.replace(",", "")))

            if numbers(answer["explanation"]) - numbers(text):
                issues.append("A number in the explanation could not be confirmed from these rows.")
    return {
        "verdict": "Needs review" if issues else result["display"],
        "issues": list(dict.fromkeys(issues)),
        "explanation": answer["explanation"]
        if not issues or all(c["calculation"] for c in answer["clauses"])
        else "Check the cited rows and resolve the missing evidence before signoff.",
    }

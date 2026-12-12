"""Human-readable deterministic calculations with input provenance."""

import re
from decimal import ROUND_HALF_UP, Decimal


def number(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"-?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?", value
    ):
        raise ValueError("invalid decimal")
    return Decimal(value.replace(",", ""))


def rate(count, denominator, places=2):
    a, b = number(count), number(denominator)
    if not (b > 0 and 0 <= a <= b and a == int(a) and b == int(b)):
        raise ValueError("invalid event fraction")
    return (100 * a / b).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def cycles(spans):
    if not spans:
        raise ValueError("unreported cycles")
    count = end = 0
    for start, last in sorted(spans):
        if type(start) is not int or type(last) is not int or not 1 <= start <= last:
            raise ValueError("invalid cycle bounds")
        count += max(0, last - max(end, start - 1))
        end = max(end, last)
    return count


def difference(a, b, *, relative=False):
    for key in ("endpoint", "time", "unit"):
        if not a.get(key) or a[key] != b.get(key):
            raise ValueError("unknown or incompatible " + key)
    if a["unit"].lower() not in ("%", "percent", "percentage", "percentage of participants"):
        raise ValueError("expected percent estimates")
    x, y = number(a["estimate"]), number(b["estimate"])
    if relative:
        if y == 0:
            raise ValueError("undefined relative change")
        return 100 * (x - y) / y, "relative percent"
    return x - y, "percentage points"


def calculate(calc, facts):
    bound = [facts[key] for key in calc.inputs]
    if len(set(calc.inputs)) != len(bound):
        raise ValueError("reused operand")
    if calc.operation == "rate" and len(bound) == 1:
        event = bound[0]["fields"]
        value, unit = rate(event["count"], event["denominator"]), "%"
    elif calc.operation == "cycles" and bound:
        if len({(b["section"], b["group"]) for b in bound}) != 1:
            raise ValueError("cannot pool regimens")
        spans = [
            tuple(map(int, re.split(r"\s*(?:to|[-–])\s*", interval)))
            for b in bound
            for interval in b["fields"]["cycles"]
        ]
        value, unit = Decimal(cycles(spans)), "cycles"
    elif calc.operation in ("difference", "relative") and len(bound) == 2:
        value, unit = difference(
            *(b["fields"] for b in bound), relative=calc.operation == "relative"
        )
    else:
        raise ValueError("invalid operation or arity")
    if unit != calc.unit or number(calc.result) != value:
        raise ValueError("unverified calculation")

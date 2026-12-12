"""Local, pinned, zero external API cost verifier. Compact IDs are expanded server-side."""

import json
import os
from decimal import Decimal
from urllib.request import Request, urlopen

from .contracts import canonical
from .models import ALIAS, CONTEXT, PORT
from .verify import Budget, Pricing


def budget():
    zero = Decimal("0")
    return Budget(
        Decimal(os.environ.get("MAX_USD", "0")),
        Pricing(
            ALIAS, "Local llama.cpp CPU inference. No metered API.", "2026-12-12", zero, zero, zero
        ),
    )


def call(path, data=None):
    req = Request(
        f"http://127.0.0.1:{PORT}/" + path,
        data=canonical(data).encode() if data is not None else None,
        headers={"Content-Type": "application/json"},
    )
    with urlopen(req, timeout=900 if path == "v1/chat/completions" else 180) as handle:
        return json.load(handle)


class Llama:
    def __init__(self):
        if call("v1/models")["data"][0]["id"] != ALIAS:
            raise ValueError("verifier revision mismatch")

    @staticmethod
    def count(text):
        return len(
            call("tokenize", {"content": text, "add_special": False, "parse_special": False})[
                "tokens"
            ]
        )

    def upper_bound(self, messages, schema):
        return CONTEXT, 256

    def complete(self, messages, schema, request_id):
        rows = json.loads(messages[2]["content"])["rows"]
        if not rows:
            raise ValueError("empty pack")
        definition = {
            "type": "object",
            "additionalProperties": False,
            "required": ["label", "rows", "missing", "phrase", "reason"],
            "properties": {
                "label": {"enum": ["Entailment", "Contradiction"]},
                "rows": {
                    "type": "array",
                    "items": {"enum": list(rows)},
                    "minItems": 1,
                    "maxItems": 16,
                },
                "missing": {"type": "boolean"},
                "phrase": {"type": "string", "maxLength": 80},
                "reason": {"type": "string", "maxLength": 180},
            },
        }
        payload = {
            "messages": messages,
            "model": ALIAS,
            "temperature": 0,
            "seed": 42,
            "max_tokens": 256,
            "cache_prompt": False,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "verdict", "strict": True, "schema": definition},
            },
        }
        result = call("v1/chat/completions", payload)
        usage = result["usage"]
        return {
            "id": result["id"],
            "model": result["model"],
            "usage": {
                "inputs": usage["prompt_tokens"],
                "outputs": usage["completion_tokens"],
                "cached": usage.get("prompt_tokens_details", {}).get("cached_tokens", 0),
            },
            "content": result["choices"][0]["message"]["content"],
            "compact": True,
        }

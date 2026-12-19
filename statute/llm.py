"""LLM backends. Each one is a function (system_prompt, user_message) -> dict.

Free options use the OpenAI-compatible chat endpoint that Gemini, Groq, Ollama and OpenRouter offer,
called with the standard library (no extra packages). Claude uses the Anthropic SDK.
Whatever the backend, the reply is shape-checked here and fact-checked in qa.verify().
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from typing import Callable

LLM = Callable[[str, str], dict]

# yes / no: the code settles it for the facts given. probably_yes / probably_not: some deciding
# condition is "unclear" for the asker's facts. answer: a settled answer to a non-yes/no question
# ("how much", "what"). not_covered: the code is silent.
VERDICTS = ["yes", "no", "probably_yes", "probably_not", "answer", "not_covered"]
MET = ["yes", "no", "unclear"]

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "conditions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "condition": {"type": "string"},
                    "section": {"type": "string"},
                    "term": {"type": "string"},
                    "asker_words": {"type": "string"},
                    "met": {"type": "string", "enum": MET},
                    "why": {"type": "string"},
                },
                "required": ["condition", "section", "term", "asker_words", "met", "why"],
                "additionalProperties": False,
            },
        },
        "verdict": {"type": "string", "enum": VERDICTS},
        "answer": {"type": "string"},
        "citations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"section": {"type": "string"}, "quote": {"type": "string"}},
                "required": ["section", "quote"],
                "additionalProperties": False,
            },
        },
        "caveats": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["conditions", "verdict", "answer", "citations", "caveats"],
    "additionalProperties": False,
}

JSON_INSTRUCTION = """

Reply with ONE JSON object and nothing else, in exactly this shape:
{"conditions": [{"condition": "...", "section": "12-1-103", "term": "...", "asker_words": "words copied from the question", "met": "yes" | "no" | "unclear", "why": "..."}],
 "verdict": "yes" | "no" | "probably_yes" | "probably_not" | "answer" | "not_covered",
 "answer": "...",
 "citations": [{"section": "12-1-102", "quote": "exact words from that section"}],
 "caveats": ["..."]}"""

# name: (OpenAI-compatible chat URL, env var with the key, default model, send JSON schema?)
PROVIDERS = {
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
               "GEMINI_API_KEY", "gemini-flash-latest", True),  # alias: survives model retirements
    "groq": ("https://api.groq.com/openai/v1/chat/completions",
             "GROQ_API_KEY", "openai/gpt-oss-120b", False),
    "ollama": ("http://localhost:11434/v1/chat/completions",
               None, "qwen2.5:7b", True),
    # "openrouter/free" picks a free model that supports the JSON schema; set STATUTE_MODEL
    # to a specific ":free" model ID for the same model on every run.
    "openrouter": ("https://openrouter.ai/api/v1/chat/completions",
                   "OPENROUTER_API_KEY", "openrouter/free", True),
}
RETRY_CODES = {429, 500, 502, 503}  # rate limit or a busy server: worth retrying
RETRY_WAITS = [10, 30]              # seconds before the 2nd and 3rd attempt (or the server's hint)
CLAUDE_MODEL = "claude-opus-5-5"
DEFAULT_PROVIDER = "groq"


def provider_name(provider: str | None = None) -> str:
    return provider or os.environ.get("STATUTE_PROVIDER", DEFAULT_PROVIDER)


def model_name(provider: str) -> str:
    default = CLAUDE_MODEL if provider == "claude" else PROVIDERS[provider][2]
    return os.environ.get("STATUTE_MODEL", default)


def get_llm(provider: str | None = None) -> LLM:
    provider = provider_name(provider)
    if provider == "claude":
        return call_claude
    if provider not in PROVIDERS:
        raise ValueError(f"Unknown provider '{provider}'. Use one of: {', '.join([*PROVIDERS, 'claude'])}.")
    return lambda system, user: call_openai_compatible(provider, system, user)


# ---------- reading the model's reply ----------

def extract_json(text: str) -> dict:
    """Take the JSON object out of a reply, even if the model wrapped it in ``` or prose."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end < start:
        raise ValueError("The model did not return JSON.")
    return json.loads(text[start:end + 1])


VERDICT_ALIASES = {"probably_no": "probably_not", "not_covered_by_the_code": "not_covered"}


def check_shape(data: dict) -> dict:
    """Make sure the reply has the fields qa.verify() relies on, with the right types."""
    if isinstance(data.get("verdict"), str):  # accept "Probably no" / "probably no" spellings
        v = data["verdict"].strip().lower().replace(" ", "_").replace("-", "_")
        data["verdict"] = VERDICT_ALIASES.get(v, v)
    ok = (data.get("verdict") in VERDICTS
          and isinstance(data.get("answer"), str)
          and isinstance(data.get("citations"), list)
          and all(isinstance(c, dict) and isinstance(c.get("section"), str)
                  and isinstance(c.get("quote"), str) for c in data["citations"])
          and isinstance(data.get("caveats", []), list)
          and isinstance(data.get("conditions", []), list)
          and all(isinstance(c, dict) and c.get("met") in MET
                  and isinstance(c.get("condition"), str) and isinstance(c.get("section"), str)
                  for c in data.get("conditions", [])))
    if not ok:
        raise ValueError("The model's JSON is missing fields or has the wrong types.")
    data.setdefault("caveats", [])
    data.setdefault("conditions", [])
    for c in data["conditions"]:
        c.setdefault("why", "")
        for key in ("term", "asker_words"):
            c[key] = c.get(key) if isinstance(c.get(key), str) else ""
    return data


# ---------- backends ----------

def call_openai_compatible(provider: str, system: str, user: str) -> dict:
    url, key_env, _, send_schema = PROVIDERS[provider]
    key = os.environ.get(key_env) if key_env else "not-needed"
    if not key:
        raise RuntimeError(f"set the {key_env} environment variable; the README shows how to get a free key")

    body = {
        "model": model_name(provider),
        "temperature": 0,
        # Some free tiers count the maximum output against a tokens-per-minute limit, so keep it modest.
        "max_tokens": 4000,
        "messages": [{"role": "system", "content": system + JSON_INSTRUCTION},
                     {"role": "user", "content": user}],
    }
    if send_schema:
        body["response_format"] = {"type": "json_schema",
                                   "json_schema": {"name": "answer", "schema": ANSWER_SCHEMA}}

    request = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}",
                 # Some providers' firewalls block Python's default "Python-urllib" client name.
                 "User-Agent": "statute-assistant/0.1"})
    for wait in RETRY_WAITS + [None]:
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                reply = json.load(response)
            break
        except urllib.error.HTTPError as e:
            if e.code in RETRY_CODES and wait is not None:  # busy or rate-limited: wait, try again
                hinted = e.headers.get("retry-after") if e.headers else None
                try:
                    wait = min(max(wait, float(hinted)), 60) if hinted else wait
                except ValueError:
                    pass
                time.sleep(wait)
                continue
            raise RuntimeError(f"{provider} returned HTTP {e.code}: {e.read().decode()[:300]}") from e
        except (TimeoutError, urllib.error.URLError) as e:  # slow server or a network blip
            if wait is not None:
                time.sleep(wait)
                continue
            reason = getattr(e, "reason", "timed out")
            raise RuntimeError(f"Could not reach {provider} ({reason}).") from e

    return check_shape(extract_json(reply["choices"][0]["message"]["content"]))


def call_claude(system: str, user: str) -> dict:
    """Claude via the Anthropic SDK (paid). Needs `pip install anthropic` and credentials."""
    import anthropic

    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY or an `ant auth login` profile
    response = client.beta.messages.create(
        model=model_name("claude"),
        max_tokens=16000,
        system=system,
        messages=[{"role": "user", "content": user}],
        output_config={"effort": "medium",
                       "format": {"type": "json_schema", "schema": ANSWER_SCHEMA}},
        betas=["server-side-fallback-2026-07-01"],  # on a policy decline, retry on a fallback model
        fallbacks="default",
    )
    if response.stop_reason in ("refusal", "max_tokens"):
        raise RuntimeError(f"Model stopped early ({response.stop_reason}).")
    text = next(b.text for b in response.content if b.type == "text")
    return check_shape(json.loads(text))

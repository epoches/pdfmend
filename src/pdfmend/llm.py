"""Optional LLM helpers: field extraction (DeepSeek) and page reading (Qwen-VL).

Design rules, because this code is published:

* **No key ever lives in the repo.**  Keys come from the environment only
  (``DEEPSEEK_API_KEY`` / ``DASHSCOPE_API_KEY`` / ``PDFMEND_LLM_API_KEY``).
  ``.env.example`` holds placeholders; ``.env`` is git-ignored.
* **No key ever reaches a log or an exception message.**  Errors are masked.
* **Off by default.**  Nothing here runs unless the user calls ``pdfmend
  fields`` or passes ``--ai``; the converter stays fully local.

Every provider speaks the OpenAI-compatible ``/chat/completions`` protocol, so
there is one code path and no vendor SDK.
"""

from __future__ import annotations

import base64
import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from .i18n import t

DEFAULT_PROVIDERS: dict[str, tuple[str, str, str]] = {
    # name: (base_url, model, key env var)
    "deepseek": ("https://api.deepseek.com", "deepseek-chat", "DEEPSEEK_API_KEY"),
    "qwen": (
        "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "qwen3-vl-plus",
        "DASHSCOPE_API_KEY",
    ),
    "openai": ("https://api.openai.com/v1", "gpt-4o-mini", "OPENAI_API_KEY"),
}


class LLMError(RuntimeError):
    """The provider refused or answered something unusable."""


class MissingKeyError(LLMError):
    """No API key in the environment."""


def _mask(key: str) -> str:
    if not key:
        return "(empty)"
    if len(key) <= 8:
        return "*" * len(key)
    return f"{key[:4]}...{key[-4:]}"


@dataclass(frozen=True)
class Config:
    provider: str
    base_url: str
    model: str
    api_key: str = field(default="", repr=False)  # never in repr()
    timeout: float = 90.0

    def describe(self) -> str:
        return f"{self.provider} / {self.model} / key={_mask(self.api_key)}"


def config_from_env(provider: str | None = None, model: str | None = None) -> Config:
    """Resolve provider settings from flags first, then the environment."""
    name = (provider or os.environ.get("PDFMEND_LLM_PROVIDER") or "deepseek").lower()
    if name not in DEFAULT_PROVIDERS:
        raise LLMError(
            t("llm.unknown_provider", name=name, options=", ".join(sorted(DEFAULT_PROVIDERS)))
        )
    base, default_model, key_env = DEFAULT_PROVIDERS[name]
    return Config(
        provider=name,
        base_url=os.environ.get("PDFMEND_LLM_BASE_URL") or base,
        model=model or os.environ.get("PDFMEND_LLM_MODEL") or default_model,
        api_key=os.environ.get("PDFMEND_LLM_API_KEY") or os.environ.get(key_env, ""),
        timeout=float(os.environ.get("PDFMEND_LLM_TIMEOUT") or 90),
    )


def _post(path: str, payload: dict, cfg: Config) -> dict:
    if not cfg.api_key:
        _, _, key_env = DEFAULT_PROVIDERS[cfg.provider]
        raise MissingKeyError(t("llm.no_key", provider=cfg.provider, env=key_env))
    request = urllib.request.Request(
        cfg.base_url.rstrip("/") + path,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {cfg.api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=cfg.timeout) as response:
            body = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        detail = detail.replace(cfg.api_key, _mask(cfg.api_key))
        raise LLMError(t("llm.http_error", provider=cfg.provider, code=exc.code, detail=detail)) from exc
    except urllib.error.URLError as exc:
        raise LLMError(t("llm.connect_error", url=cfg.base_url, reason=exc.reason)) from exc
    except TimeoutError as exc:
        raise LLMError(t("llm.timeout", provider=cfg.provider, seconds=cfg.timeout)) from exc
    try:
        return json.loads(body)
    except json.JSONDecodeError as exc:
        raise LLMError(t("llm.bad_json", body=body[:200])) from exc


def chat(
    messages: list[dict],
    cfg: Config | None = None,
    *,
    json_object: bool = False,
    max_tokens: int = 2000,
    temperature: float = 0.2,
) -> str:
    cfg = cfg or config_from_env()
    payload: dict = {
        "model": cfg.model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if json_object:
        payload["response_format"] = {"type": "json_object"}
    body = _post("/chat/completions", payload, cfg)
    try:
        content = body["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMError(t("llm.no_choices", body=str(body)[:200])) from exc
    if isinstance(content, list):  # some VL models return content parts
        content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
    return content or ""


def parse_json(text: str) -> dict:
    """Tolerate ```json fences and chatter around the object."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1] if "\n" in cleaned else cleaned
        if cleaned.rstrip().endswith("```"):
            cleaned = cleaned.rstrip()[:-3]
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise LLMError(t("llm.not_object", body=text[:200]))
    try:
        value = json.loads(cleaned[start : end + 1])
    except json.JSONDecodeError as exc:
        raise LLMError(t("llm.parse_failed", error=exc.msg, body=text[:200])) from exc
    if not isinstance(value, dict):
        raise LLMError(t("llm.json_not_object"))
    return value


def system_prompt() -> str:
    return t("llm.system_prompt")


def vision_prompt() -> str:
    return t("llm.vision_prompt")


def _data_url(image: bytes, mime: str = "image/png") -> str:
    return f"data:{mime};base64,{base64.b64encode(image).decode('ascii')}"


def build_field_messages(
    text: str,
    schema: dict,
    images: list[bytes] | None = None,
    max_chars: int = 12000,
) -> list[dict]:
    clipped = text if len(text) <= max_chars else text[:max_chars] + t("llm.truncated")
    body = (
        t("llm.schema_header")
        + json.dumps(schema, ensure_ascii=False, indent=2)
        + t("llm.doc_text_header")
        + clipped
    )
    if not images:
        return [
            {"role": "system", "content": system_prompt()},
            {"role": "user", "content": body},
        ]
    parts: list[dict] = [{"type": "text", "text": body}]
    for image in images:
        parts.append({"type": "image_url", "image_url": {"url": _data_url(image)}})
    return [
        {"role": "system", "content": vision_prompt()},
        {"role": "user", "content": parts},
    ]


def extract_fields(
    text: str,
    schema: dict,
    cfg: Config | None = None,
    **kwargs,
) -> dict:
    """Ask the model for the schema fields; returns the parsed object."""
    cfg = cfg or config_from_env()
    messages = build_field_messages(text, schema)
    content = chat(messages, cfg, json_object=True, max_tokens=1500, **kwargs)
    return parse_json(content)


def chunk_prompt() -> str:
    return t("llm.chunk_prompt")


def build_chunk_messages(
    text: str,
    schema_text: str,
    title: str,
    page_start: int = 0,
    page_end: int = 0,
    context: str | None = None,
    focus: list[str] | None = None,
    images: list[bytes] | None = None,
    max_chars: int = 20000,
) -> list[dict]:
    """Prompt for one chunk: a page range, a field list, and quoted evidence."""
    clipped = text if len(text) <= max_chars else text[:max_chars] + t("llm.chunk_truncated")
    head = t("llm.chunk_header", title=title, start=page_start, end=page_end, schema=schema_text)
    if focus:
        head += t("llm.chunk_focus", fields=t("common.list_sep").join(focus))
    if context:
        head += t("llm.chunk_context", context=context)
    body = head + t("llm.chunk_body") + clipped
    if not images:
        return [
            {"role": "system", "content": chunk_prompt()},
            {"role": "user", "content": body},
        ]
    parts: list[dict] = [{"type": "text", "text": body}]
    for image in images:
        parts.append({"type": "image_url", "image_url": {"url": _data_url(image)}})
    return [
        {"role": "system", "content": chunk_prompt() + t("llm.chunk_vision_note")},
        {"role": "user", "content": parts},
    ]


def extract_chunk(
    text: str,
    schema_text: str,
    title: str,
    page_start: int = 0,
    page_end: int = 0,
    cfg: Config | None = None,
    *,
    context: str | None = None,
    focus: list[str] | None = None,
    images: list[bytes] | None = None,
    max_tokens: int = 2000,
) -> dict:
    """One chunk -> ``{"fields": {name: {value, evidence, source_page, confidence}}}``."""
    cfg = cfg or config_from_env()
    messages = build_chunk_messages(
        text, schema_text, title, page_start, page_end, context=context, focus=focus, images=images
    )
    data = parse_json(chat(messages, cfg, json_object=True, max_tokens=max_tokens))
    fields = data.get("fields")
    return {"fields": fields} if isinstance(fields, dict) else data


def understand_image(
    image_bytes: bytes,
    question: str,
    cfg: Config | None = None,
    mime: str = "image/png",
) -> str:
    """One-shot question about a page image (Qwen-VL or any vision model)."""
    cfg = cfg or config_from_env()
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": question},
                {"type": "image_url", "image_url": {"url": _data_url(image_bytes, mime)}},
            ],
        }
    ]
    return chat(messages, cfg, max_tokens=1200)

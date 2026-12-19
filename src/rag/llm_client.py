# -*- coding: utf-8 -*-
"""Provider-agnostic LLM client for the Task 4 Editor / single-agent baseline.

Uses the OpenAI-compatible chat-completions protocol, so the same code works with
  - a local server (vLLM / Ollama / llama.cpp): base_url="http://localhost:8000/v1"
  - an external API: base_url="https://api.openai.com/v1" (requires LLM_API_KEY)

Every call is logged to llm_log.jsonl with the model snapshot, prompt hash, request
parameters, passage ids and the raw response. Responses are cached by request hash so
the 50 evaluation cases can be replayed identically across ablations.

temperature=0 is NOT fully deterministic; the log is the record of what actually ran.
"""
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

DEFAULT_LOG = "llm_log.jsonl"
DEFAULT_CACHE = "cache"
CLIENT_VERSION = "llm_client/0.2"


class LLMClient:
    def __init__(self, base_url, model, api_key_env="LLM_API_KEY",
                 log_path=DEFAULT_LOG, cache_dir=DEFAULT_CACHE, timeout=120,
                 client_version=CLIENT_VERSION):
        self.base_url = base_url.rstrip("/")
        self.model = model                      # exact snapshot id, not a moving alias
        self.api_key = os.environ.get(api_key_env, "")
        self.log_path = log_path
        self.cache_dir = cache_dir
        self.timeout = timeout
        self.client_version = client_version
        os.makedirs(cache_dir, exist_ok=True)

    # ---- helpers ---------------------------------------------------------
    @staticmethod
    def _sha_text(obj):
        return hashlib.sha256(obj.encode("utf-8")).hexdigest()

    @staticmethod
    def _sha(obj):
        blob = json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")
        return hashlib.sha256(blob).hexdigest()

    def _log(self, record):
        with open(self.log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")

    def _post(self, payload):
        url = self.base_url + "/chat/completions"
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    # ---- main API --------------------------------------------------------
    def generate_json(self, request_id, messages, json_schema=None,
                      prompt_version="v1", temperature=0.0, passage_ids=None,
                      use_cache=True):
        """Call the model and return the parsed JSON object.

        json_schema: optional JSON Schema dict; when given, the request asks for
        Structured Outputs (json_schema). The caller must still validate the result
        with the Validator -- schema validity is not correctness.
        """
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if json_schema is not None:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "advice", "schema": json_schema, "strict": True},
            }
        request_key = self._sha({
            "model": self.model, "messages": messages, "temperature": temperature,
            "schema": json_schema, "prompt_version": prompt_version,
        })
        cache_file = os.path.join(self.cache_dir, request_key + ".json")

        started = time.time()
        raw_content = None
        if use_cache and os.path.exists(cache_file):
            with open(cache_file, encoding="utf-8") as fh:
                cached = json.load(fh)
            raw_content = cached["raw_response"]
            cache_hit = True
        else:
            cache_hit = False
            try:
                resp = self._post(payload)
                raw_content = resp["choices"][0]["message"]["content"]
            except urllib.error.URLError as ex:
                self._log({"request_id": request_id, "error": repr(ex),
                           "model": self.model, "timestamp": datetime.now(timezone.utc).isoformat()})
                raise
            with open(cache_file, "w", encoding="utf-8") as fh:
                json.dump({"raw_response": raw_content, "request_key": request_key}, fh,
                          ensure_ascii=False, indent=2)

        parsed = json.loads(raw_content)
        generation_config = {
            "model": self.model,
            "temperature": temperature,
            "response_format": payload.get("response_format"),
        }
        self._log({
            "request_id": request_id,
            "client_version": self.client_version,
            "model": self.model,
            "prompt_version": prompt_version,
            "prompt_sha256": self._sha({"messages": messages}),
            "generation_config": generation_config,
            "temperature": temperature,
            "passage_ids": passage_ids or [],
            "request_key": request_key,
            "cache_hit": cache_hit,
            "latency_ms": int((time.time() - started) * 1000),
            "raw_response": raw_content,
            "response_sha256": self._sha_text(raw_content),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        return parsed

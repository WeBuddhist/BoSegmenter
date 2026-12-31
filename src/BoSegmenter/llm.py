"""One question to a language model, through LiteLLM. Its settings are environment variables:

  LLM_MODEL       which model, if none is chosen with the `model` parameter: a name in MODELS, or "company/model";
                  without it, gemini
  the API key     under the company's usual name: GEMINI_API_KEY, ANTHROPIC_API_KEY, OPENAI_API_KEY, ...
  LLM_API_BASE    only to use another address than the company's own
  LLM_CACHE       the folder for saved answers; without it, ~/.cache/bosegmenter

A key is never saved or shown.
"""
import hashlib
import json
import os
import re
import tempfile
import time

MODELS = {  # the short names
    "gemini": "gemini/gemini-3.8-flash",
    "claude": "anthropic/claude-sonnet-5-6",
    "chatgpt": "openai/gpt-5.6-terra",
}


def full_name(model=None):
    """The model as "company/model". Raises ValueError if it is neither that nor a short name."""
    model = model or os.environ.get("LLM_MODEL") or "gemini"
    if model not in MODELS and "/" not in model:
        raise ValueError(f"model must be one of: {', '.join(MODELS)}, or company/model")
    return MODELS.get(model, model)


def _litellm():
    os.environ.setdefault("LITELLM_MODE", "PRODUCTION")  # or LiteLLM may read a .env file by itself
    try:
        import litellm
    except ImportError:
        raise RuntimeError("the modes with ai need LiteLLM: see Install in the README") from None
    litellm.suppress_debug_info = True
    litellm.drop_params = True  # leave out settings that a model does not know
    litellm.register_model({"claude-sonnet-5-6": {  # LiteLLM 1.113.4 does not know yet what this model can do
        "litellm_provider": "anthropic", "mode": "chat",
        "supports_native_structured_output": True, "supports_response_schema": True, "supports_reasoning": True,
        "supports_output_config": True, "supports_adaptive_thinking": True, "supports_low_reasoning_effort": True}})
    return litellm


def _without_keys(message):
    for name, value in os.environ.items():
        if name.endswith("_KEY") and len(value) > 7:
            message = message.replace(value, "[key]")
    return re.sub(r"(sk-|AIza|AQ\.)[\w*.\-]+", "[key]", message)


def check_settings(model):
    """Raises RuntimeError if LiteLLM or the API key is missing, before anything is sent."""
    known = _litellm().validate_environment(model)
    if not known["keys_in_environment"] and known["missing_keys"] and not os.environ.get("LLM_API_BASE"):
        raise RuntimeError(f"no API key for {model}: set {' or '.join(sorted(known['missing_keys']))}")


def ask(model, system, user, shape):
    """The model's answer, as text. model: as "company/model". shape: the JSON schema it must follow. The same
    question is never paid for twice. Raises RuntimeError if there is no answer."""
    base = os.environ.get("LLM_API_BASE") or None
    question = dict(
        model=model, api_base=base, reasoning_effort="low",
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        response_format={"type": "json_schema", "json_schema": {"name": "cuts", "schema": shape, "strict": True}})
    folder = os.environ.get("LLM_CACHE") or os.path.join(os.path.expanduser("~"), ".cache", "bosegmenter")
    name = hashlib.sha256(json.dumps(question, sort_keys=True).encode()).hexdigest()[:32]
    saved = os.path.join(folder, name + ".json")
    if os.path.exists(saved):
        with open(saved, encoding="utf-8") as f:
            return json.load(f)["answer"]

    litellm = _litellm()
    busy = (litellm.RateLimitError, litellm.Timeout, litellm.APIConnectionError, litellm.InternalServerError,
            litellm.ServiceUnavailableError)
    for wait in (3, 6, None):
        try:
            answer = litellm.completion(**question, timeout=120, max_retries=0).choices[0].message.content or ""
            break
        except Exception as e:  # each company has its own errors
            message = _without_keys(str(e))
            if isinstance(e, (litellm.AuthenticationError, litellm.PermissionDeniedError)) or "API key not valid" in message:
                raise RuntimeError(f"the API key for {model} was not accepted") from None
            if wait is None or not isinstance(e, busy):
                raise RuntimeError(f"no answer from {model}: {message[:300]}") from None
        time.sleep(wait)
    answer = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", answer)  # some models put JSON in a code block
    os.makedirs(folder, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=folder, delete=False, encoding="utf-8") as f:
        json.dump({"model": model, "answer": answer}, f, ensure_ascii=False)
    os.replace(f.name, saved)
    return answer

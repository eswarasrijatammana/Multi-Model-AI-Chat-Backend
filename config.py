"""Configuration is read ONLY from environment variables. No keys live in source files.
Inspecting the configuration never makes a network call and never prints a key."""
import os

PROVIDER_ENV = {
    "openai": ("OPENAI_API_KEY", "OPENAI_MODEL"),
    "gemini": ("GEMINI_API_KEY", "GEMINI_MODEL"),
}
DEFAULT_MAX_PROMPT_CHARS = 1000
DEFAULT_RETRY_BASE_SECONDS = 0.5


def _env(env):
    return os.environ if env is None else env


def inspect_config(env=None):
    """Report which providers are ready. Returns booleans only, never key values."""
    e = _env(env)
    report = {"mock": {"ready": True, "problems": []}}
    for name, (key_env, model_env) in PROVIDER_ENV.items():
        key_present = bool(str(e.get(key_env, "")).strip())
        model_set = bool(str(e.get(model_env, "")).strip())
        problems = []
        if not key_present:
            problems.append(f"{key_env} is not set")
        if not model_set:
            problems.append(f"{model_env} is not set")
        report[name] = {"api_key_env": key_env, "key_present": key_present,
                        "model_env": model_env, "model_set": model_set,
                        "ready": not problems, "problems": problems}
    return report


def require_config(name, env=None):
    """Return (api_key, model) or raise ConfigError with a clear LOCAL message."""
    from errors import ConfigError
    e = _env(env)
    key_env, model_env = PROVIDER_ENV[name]
    problems = []
    api_key = str(e.get(key_env, "")).strip()
    model = str(e.get(model_env, "")).strip()
    if not api_key:
        problems.append(f"{key_env} is not set. Export it in your shell; never put keys in source files")
    if not model:
        problems.append(f"{model_env} is not set. Choose a currently supported model from your account documentation")
    if problems:
        raise ConfigError("; ".join(problems) + ". No network call was made.")
    return api_key, model


def max_prompt_chars(env=None):
    try:
        value = int(_env(env).get("MAX_PROMPT_CHARS", DEFAULT_MAX_PROMPT_CHARS))
        return value if value > 0 else DEFAULT_MAX_PROMPT_CHARS
    except (TypeError, ValueError):
        return DEFAULT_MAX_PROMPT_CHARS


def retry_base_seconds(env=None):
    try:
        value = float(_env(env).get("RETRY_BASE_SECONDS", DEFAULT_RETRY_BASE_SECONDS))
        return value if value >= 0 else DEFAULT_RETRY_BASE_SECONDS
    except (TypeError, ValueError):
        return DEFAULT_RETRY_BASE_SECONDS

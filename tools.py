"""Tool-call dispatcher (exercise 7). Only registered tool names with valid arguments run."""
from errors import ToolError


def _word_count(text):
    return len(text.split())


def _add(a, b):
    return a + b


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


TOOLS = {
    "word_count": (_word_count, {"text": lambda v: isinstance(v, str)}),
    "add": (_add, {"a": _is_number, "b": _is_number}),
}


def dispatch(call):
    if not isinstance(call, dict):
        raise ToolError("Tool call must be an object with 'name' and 'arguments'.")
    name = call.get("name")
    args = call.get("arguments")
    if not isinstance(name, str) or name not in TOOLS:
        raise ToolError(f"Unknown tool: {name!r}. Allowed tools: {', '.join(sorted(TOOLS))}")
    if not isinstance(args, dict):
        raise ToolError("Tool 'arguments' must be an object.")
    func, validators = TOOLS[name]
    if set(args) != set(validators):
        raise ToolError(f"Tool {name!r} expects exactly these arguments: {', '.join(sorted(validators))}")
    for arg_name, is_valid in validators.items():
        if not is_valid(args[arg_name]):
            raise ToolError(f"Argument {arg_name!r} of tool {name!r} has the wrong type.")
    return {"tool": name, "result": func(**args)}


def safe_dispatch(call):
    try:
        return {"ok": True, **dispatch(call)}
    except ToolError as exc:
        return {"ok": False, "error": str(exc)}

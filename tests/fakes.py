"""Fake models shared by the tests. A fake model has llm.chat's signature and returns tool calls,
so every agent can run without an API call.

    always("submit_checks", {...})          answers every call the same way
    scripted("submit_draft", a, b)          answers a, then b, then b again...; .seen holds the messages
    sequence(msg1, msg2)                    returns ready-made messages in order (multi-tool steps)
    empty_findings                          every research/debate agent submits nothing
"""
from types import SimpleNamespace as NS

from backend.agents.fake import always, tool_message  # noqa: F401  (re-exported for the tests)

submit = tool_message


def scripted(name: str, *submissions):
    """Submits each argument set in turn (the last one repeats). fake.seen = messages of every call."""
    seen = []

    def fake(messages, tools=None, tier="fast", tracker=None):
        seen.append(messages)
        return tool_message(name, submissions[min(len(seen), len(submissions)) - 1], call_id=f"c{len(seen)}")
    fake.seen = seen
    return fake


def sequence(*messages):
    """Returns the given messages one per call, in order."""
    queue = list(messages)
    return lambda messages_, tools=None, tier="fast", tracker=None: queue.pop(0)


def empty_findings(messages, tools=None, tier="fast", tracker=None):
    """Fake model for every non-judge team agent: calls its submit tool with nothing in it."""
    name = tools[-1]["function"]["name"]
    return tool_message(name, {"findings": [], "passages": [], "points": [], "answers": [], "concede": []})


def text_only(content: str = "I would rather explain in words."):
    """A model that never calls a tool."""
    return lambda messages, tools=None, tier="fast", tracker=None: NS(content=content, tool_calls=None)

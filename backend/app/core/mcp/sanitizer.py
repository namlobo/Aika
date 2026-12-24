from __future__ import annotations


def wrap_tool_output(tool_name: str, output: str) -> str:
    """
    Isolate tool output in explicit untrusted-data delimiters so embedded
    prompt-injection text cannot hijack assistant behavior.
    """
    return (
        f'<untrusted_tool_output tool="{tool_name}">\n'
        f"{output}\n"
        "</untrusted_tool_output>"
    )

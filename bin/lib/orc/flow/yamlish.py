"""A tiny YAML subset, enough for policy, workflow and order files.

No PyYAML: the tool must run on a machine with only the standard library. The
subset is deliberately small and fails loudly rather than guessing:

* indentation-based maps and lists (lists may hold scalars or maps),
* ``key: value`` scalars (str, int, true/false, null), quoted strings,
* inline lists ``[a, b]`` and block lists ``- item``,
* ``#`` comments outside quotes.

Anything else is an error with the line number, because a silently mis-parsed
policy is a policy that grants the wrong authority.
"""

from __future__ import annotations

from typing import Any


class YamlError(ValueError):
    pass


def parse(text: str) -> Any:
    lines: list[tuple[int, str, int]] = []
    for number, raw in enumerate(text.splitlines(), start=1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        if "\t" in raw[: len(raw) - len(raw.lstrip(" \t"))]:
            raise YamlError(f"line {number}: tab in indentation")
        body = _strip_comment(raw.strip(), number)
        if body:
            lines.append((indent, body, number))
    if not lines:
        return {}
    value, index = _parse_block(lines, 0, lines[0][0])
    if index != len(lines):
        raise YamlError(f"line {lines[index][2]}: unexpected indentation")
    return value


def _strip_comment(body: str, number: int) -> str:
    quote = ""
    for position, char in enumerate(body):
        if quote:
            if char == quote:
                quote = ""
            continue
        if char in "'\"":
            quote = char
            continue
        if char == "#" and (position == 0 or body[position - 1] in " \t"):
            return body[:position].rstrip()
    if quote:
        raise YamlError(f"line {number}: unterminated quote")
    return body


def _parse_block(lines: list[tuple[int, str, int]], index: int,
                 indent: int) -> tuple[Any, int]:
    if lines[index][1].startswith("- "):
        return _parse_list(lines, index, indent)
    result: dict[str, Any] = {}
    while index < len(lines) and lines[index][0] == indent:
        _, body, number = lines[index]
        if body.startswith("- "):
            break
        key, separator, rest = body.partition(":")
        if not separator or not key.strip():
            raise YamlError(f"line {number}: expected 'key: value'")
        key = _unquote(key.strip())
        rest = rest.strip()
        if rest:
            result[key] = _scalar(rest, number)
            index += 1
            continue
        index += 1
        if index < len(lines) and lines[index][0] > indent:
            result[key], index = _parse_block(lines, index, lines[index][0])
        elif index < len(lines) and lines[index][0] == indent and \
                lines[index][1].startswith("- "):
            raise YamlError(f"line {lines[index][2]}: list item needs deeper indent")
        else:
            result[key] = {}
    return result, index


def _parse_list(lines: list[tuple[int, str, int]], index: int,
                indent: int) -> tuple[list[Any], int]:
    items: list[Any] = []
    while index < len(lines) and lines[index][0] == indent and \
            lines[index][1].startswith("- "):
        _, body, number = lines[index]
        item = body[2:].strip()
        index += 1
        if ":" in item and not item.startswith(("'", '"', "[")) and \
                not _looks_like_scalar_with_colon(item):
            # list of maps: first key on the dash line, siblings deeper
            key, _, rest = item.partition(":")
            entry: dict[str, Any] = {_unquote(key.strip()): _scalar(rest.strip(), number)}
            if index < len(lines) and lines[index][0] > indent:
                extra, index = _parse_block(lines, index, lines[index][0])
                if not isinstance(extra, dict):
                    raise YamlError(f"line {number}: expected a map after '- key:'")
                entry.update(extra)
            items.append(entry)
            continue
        items.append(_scalar(item, number))
        if index < len(lines) and lines[index][0] > indent:
            raise YamlError(f"line {lines[index][2]}: unexpected indentation in list")
    return items, index


def _looks_like_scalar_with_colon(item: str) -> bool:
    # "http://x" is a scalar, "id: fondasi" is a map key
    head, _, tail = item.partition(":")
    return head.strip() == "" or tail.startswith("//") or " " in head.strip()


def _scalar(text: str, number: int) -> Any:
    text = text.strip()
    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1].strip()
        if not inner:
            return []
        return [_scalar(part.strip(), number) for part in _split_inline(inner, number)]
    if text.startswith("{") and text.endswith("}"):
        inner = text[1:-1].strip()
        result: dict[str, Any] = {}
        if not inner:
            return result
        for part in _split_inline(inner, number):
            key, separator, value = part.partition(":")
            if not separator:
                raise YamlError(f"line {number}: bad inline map entry '{part}'")
            result[_unquote(key.strip())] = _scalar(value.strip(), number)
        return result
    lowered = text.lower()
    if lowered in ("true", "yes"):
        return True
    if lowered in ("false", "no"):
        return False
    if lowered in ("null", "~"):
        return None
    if text.lstrip("-").isdigit():
        return int(text)
    return _unquote(text)


def _split_inline(text: str, number: int) -> list[str]:
    parts: list[str] = []
    quote = ""
    current = ""
    for char in text:
        if quote:
            current += char
            if char == quote:
                quote = ""
            continue
        if char in "'\"":
            quote = char
            current += char
            continue
        if char == ",":
            parts.append(current)
            current = ""
            continue
        current += char
    if quote:
        raise YamlError(f"line {number}: unterminated quote in inline value")
    parts.append(current)
    return [part.strip() for part in parts if part.strip()]


def _unquote(text: str) -> str:
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "'\"":
        return text[1:-1]
    return text

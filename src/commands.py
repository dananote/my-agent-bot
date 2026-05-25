"""Slack DM 텍스트를 명령(Command)으로 파싱."""
from dataclasses import dataclass
from typing import Literal

CommandKind = Literal["save", "list", "delete", "freeform"]


@dataclass
class Command:
    kind: CommandKind
    payload: str = ""        # save: 메모 내용, delete: id 문자열, list/freeform: ""


SAVE_PREFIXES = ("저장:", "기억해:")
DELETE_PREFIX = "삭제:"
LIST_KEYWORD = "목록"


def parse(text: str) -> Command:
    t = text.strip()

    for p in SAVE_PREFIXES:
        if t.startswith(p):
            return Command(kind="save", payload=t[len(p):].strip())

    if t.startswith(DELETE_PREFIX):
        return Command(kind="delete", payload=t[len(DELETE_PREFIX):].strip())

    if t == LIST_KEYWORD:
        return Command(kind="list")

    return Command(kind="freeform", payload=t)

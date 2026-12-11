"""Shared member lookup with caller-specific HTTP error messages."""
from functools import partial

from fastapi import HTTPException


def new_member(number, name, signal="unknown"):
    colors = ("purple", "blue", "peach", "green")
    return {"id": f"m{number}", "name": name, "color": colors[(number - 1) % len(colors)],
            "manual": None, "notify": "active",
            "devices": [{"id": "pc", "label": "Windows", "signal": signal, "source": "simulation"},
                        {"id": "phone", "label": "Android", "signal": signal, "source": "simulation"}]}


def require_member(state, member_id, *, detail="成员不存在"):
    person = next((m for m in state["members"] if m["id"] == member_id), None)
    if person is None:
        raise HTTPException(400, detail)
    return person


demo_member = partial(require_member, detail="请选择有效的演示成员身份")

"""与 Live2D 身体进程（live2d/body-server.mjs）通信的最小客户端。

这个文件不依赖 AstrBot，任何 Python 项目都可以直接 import：

    from body_client import act, turn
    await act("pose", name="歪头")
    await turn("主人主人[[前倾 眯眼]]，我有句话想跟你说")

约定：
- 身体的 HTTP 接口见 docs/PORTABILITY.md；默认 http://127.0.0.1:17901
- 令牌用环境变量 BODY_TOKEN（身体端 BODY_TOKEN）；两者必须一致
- 动作有两种投递方式：
  1) 立刻演：act() → POST /cmd
  2) 攒着等这句话：queue_act() → 等最终文本出来，由 turn() 一次按字位排期
"""

from __future__ import annotations

import os
import time
from typing import Any

import httpx

BODY_URL = os.environ.get("BODY_URL", "http://127.0.0.1:17901").rstrip("/")
BODY_TOKEN = os.environ.get("BODY_TOKEN", "")
BODY_TIMEOUT = float(os.environ.get("BODY_TIMEOUT", "6"))

_HEADERS = {"Content-Type": "application/json"}
if BODY_TOKEN:
    _HEADERS["Authorization"] = f"Bearer {BODY_TOKEN}"

# 这一轮她做的动作（工具调用），等最终文本出来再一起排期。
# 桌宠只有一个身体，不需要按会话分开；多会话同时用时自己加键。
PENDING: list[dict] = []
PENDING_AT = 0.0
PENDING_TTL = 15.0


def _expire() -> None:
    global PENDING, PENDING_AT
    if PENDING and time.time() - PENDING_AT > PENDING_TTL:
        PENDING = []


async def _get(path: str) -> Any:
    async with httpx.AsyncClient(base_url=BODY_URL, timeout=BODY_TIMEOUT, headers=_HEADERS) as c:
        r = await c.get(path)
        r.raise_for_status()
        ctype = r.headers.get("content-type", "")
        return r.json() if "json" in ctype else r.text


async def _post(path: str, payload: dict) -> Any:
    async with httpx.AsyncClient(base_url=BODY_URL, timeout=BODY_TIMEOUT, headers=_HEADERS) as c:
        r = await c.post(path, json=payload)
        r.raise_for_status()
        return r.json()


async def capabilities() -> dict:
    """身体会告诉你它支持什么：版本、模型、16 个 op、词表规模。"""
    return await _get("/capabilities")


async def prompt_text() -> str:
    """把词表、姿态、程度词拼成一段说明，塞进系统提示。"""
    return await _get("/prompt")


async def build_cmd(op: str, text: str = "", name: str = "", holdMs: int = 0, on: bool = True) -> dict | None:
    """把插件层的 op 翻译成页面认识的 cmd；不需要翻译的 op 返回 None。"""
    op = (op or "").strip()
    if op == "pose":
        return {"type": "pose", "name": name, "holdMs": holdMs}
    if op == "word":
        return {"type": "word", "text": text}
    if op == "face":
        return {"type": "face", "name": name, "holdMs": holdMs}
    if op == "emotion":
        return {"type": "emotion", "name": name}
    if op == "switch":
        return {"type": "switch", "name": name, "on": bool(on)}
    if op == "motion":
        return {"type": "motion", "name": name}
    if op == "modelexpr":
        return {"type": "modelexpr", "name": name}
    if op == "say":
        return {"type": "say", "text": text, "holdMs": holdMs}
    if op == "look":
        return {"type": "look"}
    if op == "scale":
        return {"type": "scale"}
    return None


async def act(op: str, text: str = "", name: str = "", holdMs: int = 0, on: bool = True) -> str:
    """立刻做一个动作。返回一句给她看的结果（她会记住自己做过）。"""
    op = (op or "").strip()
    if op == "status":
        st = await _get("/state")
        hb = st.get("lastHb") or {}
        return (
            f"现在：姿态 {hb.get('pose') or '无'}，表情 {hb.get('expression') or '无'}，"
            f"页面 {st.get('clients', 0)} 个，动作 {hb.get('word') or '无'}"
        )
    if op == "speak":
        # 带标记的整句必须走 /turn，标记不会漏进聊天正文
        out = await turn(text)
        return f"说了 {out.get('sayMs', 0)}ms，动作 {len(out.get('marks') or [])} 处"
    cmd = await build_cmd(op, text=text, name=name, holdMs=holdMs, on=on)
    if cmd is None:
        return f"不认识的 op：{op}（可用：pose/word/face/emotion/switch/motion/modelexpr/say/look/status/speak）"
    out = await _post("/cmd", cmd)
    if cmd["type"] == "word":
        what = text
    elif cmd["type"] == "say":
        what = f"{len(text)} 字"
    else:
        what = name or cmd["type"]
    if not out.get("ok"):
        return f"没做成「{what}」：{out.get('error') or '身体没回话'}"
    return f"做了「{what}」（{out.get('delivered', 0)} 个页面收到）"


def queue_act(op: str, text: str = "", name: str = "", holdMs: int = 0) -> str:
    """把这个动作攒着，等她这句话的最终文本出来再排期（动作就不会在开口前演完）。"""
    global PENDING_AT
    _expire()
    if len(PENDING) >= 4:
        return "这一轮已经排了 4 个动作了，等下一句再说。"
    cmd = {"type": "pose", "name": name, "holdMs": holdMs} if op == "pose" else {"type": "word", "text": text}
    PENDING.append(cmd)
    PENDING_AT = time.time()
    what = text if cmd["type"] == "word" else (name or "动作")
    return f"记下了「{what}」，这句话说出口的时候一起做。"


async def turn(text: str, acts: list[dict] | None = None) -> dict:
    """一句话 + 若干动作 → 身体按字位自己排期。

    - text 里的 [[前倾 眯眼]] 会被剥掉，标记落在那个字上
    - 没有标记的动作全部排在开口那一刻
    """
    global PENDING, PENDING_AT
    _expire()
    payload = {"text": text or "", "acts": list(PENDING) + list(acts or [])}
    PENDING = []
    PENDING_AT = 0.0
    if not payload["text"]:
        return {"ok": True, "clean": "", "sayMs": 0, "marks": [], "scheduled": 0}
    return await _post("/turn", payload)

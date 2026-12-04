"""任何框架都能用的最小接法：把 tool-schema.json 交给模型，收到调用就打身体的 HTTP。

    pip install openai httpx
    BODY_URL=http://127.0.0.1:17901 BODY_TOKEN=... OPENAI_BASE_URL=... OPENAI_API_KEY=... \
        python agent.py "你叫什么"

这里不假设任何 Agent 框架——只要你的框架能：
  1) 把 tools=[schema] 交给模型
  2) 拿到 tool_calls 后自己执行
  3) 把工具结果喂回去
就能用这几行接上身体。
"""

from __future__ import annotations

import json
import os
import pathlib
import sys

import httpx
from openai import OpenAI

BODY_URL = os.environ.get("BODY_URL", "http://127.0.0.1:17901").rstrip("/")
BODY_TOKEN = os.environ.get("BODY_TOKEN", "")
HEADERS = {"Content-Type": "application/json"}
if BODY_TOKEN:
    HEADERS["Authorization"] = f"Bearer {BODY_TOKEN}"

SCHEMA = json.loads((pathlib.Path(__file__).parent / "tool-schema.json").read_text("utf-8"))
HTTP = httpx.Client(base_url=BODY_URL, timeout=8, headers=HEADERS)

# 这一轮攒着的动作（later=true 的那些）
PENDING: list[dict] = []


def say_dur(text: str) -> int:
    """和身体端同一个公式：1.2–12 秒，4 字/秒。"""
    return max(1200, min(12000, 400 + len(text) * 240))


def body_act(op: str, text: str = "", name: str = "", hold_ms: int = 0, later: bool = True) -> str:
    global PENDING
    if op == "status":
        st = HTTP.get("/state").json()
        return f"页面 {st.get('clients', 0)} 个，姿态 {st.get('lastHb', {}).get('pose') or '无'}"
    if later and op in ("pose", "word"):
        if len(PENDING) >= 4:
            return "这一轮排满了，等下一句。"
        cmd = {"type": "pose", "name": name, "holdMs": hold_ms} if op == "pose" else {"type": "word", "text": text}
        PENDING.append(cmd)
        return f"记下了「{text or name}」，说出口时一起做。"
    cmd = {
        "pose": {"type": "pose", "name": name, "holdMs": hold_ms},
        "word": {"type": "word", "text": text},
        "face": {"type": "face", "name": name, "holdMs": hold_ms},
        "switch": {"type": "switch", "name": name, "on": True},
        "motion": {"type": "motion", "name": name},
        "modelexpr": {"type": "modelexpr", "name": name},
        "say": {"type": "say", "text": text, "holdMs": hold_ms},
        "look": {"type": "look"},
    }.get(op)
    if cmd is None:
        return f"不认识的 op：{op}"
    out = HTTP.post("/cmd", json=cmd).json()
    return f"做了「{text or name or op}」（{out.get('delivered', 0)} 个页面收到）"


def send_turn(text: str) -> str:
    """最终文本 + 攒着的动作 → 身体按字位排期；返回剥掉标记的正文。"""
    global PENDING
    acts, PENDING = PENDING, []
    if "[[" not in text and not acts:
        return text
    out = HTTP.post("/turn", json={"text": text, "acts": acts}).json()
    return out.get("clean") or text


def main() -> None:
    prompt = " ".join(sys.argv[1:]) or "你好"
    client = OpenAI(
        api_key=os.environ.get("OPENAI_API_KEY", "placeholder-not-a-real-key"),
        base_url=os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1"),
    )
    system = (
        "你有一具 Live2D 身体，可以用 body_act 让她动。"
        "想掐时间就把动作写进话里：主人主人[[前倾 眯眼]]，我想跟你说件事……[[脸红]]。"
        "方括号只写在最终文本里，会被剥掉并落到那个字上。\n\n"
        + HTTP.get("/prompt").text
    )
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
    for _ in range(4):
        r = client.chat.completions.create(model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
                                           messages=msgs, tools=[SCHEMA], tool_choice="auto")
        m = r.choices[0].message
        msgs.append(m.model_dump(exclude_none=True))
        if not m.tool_calls:
            text = send_turn(m.content or "")
            print("\n她：" + text)
            return
        for call in m.tool_calls:
            args = json.loads(call.function.arguments or "{}")
            out = body_act(**args)
            print(f"[工具] {args} -> {out}")
            msgs.append({"role": "tool", "tool_call_id": call.id, "content": out})


if __name__ == "__main__":
    main()

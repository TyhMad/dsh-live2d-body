"""AstrBot 适配器：把「Live2D 身体」接成 AstrBot 的一组工具 + 两个钩子。

这不是一个完整插件包，只是把 AstrBot 那一侧的胶水写出来：
  · 工具 body_act  → 让她调身体（姿态 / 词表动作 / 表情 / 道具 / 说话）
  · 钩子 on_llm_request      → 把身体的词表说明塞进系统提示
  · 钩子 on_decorating_result → 剥掉 [[标记]]，把这一轮的动作按字位排期

身体的进程要单独起（见仓库 README / docs/PORTABILITY.md）：

    cd live2d && node body-server.mjs        # 默认 http://127.0.0.1:17901

环境变量：
    BODY_URL    身体地址，默认 http://127.0.0.1:17901
    BODY_TOKEN  身体令牌（身体端 BODY_TOKEN），两边必须一致

按你的 AstrBot 版本核对两处（不同版本 API 名可能不同，代码里都做了兜底）：
    1) 工具注册：v4.30+ 用 `from astrbot.api import FunctionTool, ToolExecResult`
       和 `from astrbot.api.agents import AstrAgentContext, ContextWrapper`；
       老版本在 `astrbot.core.agent.tool` 下。
    2) 钩子名：on_llm_request / on_decorating_result，都在 astrbot.api.event.filter。
"""

from __future__ import annotations

from pydantic import Field
from pydantic.dataclasses import dataclass

from astrbot.api import logger

try:  # v4.30+
    from astrbot.api import FunctionTool, ToolExecResult
    from astrbot.api.agents import AstrAgentContext, ContextWrapper
    from astrbot.api.event import filter, AstrMessageEvent
    from astrbot.api.star import Context, Star
except ImportError:  # 更早的 v4
    from astrbot.core.agent.tool import FunctionTool, ToolExecResult
    from astrbot.core.astr_agent_context import AstrAgentContext, ContextWrapper
    from astrbot.api.event import filter, AstrMessageEvent
    from astrbot.api.star import Context, Star

import body_client as body


BODY_ACT_SCHEMA = {
    "type": "object",
    "properties": {
        "op": {
            "type": "string",
            "description": "动作类型：pose 姿态、word 词表动作、face 表情、switch 道具开关、motion 内置动作、look 看自己一眼、status 查身体状态",
            "enum": ["pose", "word", "face", "switch", "motion", "modelexpr", "say", "look", "status"],
        },
        "text": {
            "type": "string",
            "description": "op=word 时的动作词，可以用空格组合（如「微微 低头 摇尾巴」）；op=say 时是要说的话",
        },
        "name": {
            "type": "string",
            "description": "op=pose / face / switch / motion 时的名字（见系统提示里的列表）",
        },
        "holdMs": {
            "type": "number",
            "description": "保持多少毫秒，0 表示用默认",
        },
        "later": {
            "type": "boolean",
            "description": "true = 先攒着，等她这句话说出口的那一刻再做（推荐）；false = 立刻做",
        },
    },
    "required": ["op"],
}


@dataclass
class BodyActTool(FunctionTool[AstrAgentContext]):
    name: str = "body_act"
    description: str = (
        "操控你的 Live2D 身体。可以用姿态、词表动作、表情、道具让自己动起来。"
        "默认 later=true：动作攒到这句话说出口的那一刻一起做，看起来是边说边动。"
    )
    parameters: dict = Field(default_factory=lambda: BODY_ACT_SCHEMA)

    async def call(self, context: ContextWrapper[AstrAgentContext], **kwargs) -> ToolExecResult:
        op = str(kwargs.get("op") or "").strip()
        text = str(kwargs.get("text") or "")
        name = str(kwargs.get("name") or "")
        hold_ms = int(kwargs.get("holdMs") or 0)
        later = kwargs.get("later")
        later = True if later is None else bool(later)
        try:
            if later and op in ("pose", "word"):
                return body.queue_act(op, text=text, name=name, holdMs=hold_ms)
            return await body.act(op, text=text, name=name, holdMs=hold_ms)
        except Exception as e:  # 身体没起 / 没令牌 / 网络断
            logger.warning(f"[live2d-body] body_act 失败：{e}")
            return f"身体没连上（{type(e).__name__}）。先确认 body-server 在跑，令牌一致。"


class Live2DBodyPlugin(Star):
    def __init__(self, context: Context):
        super().__init__(context)
        try:
            self.context.add_llm_tools(BodyActTool())
        except Exception as e:
            logger.error(f"[live2d-body] 注册工具失败：{e}")

    # --- 把词表塞进系统提示 ---
    @filter.on_llm_request()
    async def inject_body_prompt(self, event: AstrMessageEvent, req=None, **kwargs):
        try:
            text = await body.prompt_text()
        except Exception as e:
            logger.debug(f"[live2d-body] 取词表失败：{e}")
            return
        if not text:
            return
        target = req if req is not None else kwargs.get("req")
        if target is None or not hasattr(target, "system_prompt"):
            return
        if "你有一具身体" in (target.system_prompt or ""):
            return  # 别重复注入
        target.system_prompt = (target.system_prompt or "") + "\n\n" + text

    # --- 最终文本：剥标记 + 排动作 ---
    @filter.on_decorating_result()
    async def on_decorating_result(self, event: AstrMessageEvent):
        try:
            result = event.get_result()
        except Exception:
            return
        if result is None:
            return
        raw = getattr(result, "get_plain_text", None)
        try:
            text = raw() if callable(raw) else ""
        except Exception:
            text = ""
        if not text:
            return
        has_marks = "[[" in text and "]]" in text
        if not has_marks and not body.PENDING:
            return
        try:
            out = await body.turn(text)
        except Exception as e:
            logger.warning(f"[live2d-body] 排期失败：{e}")
            # 身体挂了也不能把 [[ ]] 漏到聊天里
            out = {"clean": _strip_marks(text)}
        clean = out.get("clean") or _strip_marks(text)
        if clean != text:
            try:
                result.chain = [result.chain[0].__class__(text=clean)] if result.chain else result.chain
            except Exception:
                try:
                    result.chain = []
                    result.chain.append(_plain(clean))
                except Exception:
                    logger.warning("[live2d-body] 改不了正文，标记可能漏出")
        logger.info(
            f"[live2d-body] 说 {out.get('sayMs', 0)}ms，标记 {len(out.get('marks') or [])} 处，"
            f"动作 {out.get('scheduled', 0)} 个"
        )


def _strip_marks(text: str) -> str:
    out, i = [], 0
    while i < len(text):
        if text.startswith("[[", i):
            j = text.find("]]", i + 2)
            if j != -1:
                i = j + 2
                continue
        out.append(text[i])
        i += 1
    return "".join(out).strip()


def _plain(text: str):
    try:
        import astrbot.api.message_components as Comp

        return Comp.Plain(text=text)
    except Exception:
        return text

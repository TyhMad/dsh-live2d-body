# AstrBot 适配器（约 200 行）

把「Live2D 身体」接进 AstrBot：她在聊天里调一个工具，身体就在浏览器里动；动作会等这句话说出口的那一刻才做，不会提前演完。

> 这只提供 **胶水层**。身体本身要单独跑（`live2d/body-server.mjs`），模型要你自己准备（见 `docs/PORTING.md`）。

## 一、先起身体

```bash
cd live2d
npm install --omit=dev        # 只需要 ws
BODY_PORT=17901 BODY_TOKEN=换成你自己的令牌 LIVE2D_MODEL_DIR=/path/to/model node body-server.mjs
```

浏览器打开 `http://127.0.0.1:17901/?k=你的令牌`，看到角色即成功。
`curl http://127.0.0.1:17901/capabilities` 能返回 `version/model/ops` 就说明身子活着。

## 二、装插件

把本目录整个复制到 AstrBot 的插件目录并改名（名字必须是 `astrbot_plugin_` 开头）：

```bash
cp -r examples/astrbot <AstrBot>/data/plugins/astrbot_plugin_live2d_body
pip install -r <AstrBot>/data/plugins/astrbot_plugin_live2d_body/requirements.txt
```

或者在 WebUI「插件 → 安装」里填本仓库地址，再把子目录挂过去。

设两个环境变量（在 AstrBot 的启动环境里）：

| 变量 | 例子 | 说明 |
|---|---|---|
| `BODY_URL` | `http://127.0.0.1:17901` | 身体地址 |
| `BODY_TOKEN` | 与身体端一致 | 令牌；身体没设令牌就留空 |

重启 AstrBot，日志里看到 `[live2d-body]` 就是挂上了。

## 三、它给她装了什么

**工具 `body_act`**

| 参数 | 说明 |
|---|---|
| `op` | `pose` 姿态 / `word` 词表动作 / `face` 表情 / `switch` 道具 / `motion` 内置动作 / `modelexpr` / `say` / `look` 自拍看自己 / `status` 查状态 |
| `text` | `op=word` 的动作词，空格组合（`微微 低头 摇尾巴`）；`op=say` 是要说的话 |
| `name` | `op=pose/face/switch/motion` 的名字 |
| `holdMs` | 保持毫秒，0=默认 |
| `later` | **默认 true**：攒到这句话说出口再做；false=立刻 |

**钩子**

- `on_llm_request`：把 `GET /prompt` 返回的词表（31 通道 / 75 个词条 / 47 个姿态）拼进系统提示；
- `on_decorating_result`：剥掉正文里的 `[[前倾 眯眼]]` 标记，把这一轮攒的动作按**字位**排期（`POST /turn`），标记永远不会漏到聊天里。

## 四、怎么用（给她看的话）

系统提示里已经有这段，效果是：

```
她：主人主人[[前倾 眯眼]]，我有句话想跟你说，就是……[[脸红]]，我爱你
你看到：主人主人，我有句话想跟你说，就是……，我爱你
她身上：第 4 个字时前倾+眯眼，第 18 个字时脸红（按 4 字/秒估的时长）
```

## 五、你的 AstrBot 版本对不上怎么办

不同版本 API 名变过，代码里做了兜底，但有两个地方值得核一遍：

1. **工具注册**
   - v4.30+：`from astrbot.api import FunctionTool, ToolExecResult` + `from astrbot.api.agents import AstrAgentContext, ContextWrapper`
   - 更早：`from astrbot.core.agent.tool import ...` + `from astrbot.core.astr_agent_context import ...`
   - 注册：`self.context.add_llm_tools(BodyActTool())`（老的 `< v4.5.1` 用 `self.context.provider_manager.llm_tools.func_list.append(...)`）
2. **钩子签名**
   - `on_llm_request(self, event, req)`：`req.system_prompt` 可写
   - `on_decorating_result(self, event)`：`event.get_result()` → 改 `result.chain`

如果某个钩子没被调用，先在 `main.py` 里给它打一行日志，确认名字；身体侧不受影响（工具照用）。

## 六、排障

| 现象 | 原因 |
|---|---|
| 回「身体没连上」 | body-server 没起 / 端口不对 / 令牌不一致 |
| 动作做了但页面没动 | 浏览器没开、或 `?k=` 令牌不对（`/state` 里 `clients:0`） |
| 动作总在说话前演完 | `later` 传了 false；或用的是 `op=say` 之外的直发 |
| 标记漏到聊天里 | `on_decorating_result` 没生效（看日志有没有 `[live2d-body]`） |
| 帧率很低 | 浏览器标签在后台被节流，切前台即恢复 |

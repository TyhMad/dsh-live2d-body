# 接到别的框架上（可移植性说明）

这份文档写给「不想用 DeepSeek Harness，但也想要一个 LLM 驱动的 Live2D 身体」的人。

本项目的身体分两件东西，**必须分开**：

| 东西 | 是什么 | 在哪 |
| --- | --- | --- |
| **身子** | 一个 Node 服务 + 一个网页。负责把参数喂给 Live2D、混合、口型、物理、气泡、触摸 | `live2d/`，`npm start` |
| **遥控器** | 一段跑在你的 agent 框架里的代码。负责把「她说的话 + 她想做的动作」编译成时序，发给身子 | 本项目自带 DSH 插件；别的框架要写薄适配器 |

身子不会自己说话，也不会自己联网收消息：**消息永远归你的框架管**。

---

## 一、先把身子跑起来（三条命令）

```bash
git clone https://github.com/TyhMad/dsh-live2d-body
cd dsh-live2d-body
npm install --omit=dev          # 只装 ws，几秒钟
```

然后准备两样**不会随仓库分发**的东西：

1. **模型**：把你自己的 Cubism 4 模型放进 `live2d/model/`（里面有 `*.model3.json` 即可）；
2. **Cubism Core**：从 Live2D 官网下载 `live2dcubismcore.min.js`，放进 `live2d/vendor/`
   （`scripts/get-vendor.ps1` 会帮你下 PIXI 和 pixi-live2d-display，Core 要自己去官网，因为它的授权不允许再分发）。

启动：

```bash
npm start          # 默认 http://127.0.0.1:17901
```

打开浏览器就是她的身子。第一次没有模型时会白屏，这是正常的——`GET /capabilities` 里 `model.ready` 会是 `false`。

---

## 二、配置：`body.config.json`

把 `body.config.example.json` 复制成 `body.config.json` 再改。**所有字段都可以不写**，不写就用默认值；环境变量优先级更高。

| 字段 | 环境变量 | 默认 | 说明 |
| --- | --- | --- | --- |
| `port` | `BODY_PORT` / `LIVE2D_PORT` | `17901` | 监听端口 |
| `host` | `BODY_HOST` | `127.0.0.1` | 想给别的机器访问就写 `0.0.0.0`（**必须同时设 token**） |
| `token` | `BODY_TOKEN` | 空 | 公网/跨机访问的钥匙，页面用 `?k=` 带 |
| `dataDir` | `BODY_DATA_DIR` | `./data` | 运行时状态（现场、心情、物理、历史）都落这里 |
| `modelDir` | `LIVE2D_MODEL_DIR` | `./live2d/model` | 模型目录 |
| `scenePath` | `BODY_SCENE` | `data/scene.json` | 现场存档：刷新/重连照着它重放 |
| `physPath` | `BODY_PHYS` | `data/phys.json` | 物理设置 |
| `moodPath` | `BODY_MOOD` | `data/heart/mood.json` | 心情账本（不写就是不接；DSH 插件也认这个环境变量） |
| `tts` | `BODY_TTS` | `http://127.0.0.1:17903` | 可选：本机 TTS 服务，没有就不出声 |
| `agent` | `BODY_AGENT` | `http://127.0.0.1:3210` | 可选：DeepSeek Harness 的地址（自拍回传用） |
| `agentConfig` | `BODY_AGENT_CONFIG` | 空 | 可选：从 agent 的配置文件里读 token，留空就不读 |
| `historyFile` | `BODY_HISTORY` | 空 | 可选：对话历史，留空就是关的 |

`data/` 和 `body.config.json` 都在 `.gitignore` 里——**你的状态和钥匙不要进版本库**。

---

## 三、三种拓扑

### A. 单机双窗（最简单）

身子 `:17901`，框架也跑在同一台机器。适配器直接 `POST http://127.0.0.1:17901/turn`。

### B. 云上 agent + 本机身子（推荐）

agent 在云上，身子在你自己的电脑上（Live2D 要 GPU/WebGL，租来的机器跑画面不划算）。

```
云：agent + 适配器 ──SSH 反向隧道──▶ 本机 :17901
浏览器 ───────────────────────────▶ 本机 :17901
```

隧道（在云上执行）：

```bash
ssh -N -R 17901:127.0.0.1:17901 user@your-pc
```

适配器里把身子地址写成 `http://127.0.0.1:17901`（在云上走隧道回头）即可。

### C. 纯公网（最省事、但要钥匙）

```json
{ "host": "0.0.0.0", "port": 17901, "token": "换成你自己的随机串" }
```

页面地址：`http://<你的IP>:17901/?k=<token>`。手机、平板、桌面窗口都能连，`POST /cmd` 也必须带 `?k=`。

> 没有 token 时 `host` 只允许 `127.0.0.1`，这是故意的。

---

## 四、四种框架怎么接

### 1. DeepSeek Harness（本仓库自带）

`plugins/body/` 就是适配器：它注册一个 `body` 工具（16 个 `op`）、挂三个钩子（`before-context` / `after-response` / `after-tool`），把「她调了什么动作」和「她说的话」对齐到同一个时刻再发给身子。

装法见仓库 README 的「安装」。

### 2. AstrBot（Python）

**本仓库已经写好了，直接用：`examples/astrbot/`**（`main.py` + `body_client.py` + `metadata.yaml`）。装法、环境变量、版本差异、排障都在那个目录的 README 里。

它用的还是 AstrBot 自带的三件东西：`FunctionTool`（声明工具）、`@filter.on_llm_request()`（改系统提示词）、`@filter.on_decorating_result()`（拿到最终文本并剥标记）。你要抄的话，结构就是：

```
用户消息 → 模型决定调 body 工具 → 你的适配器收下动作（先不发）
        → 模型输出最终文本 → on_decorating_result 里把「文本 + 动作」POST /turn
```

关键点：**动作不要在工具调用那一刻就发**，否则它一定在她开口之前演完。攒到文本确定再发——这正是 `/turn` 存在的理由。

### 3. 任何 OpenAI tools 框架

**现成的三件在 `examples/http/`**：`tool-schema.json`（直接塞 `tools=[...]`）、`demo.sh`（四个接口一把跑）、`agent.py`（约 120 行完整例子）。

把 `GET /prompt` 的内容塞进系统提示词，然后声明一个工具，参数用 JSON Schema（完整版见 `examples/http/tool-schema.json`）：

```json
{
  "name": "body_act",
  "description": "操控你的 Live2D 身体：姿态、词表动作、表情、道具、说话",
  "parameters": {
    "type": "object",
    "properties": {
      "op": { "type": "string", "enum": ["pose", "word", "face", "switch", "motion", "modelexpr", "say", "look", "status"] },
      "text": { "type": "string" },
      "name": { "type": "string" },
      "holdMs": { "type": "number" },
      "later": { "type": "boolean" }
    },
    "required": ["op"]
  }
}
```

工具执行时**先不要发**，把它塞进本轮队列；等模型这句说完，再一次性：

```bash
curl -X POST http://127.0.0.1:17901/turn \
  -H 'content-type: application/json' \
  -d '{"text":"主人主人[[前倾 眯眼]]，我有句话想跟你说","acts":[{"type":"pose","name":"歪头"}]}'
```

返回：

```json
{
  "ok": true,
  "clean": "主人主人，我有句话想跟你说",
  "sayMs": 3520,
  "marks": [{ "at": 4, "d": 1033, "words": "前倾 眯眼" }],
  "scheduled": 2,
  "delivered": 1
}
```

`clean` 是要发到聊天里的正文（标记已经剥掉），`marks[].d` 是「多少毫秒之后做这个动作」——身子自己会用页面的钟执行，不需要你在云端 `setTimeout`。

### 4. 自研脚本

三行就能动：

```bash
curl -s http://127.0.0.1:17901/capabilities          # 能干什么
curl -s http://127.0.0.1:17901/prompt                # 直接当提示词用
curl -s -X POST http://127.0.0.1:17901/cmd -H 'content-type: application/json' \
     -d '{"type":"pose","name":"前倾","holdMs":2000}'
```

---

## 五、五个必须知道的点

1. **动作落点靠「标记」或「when」**，不靠猜。
   她的话里写 `[[前倾 眯眼]]`，那个位置就是时间戳（`at / 字数 × 时长`），误差在 ±150–250ms；
   写 `when: "说到「没有」"` 也可以。两个都不写，就只能整句开头一起做。
2. **标记只走 `op=speak`（或 `/turn` 的 `text`）**。
   走框架自己的发消息通道时，方括号会被原样发出去——本仓库的插件会在日志里警告，但改不了别的框架的发送路径。
3. **token 必须一致**：页面 `?k=`、`POST /cmd` 的 `?k=`、`BODY_TOKEN` 是同一个值。
4. **后台标签会被浏览器节流**（帧率掉到 1–30），多端时至少留一个前台窗口。
5. **将来接语音**：出声只能有一个端（否则两边同时响），在配置里指定主端。

---

## 六、不随仓库分发的东西（版权）

| 东西 | 为什么不打包 | 你要做什么 |
| --- | --- | --- |
| 角色模型（`.moc3` / 贴图 / `.motion3.json`） | 模型的授权属于模型作者，不是 MIT | 自己放 `live2d/model/` |
| Live2D Cubism Core（`live2dcubismcore.min.js`） | Live2D 的授权不允许再分发 | 官网下载放 `live2d/vendor/` |
| PIXI / pixi-live2d-display | MIT，但体积大 | `scripts/get-vendor.ps1` 自己下 |
| TTS 服务 | 各家都不一样 | 自己接，`BODY_TTS` 指过去 |
| 收发消息 | 各框架都不一样 | 你的框架本来就有 |

MIT 只覆盖本仓库的代码与文档，详见 `THIRD-PARTY.md` 的「许可范围」。

---

## 七、这个仓库和作者自己那套的关系

作者线上跑的那套（私有的 DeepSeek Harness 部署）**代码同源、配置不同**，另外多了一些和私人生活绑定的东西（QQ 消息镜像、心情日记、自拍回传）。本仓库是去掉那些之后的可移植版本：

- 身体渲染、参数分层、词表、姿态、口型、触摸、待机、时间轴编辑器：**完全一样**；
- `plugins/body/`：同一份插件，路径改成默认值 + 配置注入；
- 私有部署里独有的：消息镜像、日记、语音克隆、云上隧道——本仓库不包含，也不打算包含。

如果你从旧版本（0.6.x）升级：`scene.json` / `phys.json` / `mood.json` 的默认位置从仓库根目录挪到了 `data/`，旧文件复制过去即可，格式没变。

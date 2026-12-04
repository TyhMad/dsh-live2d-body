# dsh-live2d-body · 给 AI 一具真的身体

> 一个 DeepSeek Harness（DSH）插件 + 一个本地渲染服务：让聊天机器人拥有一具**可持续、可查询、可自拍**的 Live2D 身体。
>
> 不是「播一段动画」，是**参数级的身子**：509 个 Cubism 参数、31 条语义通道、75 个词条、47 个预置姿态、7 个分层混合优先级，她能摆出词表里没有的姿势，也能回头告诉你「我现在眯着眼、尾巴翘着」。

> 本仓库不含任何角色形象或模型文件；运行起来后画面里就是你自己准备的模型。也不含 Live2D Cubism Core 与 vendor 里的三个渲染库（见 3.5 节，需自行获取）。

**这是一个参考实现，不是产品。** 我把自己那台机器上跑通的东西原样整理出来，方便你照着改、或者直接抄走某一段。

- 不承诺持续维护，不保证适配你手上那套 DSH 版本；issue 我可能看不到，看到了也不一定回。
- 最有参考价值的部分在 `docs/INTERNALS.md`：9 类「参数写了却没反应」的真因（写入时序、物理覆盖、混合优先级、缓存……），比功能列表更值得看。
- 想直接用：`live2d/` + `plugins/body/` 两个目录拷进你的工程即可，README 第 2 节有六步安装。

---

## 它和「Live2D 桌宠」有什么不一样

大部分桌宠是**镜像**：AI 在想事情 → 桌面上的模型播一个「思考」动作。
这一套是**反向的**：身体是一个可以下命令、可以读状态、还会被心情持续影响的**外设**。

| 能力 | 普通桌宠 | 本插件 |
|---|---|---|
| 动作来源 | 固定动作表 / 状态映射 | 词表（75 词）→ 31 条通道 → 509 参数，词组可叠加（「有点委屈地低头 + 摇尾巴」） |
| 表情 | 播一次就回去 | 分层混合：情绪会一直当底色，表情覆盖 25 秒后自己淡回去；心情剧变时表情提前退场 |
| 状态回执 | 无 | 每次动作回一句「做了什么 + 现在什么脸」，她能转述给你 |
| 自我感知 | 无 | `op=look` 自拍当前画布 → 交给能看图的模型描述「我现在长什么样」 |
| 持久化 | 重启就没了 | 服务端 `scene.json` 保存姿态/表情/道具/大小/情绪/词表，刷新、换设备、重启都还原 |
| 多端 | 单机 | 电脑透明置顶窗口 + 手机浏览器 + 网页，同一个她（令牌鉴权、跨端同一份现场） |
| 物理 | 直接改参数（常被物理覆盖） | 波形挂在 Cubism 的 `beforeModelUpdate` 上，尾巴/头发物理照常算 |

一句话：**别的插件让模型看起来像活的，这个插件让模型真的可以被「用」。**

---

## 我们做了什么（亮点）

不说「首创」，只说这套里**真做出来、可以验证**的东西。

**1. 身体是可查询的外设，不是动画播放器**
每次动作回一句话：做了什么 + 现在什么脸 + **为什么没做成**（`pose 挺胸 → 没有这个姿态`、`身体没连上（窗口和网页都没开着）`）。她能把这句转述给人听，也能自己调 `status` 查。账本 `acts.jsonl` 每行带 `ok`，失败原因分 7 类。

**2. 参数是对过账的，不是「感觉像」**
从 `.moc3` 导出 509 个参数的真实 min/max，逐条核对每个表情、每条词目写的值。因此抓到三类「写了等于没写」：`MouthSmile_L/R`（有参数、不画东西）、`BrowInnerUp`（范围 [0,1] 却写 −0.6）、**14 个手臂参数全部是死的**（±1 推一遍，画面零变化）。判别方法写在 `docs/INTERNALS.md`。

**3. 冲突有账可查**
七层优先级（`physio < emotion < expression ≈ pose ≈ gesture < touch < manual`）+ 物理感知的抢占；被拒的写入记 `ownerConflicts` 和 `ParamAngleZ<touch` 这样的 tag。所以「为什么这下手没动」不用猜，能当场问出来。

**4. 动作是她自己挑的**
她的上下文里有词表、有今天动过几次的账本、有「哪些姿态一直没动」的提醒，所以「歪头」「摇尾巴」是她决定后下发的，不是关键词映射。实测 0.41–0.58 次动作/轮。

**5. 自拍 → 自述，最短的自我感知闭环**
`op=look` 截当前画布 → 视觉模型描述 → 存进 `self-seen.json`；之后 6 小时内她的上下文里有「你 N 分钟前看过自己：……（这是你真看过一眼的印象，不是猜的）」。

**6. 待机是有分寸的**
`anims/` 里 12 段循环片段，45–120 秒抽一段、播 4–10 秒；他说话、她开口、她动手，待机立刻让位（18 秒安静窗），不会出现「正说着话还在扭」。

**7. 一台服务，三端同一个她**
电脑透明置顶窗口、网页、手机浏览器连的是同一份现场：`POST /cmd` 广播给所有连着的页面，谁开着谁就在动；`scene.json` 存姿态/表情/道具/大小/情绪，刷新、换设备、重启服务都还原；跨端用 `?k=令牌` 鉴权，本机不需要。

**边界声明**：不做手臂 IK（这副皮没有手臂骨骼）、不做面捕/AI 视频、不附带任何模型或 Live2D 运行时。

---

## 架构

```
QQ / 网页 / 手机
      │  工具调用：动一动身体(op=…)
      ▼
plugins/body/index.js          ← DSH 插件：翻词表、发命令、收回执
      │  HTTP POST /cmd  +  GET /state
      ▼
live2d/body-server.mjs         ← 本地/云端服务：WS 广播、现场持久化、自拍代理、心情面板
      │  WebSocket /ws
      ▼
live2d/body.js  (PIXI + pixi-live2d-display)
      │  beforeModelUpdate 钩子（物理之后、绘制之前）
      ▼
Cubism Core → 509 参数 → 你的模型
```

### 为什么参数要写在 `beforeModelUpdate`

Cubism 每帧的顺序是：

```
动作 → 表情(exp3) → 眨眼 → 视线(FocusController) → 自然动 → 物理 → beforeModelUpdate → core.update()
```

在 `app.ticker` 里写参数是**在 core.update() 之后**，下一帧物理和视线就把你覆盖掉。
所以所有写入都走 `beforeModelUpdate`（见 `live2d/body.js` 的 `frameWrites` / `flushWrites`）。
这一条是这套东西能「说歪头就真歪头」的根本原因。

### 分层混合（这是「同时做几件事」的关键）

```
physio < emotion < expression ≈ pose ≈ gesture < manual < misc
```

- 同一参数上，**高优先级完全压过低优先级**（情绪不会把姿态平均成一半）；
- 同一优先级里，**后下的命令接管这个参数**（她说「微笑」再说「换生气的脸」，嘴不会停在上一句）；
- 不同参数各管各的，所以「歪头 + 生气 + 说话」可以同时成立。

---

## 安装

### 1. 需要什么

- DeepSeek Harness（插件跑在它的插件目录里）
- Node.js 18+
- 一个 Live2D Cubism 4 模型（`.model3.json` + `.moc3` + 贴图；**不附带模型**，版权自负）
- 可选：Electron（要桌面透明窗口才需要）

> **能不能用别的模型？** 能。渲染、物理、眨眼、视线、推近、口型、分层、回执、自拍、多端这些都跟具体模型无关；
> 绑死在这副皮上的是「道具/换装/手部零件 id、exp3 名单、尾巴参数、47 个姿态的具体参数名、词表里的参数名」——
> 换模型要重配这些，外加跑一次 `tools/dump-param-ranges.mjs` 导出新模型的参数范围。
> 完整步骤见 **[docs/PORTING.md](docs/PORTING.md)**。

### 2. 放文件

用 DSH 的话，把仓库里的两块放进你的 DSH 目录：

```
<你的 DSH 目录>/
├── plugins/body/{index.js, plugin.json}      # 从本仓库 plugins/body 复制
└── live2d/{body.js, body-server.mjs, index.html, vocab.json, lexicon.json, desktop/…}
```

**不用 DSH、只想把身子跑起来**：直接 `git clone` 整个仓库、`npm install --omit=dev`，跳过插件那一块就行
（接别的框架的做法见 **[docs/PORTABILITY.md](docs/PORTABILITY.md)**）。

### 3. 指向你的模型

```powershell
$env:LIVE2D_MODEL_DIR = 'D:\models\你的模型目录'
```

模型目录里要有 `*.model3.json`。页面会先问服务端 `GET /model-file`（服务端扫目录里第一个 `*.model3.json`），
也可以用 `LIVE2D_MODEL_FILE=xxx.model3.json` 指定，或直接在地址后加 `?model=xxx.model3.json`。
**不用改源码，也没有写死的模型名。**

### 3.5 准备 vendor 依赖（必做，否则页面是黑的）

页面需要 `live2d/vendor/` 下三个脚本：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/get-vendor.ps1
```

脚本会从 npmmirror 拉 PIXI 与 pixi-live2d-display；**Cubism Core 需要你自己去
[Live2D 官网](https://www.live2d.com/sdk/cubism/) 下载**（专有运行时，本仓库不分发），
放到 `live2d/vendor/live2dcubismcore.min.js`。缺文件时页面左上角会红字提示缺哪个。

### 4. 起服务

```powershell
npm install --omit=dev               # 只装 ws，几秒钟
node live2d/body-server.mjs          # 默认 127.0.0.1:17901
```

打开 <http://127.0.0.1:17901/> 就能看到她自己站着。

想改端口 / 钥匙 / 目录 / 模型位置：把 `body.config.example.json` 复制成 `body.config.json` 再改
（所有字段都可以不写；环境变量优先级更高）。运行时状态会落到 `data/`，这个目录和 `body.config.json` 都不进版本库。

### 5. 桌面窗口（可选）

```powershell
powershell -ExecutionPolicy Bypass -File live2d/launch-desktop.ps1
```

没有 DSH 自带 Electron 的话，先 `$env:ELECTRON_EXE = 'C:\path\to\electron.exe'`。

### 6. 让插件找到身体

`plugins/body/plugin.json` 里的 `settings.baseUrl` 默认 `http://127.0.0.1:17901`；改这里指向你的服务。

---

## 她会用的词（节选）

| 类别 | 词 |
|---|---|
| 头 | 歪头 / 侧头 / 抬头 / 低头 / 点头 / 摇头 / 左看 / 右看 / 缩脖 |
| 眼 | 眯眼 / 闭眼 / 睁大眼 / 瞪眼 / 笑眼 / 看你 |
| 眉 | 抬眉 / 挑眉 / 皱眉 |
| 嘴 | 微笑 / 笑 / 咧嘴 / 撇嘴 / 嘟嘴 / 张嘴 / 吐舌 / 鼓脸 |
| 身体 | 前倾 / 后仰 / 侧身 / 扭腰 / 提肩 / 沉肩 |
| 尾巴 | 摇尾巴 / 甩尾巴 / 尾巴翘 / 尾巴垂 / 尾巴偏 |
| 程度 | 微微 / 有点 / 挺 / 很 / 非常 / 超级 |
| 时长 | 一下 / 两秒 / 一直 / 保持 |

组合：`word=「很 委屈地 低头 缩脖」` → 拆出「很 · 低头 · 缩脖」，各自缩放后叠加。

改词表：`live2d/vocab.json`（纯 JSON，通道 → 参数 + 幅度）。当前是 **31 通道 / 75 词条 / 19 个程度词 / 11 个时长词**。

---

## 插件工具

一个工具 `动一动身体`，`op` 取（共 16 个）：

`status` `look` `say` `voice` `face` `emotion` `word` `motion` `pose` `switch` `modelexpr` `anim` `stopanim` `autonomy` `scale` `speak`

- `face=开心`：整套表情，默认 25 秒后淡回心情脸；`holdMs=-1` 常驻；`face=委屈+生气` / `face=委屈60%+生气40%` 可混色；
- `emotion={v,a,d}`：连续情绪（-1..1），会一直当底色；
- `word=「有点委屈」`：走词表，可叠加；
- `pose=歪头 / 前倾 / 凑近 / 缩起来`：47 个预置姿态（含整身：凑近会真的把镜头推近）；
- `motion=举手`：播模型自带的动作文件（TapBody 组）；
- `switch=钢盆` / `switch=钢盆,on=false`：道具开关；
- `modelexpr=圈圈眼`：模型自带的 exp3 彩蛋动画（黑脸/流泪/爱心眼…）；
- `anim=<名字>` / `stopanim`：播你自己在时间轴编辑器里编的动作；
- `speak=messages=["…"]`：**替她把整句发出去**，顺带处理句中的 `[[动作]]` 标记——标记按字符位置换算成毫秒，剥干净之后才发进聊天。这是唯一能指定「动作落在第几个字」的通道；
- `when=同时 / +0.8s / 说到「X」`：给任意动作指定时刻，不写就跟着这句话走；
- `status`：连没连上、现在什么姿势、能做什么；
- `look`：**自拍** → 交给能看图的模型描述自己。

**没写 `when` 的动作不会当场演**：插件先攒着，等这句话真的发出去那一刻统一下发，和她这一轮的话同时开演（一轮里连发几条时，动作落在最后一条发出去的那一刻，比第一条晚 0.2–0.6 秒）。要精确到「第几个字」就用 `when` 或 `speak` 里的标记。用不用这些是她的自由，代码不强制。

回执都带「做了什么 + 现在什么状态」，所以她能回答「你现在什么表情」。

---

## HTTP API

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/` | 渲染页（`?desktop=1` 隐藏 UI，`?k=<token>` 鉴权） |
| GET | `/capabilities` | **接别的框架第一步**：能不能用、16 个 op、词表/动作数量、模型就绪没有 |
| GET | `/prompt` | **接别的框架第二步**：现成的提示词片段（词表按身体部位分组、程度词、标记写法、一条示例） |
| POST | `/turn` | **接别的框架第三步**：一轮话 + 动作一起提交，`[[ ]]` 按字符位置换算成毫秒，返回 `{clean, sayMs, marks, scheduled, delivered}` |
| POST | `/say` | 只说话（`/turn` 的子集） |
| GET | `/clients` | 谁连着这具身子（IP / UA / 连了多久 / 空闲多久），只对本机开放——多端没反应时先看它 |
| GET | `/state` | `{clients, lastHb, lastState, lastBounds}` —— 排障看这个 |
| POST | `/cmd` | 下命令（同插件 payload） |
| POST | `/hb` | 页面心跳（姿态/帧率/参数） |
| GET | `/selfie` | 抽当前画布成 PNG，返回 `{file, dataUrl}` |
| GET | `/vocab.json` | 词表 |
| GET | `/mood` | 心情面板数据（需要配置心情文件） |
| GET | `/history` | 对话记录（需要配置聊天档案） |
| WS | `/ws` | 页面连接（`?k=<token>`） |

配置写在 `body.config.json`（模板见 `body.config.example.json`），**环境变量优先级更高**：

```
BODY_PORT / LIVE2D_PORT    端口，默认 17901
BODY_HOST / LIVE2D_HOST    监听地址，默认 127.0.0.1
BODY_TOKEN / LIVE2D_TOKEN  访问令牌（对外暴露时必须给）
LIVE2D_MODEL_DIR           模型目录
BODY_DATA_DIR              运行时状态目录，默认 ./data（现场/心情/物理/历史都在这）
BODY_SCENE / BODY_PHYS / BODY_MOOD   单独指定某个状态文件
BODY_TTS / BODY_TTS_TIMEOUT          可选：本机 TTS 服务
BODY_AGENT / BODY_AGENT_CONFIG       可选：DeepSeek Harness 地址与配置
BODY_HISTORY                         可选：聊天档案路径
```

### 接别的框架

身子本身不绑定 DSH：`GET /capabilities` 自报家门，`GET /prompt` 给出提示词，`POST /turn` 负责把动作对齐到话里。

```bash
curl -X POST http://127.0.0.1:17901/turn -H 'content-type: application/json' \
  -d '{"text":"主人主人[[前倾 眯眼]]，我有句话想跟你说","acts":[{"type":"pose","name":"歪头"}]}'
# → {"ok":true,"clean":"主人主人，我有句话想跟你说","sayMs":3520,
#    "marks":[{"at":4,"d":1033,"words":"前倾 眯眼"}],"scheduled":2,"delivered":1}
```

AstrBot、OpenAI tools、自研脚本怎么接，三种网络拓扑（单机 / 云+隧道 / 纯公网）、五个必须知道的坑、不随仓库分发的版权清单：
见 **[docs/PORTABILITY.md](docs/PORTABILITY.md)**。

现成的两份适配器在 `examples/`，复制就能改：

| 目录 | 是什么 |
|---|---|
| [`examples/astrbot/`](examples/astrbot/) | AstrBot 插件：`body_act` 工具 + 两个钩子（改系统提示、剥标记并排期），约 200 行 |
| [`examples/http/`](examples/http/) | 框架无关：`tool-schema.json`（OpenAI tools 格式）、`demo.sh`（四接口一把跑）、`agent.py`（约 120 行完整例子） |


---

## 已知限制

- **模型自带的表情（exp3）是「挂上去」的**：`resetExpression()` 才算摘掉，光把参数写回 0 没用；
- 这套皮的表情几乎全押在嘴上（嘴 29–31%、笑眼 21%、眉毛 5–10%，`ParamAngleZ` 只有 2%），所以「看起来没变」经常是美术限制，不是代码没生效；
- **参数存在不等于会画东西**：`MouthSmile_L/R`、`BrowInnerUp`（范围 [0,1] 却被写成 -0.6）、以及这副皮的 14 个手臂参数（`RArm/LArm/RForearm/…` 全部 ±1 推一遍画面零变化）都属于「有通道、没美术」，`docs/INTERNALS.md` 有完整清单和判别方法；
- 手部姿态只能用模型自带的道具零件（`Movement1` 狗尾草手 / `Movement2` 抚胸手 / `Movement3` 竖食指），**没有手臂骨骼**，做不到「把手放到指定位置」；
- 首帧/冷启动会慢（模型 4~60MB，看素材）；
- Electron 透明窗口在 Windows 上挪动时会被系统改内容区尺寸（460→478px），必须锁尺寸，否则每拖一下闪一次。

---

## 更新记录（2026-11 这一轮）

这版相对最初上传的版本，主要多了这些（细节见 `CHANGELOG.md`）：

- 词表 25 → **31 通道**、60 → **75 词条**；姿态 33 → **47 个**（新增 凑近/退开/缩起来/挺胸/背对你/一激灵/竖耳朵/耷拉耳朵…）；
- 表情 9 套重标定 + **混色**（`face=委屈60%+生气40%`），并修掉三个死通道；
- **说话层**：说话时脸跟着音量起伏（只加不减），空闲时每 4–9 秒一次微表情节拍；
- **待机动作组**：`anims/` 里 13 段循环片段，45–120 秒抽一段、播 4–10 秒，他说话/她开口立刻让位；
- **摸摸**：按包围盒高度分区（头/脸/胸口/腰），按住持续反应、换区保留 3 秒、按部位换脸色，摸胸用 `motion 举手`；
- **工具链**：浏览器试播台、时间轴编辑器（可存自定义动作并覆盖同名姿态）、事件播放器；
- 排障钩子 122 个，`docs/INTERNALS.md` 重写为「9 类参数写了没反应的真因」。

---

## 许可

MIT（代码）。**模型、贴图、音色不在授权范围内**，请自己确认所用模型的分发许可。
本仓库不含任何模型文件。

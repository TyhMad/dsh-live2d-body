# CHANGELOG

本项目从「能动的模型」长到「能被使唤、能自查的身体」，主要节点如下（按时间倒序）。

## v0.8.2 · 2026-12 开箱复现（安装与依赖）

**按文档从零装一遍，把挡路的都修了**

- `install.ps1` 补上三件没搬的东西：`playground.html`、`anims/*.json`（待机组要它）、`package.json` 与 `ws` 依赖；没装 `ws` 时 `body-server` 会直接 `ERR_MODULE_NOT_FOUND`。顺带把 `vendor/` 一起搬过去，缺 `pixi.min.js`/`cubism4.min.js`/`live2dcubismcore.min.js` 时明确提示先跑 `scripts/get-vendor.ps1`。
- `install.ps1` 生成的 `package.json` 现在带 `version`：`/capabilities` 的 `version` 之前永远是空的（`PKG_VERSION` 只认仓库布局）。`body-server.mjs` 改成两种装法都认。
- `scripts/get-vendor.ps1` 修了两处：① 下载地址拼错（`.../pixi.js/-/6.5.10.tgz` → `.../pixi.js/-/pixi.js-6.5.10.tgz`），之前 npmmirror 直接回 `INVALID_PARAM`；② pixi 包内路径是 `dist/browser/pixi.min.js`，不是 `dist/pixi.min.js`。
- 四个 `.ps1` 统一存成 **UTF-8 with BOM**：Windows PowerShell 5.1 读无 BOM 的 UTF-8 会按 GBK 解码，中文注释里的引号被吃，`install.ps1` 直接解析失败（10+ 个 `Missing closing '}'`）。
- 心情文件路径统一到 `data/heart/mood.json`：服务端默认 `data/mood.json`、插件读 `heart/mood.json`，两边对不上，别人装完永远看不到心情。两处都改了，`body.config.example.json` 与 `docs/PORTABILITY.md` 同步。
- 实测：`install.ps1 -DshRoot <临时目录>` 从零装 → 12 段动作、`ws` 装好、插件与渲染就位；起服务后 `/`、`/playground`、`/vendor/*`、`/model-file`、`/anims`、`/capabilities` 全部 200。

## v0.8.1 · 2026-12 适配器示例（`examples/`）

**别人不用从零写胶水了**

- 新增 **`examples/astrbot/`**：AstrBot 插件三件套 —— `body_client.py`（纯 HTTP 客户端，任何 Python 项目可用）、`main.py`（`FunctionTool` 注册 `body_act`；`on_llm_request` 注入词表；`on_decorating_result` 剥 `[[ ]]` 并把这一轮动作 `POST /turn` 排期）、`metadata.yaml` + `requirements.txt`。README 写明 v4.30 前后两套 import 路径、两个钩子签名怎么核、四种排障。
- 新增 **`examples/http/`**：`tool-schema.json`（OpenAI tools 格式，直接 `tools=[...]`）、`demo.sh`（能力 → 词表 → 单动作 → 整句带标记，一把跑完）、`agent.py`（约 120 行：模型出工具调用 → 打身体 → 把 `clean` 当最终回复）。
- `docs/PORTABILITY.md` 的 AstrBot / OpenAI 两节改成直接指向 `examples/`，并给出与代码一致的参数 schema（`op/text/name/holdMs/later`）。
- README「接别的框架」加一张表指向两个示例目录。

## v0.8.0 · 2026-12 可移植性（接别的框架）

**身子不再绑在 DSH 上**

- 新增 `body.config.json`（模板 `body.config.example.json`）：`port` / `host` / `token` / `dataDir` / `modelDir` / `scenePath` / `tts` … 全部可配，环境变量优先。运行时状态（现场、心情、物理、历史、自拍）统一落到 `data/`，与代码分离。
- 删掉写死的私人路径：`findModelDir()` 不再猜 `../<模型包>/…`，改为 `BODY_CONFIG.modelDir` → `live2d/model` → `models/`（含一层子目录）→ `model`；`BODY_AGENT_CONFIG`、`BODY_MOOD`、`BODY_HISTORY` 为空时对应功能直接关闭，不再去读不存在的文件。
- 新增三个「给别的框架用」的接口：`GET /capabilities`（自报家门：16 个 op、词表/动作数量、模型就绪没有）、`GET /prompt`（现成提示词：词表按身体部位分组 + 程度词 + 标记写法）、`POST /turn`（一轮话 + 动作一起提交，`[[动作]]` 按字符位置换算成毫秒排期）。
- 新增 `POST /say`（只说话）和 `GET /clients`（谁连着身子：IP/UA/连了多久，只对本机）——多端没反应时第一眼看这里。
- `POST /cmd` 的分发逻辑抽成 `dispatchCmd()`，`/turn`、`/say` 复用同一套「记现状 + 更新现场 + 广播」，不再复制。
- 新增 `docs/PORTABILITY.md`：三种网络拓扑（单机 / 云+隧道 / 纯公网）、四个框架怎么接（DSH / AstrBot / OpenAI tools / 自研脚本）、五个坑、版权清单。
- `.gitignore` 修好（原来把注释写在规则同一行，等于规则没生效），并补上 `data/`、`body.config.json` 与模型/贴图/动作文件。
- 版本号 0.6.4 → **0.8.0**。

## body v0.8 · 2026-11 大修

**动作**

- 姿态 33 → **47**：新增 凑近/凑过来/退开/往后退/缩起来/塌下去/挺胸/探头/背对你/一激灵/晃脑袋/竖耳朵/耷拉耳朵/抖耳朵；`凑近`/`退开` 会真的推近拉远镜头（`poseZoom`）。
- 修了三个「一直没生效」的老 bug：①`前倾` 写错了轴（`ParamBodyAngleX` 只转胯裙，头几乎不动）→ 改用 `ParamBodyAngleY` + `poseLean`（写 `LeanInput`）；②波形动作的 `wave.ms` 被通道默认 `hold` 压住，340ms 的抖动会抖满 4.2 秒；③`POSES[].holdMs` 从来没被读过。
- 节拍不再固定 110ms：改成 80–150ms 抖动 + 起手反向蓄力，起手时间可测（`probe-beat.mjs`）。

**表情**

- 从 `.moc3` 导出 509 个参数的 min/max 逐条对账，抓出三类「写了等于没写」：`MouthSmile_L/R`（有参数不画东西）、`BrowInnerUp`（范围 [0,1] 却写 −0.6）、14 个手臂参数（±1 推一遍画面零变化）。
- 9 套表情按真实范围重标定；新增**混色**（`face=委屈60%+生气40%`）；新增单眼词条（左眼闭/右眼眯…）。

**说话与待机**

- 新增**说话层**：说话时眼睛/眉毛跟着音量起伏（只加不减，不会压低她的姿态）。
- 新增**空闲微表情**：没人碰时每 4–9 秒一次眨眼/挑眉小拍子。
- 新增**待机动作组**：`anims/` 里 12 段循环片段；**必须安静 3 分钟**（没人跟她说话、她也没开口）才演第一段，之后 2–5 分钟一段、每段 4–9 秒；他说话或她开口立刻让位。
- **气泡、口型、动作统一到同一个时刻**：她的话生成完那一刻就推给页面（不再等 2.5 秒一次的镜像轮询），动作和气泡同起点；气泡时长改成按字数（`1.2s–12s`，约 4 字/秒），连发时排队、最多 3 句不丢句。
- **动作跟她这句话对齐**：不带 `when` 的动作先攒着，等这句话发出去的那一刻统一下发（不再「先演完再开口」）；回执会说「等这句话说出来，会落在话里」。
- **她自己编排的两条通道**：`when=同时/+0.8s/说到「X」`，和 `speak` 里的 `[[动作]]` 标记（按字符位置算毫秒，剥净才发送）。默认不强制，用不用随她。
- 修了一个隐蔽 bug：DSH 的 `chatKey` 有两种写法（会话对象 `private:<号>`、磁盘文件 `private_<号>.json`），插件只认下划线，于是所有私聊动作都被当成「群里来的」跳过，只能等 12 秒兜底——表现就是「话说完了她才动」。
- 又修了一个更深的：`send_message` 的 `messages` 单句时是**字符串**不是数组，旧代码 `Array.isArray` 判空后整条钩子 return，同一个「12 秒兜底」现象。现在认字符串；她若把动作放在说话**之后**调，600ms 内补到那句话上（日志写「补在这句话上」）。

**摸摸**

- 按包围盒高度分区：头 / 脸 / 胸口 / 腰（含大腿根）；alpha 遮罩判命中，点到透明处不算。
- 按住持续反应（每 0.7 秒一拍，越摸越不耐烦），换区保留 3 秒、回到原区刷新保持时间。
- 按部位换脸色（胸口=惊讶 / 腰=害羞 / 尾巴=惊讶）；摸胸口改用模型自带 `motion 举手`（手臂参数是死的，只有这个能把手抬起来）。

**工具**

- 浏览器**试播台**（点一下即下命令、慢放 0.2×）、**时间轴编辑器**（编关键帧存成 `anims/*.json`，同名会覆盖内置姿态）、**事件播放器**（他发来/她说完/手离开 触发指定动作）。
- 122 个 `window.__*` 排障钩子；`docs/INTERNALS.md` 重写为「9 类参数写了没反应的真因」。

## body v0.6.6 · 手感可调 + 少让人看假动作

- 网页顶部新增「手感」抽屉：裙摆 / 头发 / 胸部 / 丝带 / 袖子 / 尾巴 各一根滑条（跟手、拖尾同一个「飘度」），另有「静止」「动作」总幅度；改完立刻生效并存盘，下次打开还在。实测调低后在引擎里读到 `SkirtX1` 组 `delay` 1.00 → 0.418。
- 「扭腰」从静态姿势（推一次就定住）改成慢速摆动 0.55Hz / 5.2 秒，胯腿上身各带相位差；实测两帧裙摆区差异 9.77%。
- 五个动作指令不再「假成功」：`pose` / `switch` / `modelexpr` / `word` / `motion` 传了不存在的名字会直接回一句「没有「X」这个…，能选的：…」，而不是服务端照样回 ok。

## body v0.6.4 · 表情与心情共存

- 表情默认只活 **25 秒**后淡回心情脸；`holdMs=-1` 常驻；心情剧变（|Δv|≥0.45 或 |Δa|≥0.5）时提前退场；
- 撤层时把参数**还回原值**（以前到期后脸停在最后一个表情上）；
- 表情不再进队列（有 TTL 的层会把 face 通道判成「忙」，导致 25 秒内换不了表情）；
- 修 `handle()` 没把 `holdMs` 传下去的问题（`-1` 之前无效）。

## body v0.6.3 · 表情单独一层

- 心情桥每 3 秒推 `v/a/d`，原来和表情写**同一层**，把她刚摆的脸整层洗掉；改为 `expression` 层（优先级 3 > 情绪 2）；
- 插件对「服务端能连、但没有一具身体开着」报失败（`delivered:0`），不再对着空气说「摆好了」。

## body v0.6.2 · 她知道自己脸上是什么

- 状态回执补上**词表动作**与**模型动画（exp3）**两条线（以前只读整套表情 `expr`）；
- 工具调用后立刻刷新自身状态；状态过期不再清空，只标注「N 秒前读的」。

## body v0.6.1 · 自拍

- 页面 `extract.canvas()` → dataUrl → `GET /selfie` 落盘 → 插件 `op=look` 交给视觉模型描述；
- 修 PNG 前缀差异（`data:image/png;charset=utf-8;base64,`）与 PNG 头校验。

## body v0.6.0 · 词表 v2

- `vocab.json`：60 词 / 25 通道 / 程度词 / 时长词，可叠加；
- **参数写入全部搬到 `beforeModelUpdate`**（ticker 写在 `core.update()` 之后，会被物理和视线覆盖）；
- 心跳带 `word` / `sink`。

## 混合与优先级

- 分层：`physio < emotion < expression ≈ pose ≈ gesture < manual < misc`；
- 同优先级内**后下的命令接管**该参数；层撤走时参数回位；
- 修「情绪层的 0 值把姿态平均成一半」（`ParamAngleZ 5` 实际只有 2.7）。

## 视线与眼睛

- 眼珠改在 `beforeModelUpdate` 写（`updateFocus()` 每帧重算，写在 ticker 里等于没写）；
- 空闲抖动 ±0.035、瞟别处 4%，有姿态钉住时不抖；
- 眨眼与表情的眯眼系数合并写，互不覆盖。

## 早期（v0.1–v0.5）

- 气泡字幕、呼吸浮动、眨眼状态机、视线跟随；
- 九套情绪参数、15 个姿态、7 个手势；
- 保持语义（`holdMs` 省略 = 常驻）、通道与队列、场景持久化（`scene.json`）；
- 道具开关与模型自带动画（exp3）区分——摘道具要 `resetExpression()`，不是把参数写 0。

---
更细的「为什么这么做」在 [`docs/INTERNALS.md`](docs/INTERNALS.md)。

# 🧠 赛博大脑 · Cyber Skills

> 当前版本 **v0.0.1**（入库工作流 / 署名追溯 / 远程写入 / 自动归类 / 公网访问）

> 把 WorkBuddy 对话变成你的外置赛博大脑——知识自动沉淀、双链成网、远程访问、AI 增强。

一组 [WorkBuddy](https://www.workbuddy.cn/events/invite?inviteCode=47xdw8xciykn) 技能包。首个核心技能 **赛博大脑（knowledge-vault）** 让你的"对话记忆"不再聊完就散：自动把对话里的核心知识、习惯、技能、资料整理成 Obsidian 双链笔记，经 DeepTutor 实现远程访问与 AI 检索，每条带署名追溯。

## 🚀 注册 WorkBuddy，装上你自己的赛博大脑

本仓库所有 Skill 的运行宿主是 **[WorkBuddy](https://www.workbuddy.cn/events/invite?inviteCode=47xdw8xciykn)**——一个能读写本地文件、跑脚本、连 Docker 服务的 AI 助手。装上它，赛博大脑才能在对话里自动帮你沉淀知识。

**① 点击注册** — 👉 [点此注册 WorkBuddy](https://www.workbuddy.cn/events/invite?inviteCode=47xdw8xciykn)，然后按下方「安装」三步接入 Obsidian + DeepTutor，几分钟跑通你的第一版赛博大脑。

**② 扫码注册** — 手机扫描下方左侧二维码，直达 WorkBuddy 注册页，电脑端登录即用。

**③ 关注抖音「下饭的史」** — 🍉 不干饭，干历史！历史边角料挖掘机。主要展示创作内容，想看赛博大脑产出的作品就扫码关注，或在抖音搜索「下饭的史」。

| 扫码注册 WorkBuddy | 关注抖音「下饭的史」 |
|:---:|:---:|
| <img src="docs/qr-workbuddy.png" width="200" alt="WorkBuddy 注册二维码"> | <img src="docs/qr-douyin.png" width="200" alt="抖音「下饭的史」主页二维码"> |
| 手机扫码 → 直达注册页 | 手机扫码 → 打开抖音主页 |

手机上也可以复制此条消息，打开抖音搜索，查看 TA 的更多作品：`https://v.douyin.com/0hPAQCdk9uk/`

## 赛博大脑能做什么

- **自动沉淀** — 对话中识别有价值的内容，确认后整理入库，不用手动记
- **双链成网** — 笔记用 `[[双链]]` 互连，治"内容孤立、连不成体系"
- **远程访问** — 局域网/公网随时访问，任何设备开浏览器就能用
- **AI 增强** — DeepTutor 就地读 vault，问答/辅导/出题基于你的真实笔记
- **署名追溯** — 每条记 `author`，修订留 `contributors`，回溯"谁加的、谁改过、从哪来"

## 核心组件

**[Obsidian](https://obsidian.md)** — 本地优先的笔记工具。笔记是纯 `.md` 文件存本地，用 `[[双链]]` 互链，自动生成反向链接与关系图谱，数据完全自有。赛博大脑用它做**存储与体系层**。

**[DeepTutor](https://github.com/HKUDS/DeepTutor)** — 港大开源的 AI 辅导系统。把 Obsidian vault 挂为 `obsidian` 类型知识库后，**免索引、免 embedding**，直接就地读写笔记，提供 Web 远程访问 + AI 问答/辅导/出题。赛博大脑用它做**远程访问与 AI 检索层**。

## 架构

```mermaid
flowchart LR
    A[WorkBuddy 对话] -->|抽取/确认/去重| B[赛博大脑 skill]
    B --> C[Obsidian vault<br/>存储 + 双链]
    B --> D[DeepTutor<br/>远程访问 + AI 检索]
    C <-->|就地读写 免索引| D
    D --> E[局域网 / 公网<br/>任意设备]
```

三层分工：

| 层 | 组件 | 职责 |
|----|------|------|
| 存储层 | Obsidian vault | 本地 `.md` 文件，`[[双链]]` 互连，治内容孤立 |
| 访问层 | DeepTutor | vault 挂为 `obsidian` 类型 KB，**免索引免 embedding** 就地读写，提供 Web + AI |
| 桥梁层 | 赛博大脑 skill | 对话里执行 6 步入库工作流 |

> 精髓：DeepTutor 的 `obsidian` 类型知识库是"指针型"——不建向量索引、不需要 embedding，直接就地读写 vault 文件。笔记永远留在 Obsidian，AI 只是读它。

## 知识图谱（成果展示）

真实 vault 用 Obsidian Graph 渲染：自动归类后 7 个 MOC（绿点）作为主题中心，辐射 50+ 篇笔记（8 主题：数字人/视频生成/金融/技术/文化/工具/运营/日志），`[[双链]]` 自动汇成知识网络。

![Knowledge Graph](docs/knowledge-graph.png)

> 归类前根目录 40 篇散乱笔记 → 一条 `kb_ops organize --apply` 全部归档、分类、补双链、补 MOC。

## Skills 一览

| 技能 | 定位 | 状态 |
|------|------|------|
| [赛博大脑 (knowledge-vault)](./skills/knowledge-vault) | 对话↔Obsidian vault↔DeepTutor，6步入库 + 署名追溯 | ✅ 可用 |
| [投资研究 (investment-research)](./skills/investment-research) | 巴菲特/芒格/段永平/李录四大师投研，强制结论 + 反偏见 + 金融严谨性 | ✅ 可用 |
| [语音合成 (omnivoice-tts)](./skills/omnivoice-tts) | 本地 TTS + 音色克隆（docker :7842），SRT 时间轴批量解说轨，配音产线 | ✅ 可用 |
| [口播二创 (oral-copy-rewrite)](./skills/oral-copy-rewrite) | 短视频口播文案二次创作加工：查重→体检（钩子8点/数字核实/AI味）→分级加工（A校对/B优化/C复刻）→交付+入库 | ✅ 可用 |
| [书籍蒸馏 (book-distill)](./skills/book-distill) | 一本书→系列视频文案产线：章节预处理→三层蒸馏（锚点/金句/案例）→系列规划→逐期成稿→三轮审计（锚点回书脚本核验）；与口播二创结合使用 | ✅ 可用（纪实类，叙事/方法论占位） |

> 新技能会持续加到 `skills/` 下，star 一下不错过。

## 前置条件

1. [WorkBuddy](https://www.workbuddy.cn/events/invite?inviteCode=47xdw8xciykn) 桌面端（[点此注册](https://www.workbuddy.cn/events/invite?inviteCode=47xdw8xciykn)）
2. [Obsidian](https://obsidian.md) + 一个 vault
3. [DeepTutor](https://github.com/HKUDS/DeepTutor)（Docker 部署），并把 vault 挂接为 `obsidian` 类型知识库

## 安装

```bash
git clone https://github.com/zhang0135789/cyber-skills.git
```

把赛博大脑拷贝到 WorkBuddy 用户级 skill 目录：

```bash
# Windows (PowerShell)
Copy-Item -Recurse cyber-skills/skills/knowledge-vault "$HOME/.workbuddy/skills/knowledge-vault"

# macOS / Linux
cp -r cyber-skills/skills/knowledge-vault ~/.workbuddy/skills/knowledge-vault
```

> 用户级 `~/.workbuddy/skills/<技能名>/` 全项目通用；项目级 `<项目>/.workbuddy/skills/<技能名>/` 仅团队共享。

### 升级（拉最新版）

一键升级脚本（仓库根目录 `update-skill.ps1` / `update-skill.sh`）：

```powershell
# Windows（一条命令，远程拉取并覆盖安装）
irm https://raw.githubusercontent.com/zhang0135789/cyber-skills/main/update-skill.ps1 | iex
```

```bash
# macOS / Linux
curl -sL https://raw.githubusercontent.com/zhang0135789/cyber-skills/main/update-skill.sh | bash
```

或手动：`git pull` 后把 `skills/knowledge-vault/` 覆盖到 `~/.workbuddy/skills/knowledge-vault/`，重开会话生效。

可选环境变量（均有默认值）：

| 变量 | 默认 | 说明 |
|------|------|------|
| `KB_VAULT` | `D:\work\obsidian\贾维斯` | vault 路径 |
| `DEEPTUTOR_URL` | `http://127.0.0.1:3782` | DeepTutor 本地地址 |
| `DEEPTUTOR_LAN_URL` | `http://192.168.0.4:3782` | DeepTutor 局域网地址 |
| `KB_AUTHOR` | `用户` | 默认署名 |
| `KB_PUBLIC_URL` | （未配置） | 公网地址（部署 Cloudflare Tunnel 后设） |

## 用法

对话里说 **「存入知识库」「入库」「查知识库」「升级知识库」**，或 AI 识别到值得沉淀的内容会主动提议。触发后按 6 步走：

```
识别 → 确认 → 去重 → 整理 → 写入/升级 → 反馈
```

CLI 工具 `scripts/kb_ops.py`（纯标准库，无需依赖）：

```bash
python scripts/kb_ops.py list                      # 列出所有笔记
python scripts/kb_ops.py search "<关键词>"          # 全文搜索
python scripts/kb_ops.py add "<标题>" --tags a,b    # 新建（带署名）
python scripts/kb_ops.py update "<笔记名>" --by AI  # 修订（追加修订者）
python scripts/kb_ops.py backlinks "<笔记名>"       # 反向链接
python scripts/kb_ops.py link "<源>" "<目标>"       # 补双链
python scripts/kb_ops.py dedup "<关键词>"           # 找重复
python scripts/kb_ops.py remote                     # DeepTutor 健康检查
```

## 远程访问

| 入口 | 认证 | 范围 |
|------|------|------|
| `http://127.0.0.1:3782` | 无 | 本机 |
| `http://<局域网IP>:3782` | 无 | 局域网 |
| `https://<你的域名>` | Cloudflare Access 邮箱白名单 | 公网（可选，见 references/public-access.md） |

## 目录约定

```
cyber-skills/
├── README.md                 # 本文件（技能索引）
├── LICENSE
└── skills/
    ├── knowledge-vault/      # 赛博大脑
    │   ├── SKILL.md          # 技能入口（6步工作流 + 入库准则 + 署名追溯）
    │   ├── scripts/          # kb_ops.py + 公网部署脚本
    │   └── references/       # 笔记模板 + 公网访问指南
    └── book-distill/         # 书籍蒸馏
        ├── SKILL.md          # 技能入口（五阶段产线 + 与口播二创的结合接口）
        ├── scripts/          # verify_anchors.py 锚点回书核验 + extract_golden_lines.py 金句摘录
        ├── references/       # 蒸馏规则 / 三轮审计SOP / 输出模板 / 账号参数包
        └── examples/         # 《以日为鉴》全产线案例
```

新增技能时在 `skills/` 下建同名子目录，并更新本 README 的表格。

## License

MIT — 自由使用、修改、分发。搭好了欢迎来 PR 交流。

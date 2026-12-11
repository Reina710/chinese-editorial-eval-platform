<h1 align="center"><img src="docs/assets/cover.png" width="100%" alt="中文稿件审校评测平台 · 墨线编辑部"></h1>

<p align="center">
  <a href="https://github.com/Reina710/chinese-editorial-eval-platform/actions/workflows/verify.yml"><img alt="SQLite 与 PostgreSQL 持续验证" src="https://github.com/Reina710/chinese-editorial-eval-platform/actions/workflows/verify.yml/badge.svg?branch=main"></a>
  <img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-305f51?style=flat-square">
  <img alt="API 框架 FastAPI" src="https://img.shields.io/badge/API-FastAPI-236a58?style=flat-square">
  <img alt="本机离线回放" src="https://img.shields.io/badge/demo-offline-f2dfba?style=flat-square">
</p>

<p align="center">
  <a href="#walkthrough">🎬 看演示</a>　·　
  <a href="#start">▶ 本机运行</a>　·　
  <a href="#backend">⚙ 后端设计</a>　·　
  <a href="#evaluation">📊 模型评测</a>　·　
  <a href="#credits">✒ 项目来源</a>
</p>

**墨线编辑部**把公众号成稿从对话送到审稿台。文案、合规和校对意见汇到同一篇原文，编辑逐条决定怎样改，随后导出终稿。每条决定都能回查到对应稿件与建议。

本仓提供可运行的 FastAPI 演示、团队工作台截图和可复算的评测数据。演示使用一篇公开虚构稿与验收时留存的校对结果，本机即可完成全流程，无需显卡或 API 密钥。

<a id="walkthrough"></a>
## 🎬 跟一篇稿走完全程

《巷口书房的交换日》里有两个错字，还有一个容易误判的“第一批”。在下面这段 **40 秒浏览器录屏**里，同一条对话消息送审两次，后台返回同一条审稿记录。编辑采纳两处改字，导出 TXT 后逐字核对终稿。

![公开回放实录：发起和重复送审、查看三个岗位意见、逐条采纳校对建议、导出终稿](docs/assets/walkthrough.gif)

[下载可暂停的 MP4](docs/assets/walkthrough.mp4?raw=true) · [查看原稿、建议和预期终稿](examples/book-exchange.json)

| 岗位 | 看到什么 | 这篇稿怎么处理 |
| --- | --- | --- |
| 🖋️ **小文 · 文案** | 标题、段落长度、重复段落 | 标题完整，段落检查通过 |
| 🛡️ **小审 · 合规** | 风险用语及其原文位置 | “第一批”表示到书批次，编辑保留原文 |
| 🔎 **小校 · 校对** | 原字、建议改法及支持它的模型意见 | “以经”改为“已经”，“在次”改为“再次” |

<details>
<summary><strong>展开团队版工作台实拍 · 三个岗位怎样在同一篇原稿上给意见</strong></summary>

下图来自团队工作台的虚构商品稿验收。“顶级”进入合规复核，校对建议单独标在原文上。右侧的运营终审会随编辑决定更新。

![团队版工作台，包含文案、合规、校对三张意见卡、原稿批注和运营终审区](docs/assets/team-workbench.png)

</details>

<a id="start"></a>
## ▶ 在本机打开审稿台

准备 Python 3.12，克隆后在仓库根目录运行。默认数据库为 SQLite。下方第一条演示命令使用独立的临时库，每次都能从一篇新稿开始。

```sh
git clone https://github.com/Reina710/chinese-editorial-eval-platform.git
cd chinese-editorial-eval-platform
python -m venv .venv
```

<details open>
<summary><strong>Windows · PowerShell</strong></summary>

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe demo.py
.\.venv\Scripts\python.exe -m uvicorn moxian.app:app --host 127.0.0.1 --port 8000
```

</details>

<details>
<summary><strong>macOS / Linux</strong></summary>

```sh
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python demo.py
./.venv/bin/python -m uvicorn moxian.app:app --host 127.0.0.1 --port 8000
```

</details>

服务启动后，打开 **[本机审稿台](http://127.0.0.1:8000/)** 或 **[交互式 API 文档](http://127.0.0.1:8000/docs)**。点击“将这条消息送审”，再点“重复送审”观察记录编号。采纳、保留原文或手改后即可下载终稿。在同一台机器重新打开网站，可以继续查看此前的决定。

<a id="backend"></a>
## ⚙ 一条审稿记录怎样贯穿前后端

```mermaid
flowchart LR
    A["对话中的成稿"] --> B["送审接口"]
    B --> C[("稿件与审稿记录")]
    C --> D["文案 · 格式"]
    C --> E["合规 · 风险"]
    C --> F["校对 · 改字"]
    D --> G["编辑逐条终审"]
    E --> G
    F --> G
    G --> H["导出终稿"]
    H --> I["首次导出快照"]
    I -.反馈复核.-> J["评测用例"]
```

| 工程问题 | 团队平台的处理 | 本仓可以验证 |
| --- | --- | --- |
| 用户重复点击送审 | 将用户、账号、消息来源和稿件内容纳入幂等键，数据库提交后派发异步校对 | 同一条消息并发提交八次，只建一条记录 |
| 两个标签页同时改稿 | 保存时在数据库行锁内再次核对版本号 | 演示用带版本条件的原子更新，同版本并发保存仅一笔成功，另一笔收到 HTTP 409 |
| 原文和导出位置不一致 | 后端按 Unicode 码点定位，前端换算浏览器位置，保留原换行 | 回放按码点逆序应用编辑，含 emoji、空行和删除的回归用例可运行 |
| 导出后又修改了建议 | 各档反馈按首次成功导出时的快照计数 | 后续仍可手改和导出，首份快照保留当时的版本、决定和文本 |

公开回放聚焦单个虚构账号。团队版接入 React、FastAPI、SQLModel、PostgreSQL、DeepSeek API 和本地校对服务。回放从样稿读取固定建议，送审、版本检查、保存和导出均在真实数据库中执行。[演示接口实现](moxian/app.py) · [端到端回归用例](tests/test_workflow.py)

<details>
<summary><strong>接口速查与数据库测试</strong></summary>

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| POST | `/api/submissions` | 首次建单返回 201，重复送审返回 200 和相同记录 ID |
| GET | `/api/reviews/{id}` | 读取原稿、岗位意见、版本与决定 |
| PATCH | `/api/reviews/{id}/decisions/{edit_id}` | 带 `expected_version` 提交采纳、拒绝或手改 |
| POST | `/api/reviews/{id}/export` | 生成当前版本终稿，同时返回首次导出快照 |

在已激活的虚拟环境中执行以下命令。默认测试使用临时 SQLite 文件。安装测试依赖后，可将 `MOXIAN_TEST_DATABASE_URL` 指向自己的专用 PostgreSQL 测试库（SQLAlchemy 驱动 `postgresql+psycopg`）。工作台连接使用独立的 `MOXIAN_DATABASE_URL`。

```sh
python -m pip install -r requirements-test.txt
python -m pytest -q
python evaluation/score.py --check
```

[查看 SQLite / PostgreSQL 的 GitHub Actions 运行记录](https://github.com/Reina710/chinese-editorial-eval-platform/actions/workflows/verify.yml)

</details>

<a id="evaluation"></a>
## 📊 模型效果与产品选择

初版 Qwen2.5-1.5B-Instruct 校对适配器由团队在 RTX 5090 上训练和评测。随后使用 GTX 1660 Ti（6 GB）和 **31,961 条样本**继续 LoRA 微调，将本地模型封装为带鉴权的推理服务。以下三项分别回答训练是否有用、哪些建议值得先看、编辑能否放心批量采纳。

| 问题 | 样本与实测结果 | 产品选择 |
| --- | --- | --- |
| 续训改善了什么？ | 在 CSCD-NS 同一批 **5,000 句**上，精确命中的编辑从 **218 处增至 748 处** | 保留续训版作为本地校对器 |
| 哪些建议适合排在前面？ | 在两模型都有输出的 **4,607 句**上，剔除纯标点和空白改动，DeepSeek 全部建议命中 **1,540/3,441（44.8%）**，两者共同建议命中 **627/725（86.5%）** | 把一致意见用于排序。若只看共同建议，会丢掉 913 处正确修改 |
| 三路校对意见一致，可以自动采纳吗？ | 在独立的 **80 篇新闻注错稿**上，三路共同提出 78 条建议，其中 **43 条（55.1%）** 精确还原了预设答案 | 演示版将全部建议展开，由编辑逐条终审 |

**其余 35 条改了什么？** 逐条回看原稿，15 条修好了底稿自带的问题（如「全力以赳 → 全力以赴」），1 条在注错位置给出了另一种合理改法。另有 18 条属于可选写法，1 条只改了一半。此次事后复核中，未发现明确引入新错误的建议。[35 条原文、改法和判断依据](evaluation/heldout-35-review.md)

这里的“三路校对意见”指 **DeepSeek 编辑列表、DeepSeek 整句校对、本地模型**。它们共同服务于“小校”这个岗位。项目还实现了各档采纳率和首次打开至导出的耗时记录，真人编辑试点待安排。[完整口径、分母与置信区间](evaluation/README.md) · [机器可读计数](evaluation/counts.json)

<a id="credits"></a>
## ✒ 项目来源与分工

墨线编辑部由团队参考开源 Agent 评测项目搭建。Reina710 参与初版适配器训练与评测，负责对话送审和终审反馈后端、小显存续训与本地推理适配，以及校对建议的排序验证。此仓的可运行示例为展示上述接口行为单独编写，工作台截图取自团队本机验收。[参考项目 JavaLyHn/eval-platform](https://github.com/JavaLyHn/eval-platform) · [Qwen 基础模型](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct)

# pdfmend

[![tests](https://github.com/epoches/pdfmend/actions/workflows/tests.yml/badge.svg)](https://github.com/epoches/pdfmend/actions/workflows/tests.yml)

把 PDF / DOCX / PPTX / XLSX 转成 **Markdown** 和 **Excel**，并且**告诉你哪里可能错了**。

中文优先、纯本地运行、不传文件到任何服务器。

```
$ pdfmend 利润表.pdf
利润表.pdf
  [####################] 98/100  可直接使用
  - table p1t1 p1           8x6  conf 0.97
  · 未发现明显问题
  -> 利润表.md, 利润表.xlsx, 利润表.report.html
```

---

## 它和别的转换器差在哪

不是“转得更准”这种空话，是两件具体的事：

1. **表格不塌。** PDF 里的表格走表格通道（进 Markdown 表格 / 进 Excel 的 sheet），不会被拍平成一段文字，也不会多出一堆空列把数据挤歪。
2. **错了会说。** 每张表有置信度，扫描页、乱码页、疑似合并单元格会被标出来，而不是静默返回一个看起来很正常、实际对不上账的文件。

同一份中文利润表（两级表头、6 列、6 行数据）：

| | pdfmend | markitdown 0.1.9 |
|---|---|---|
| 表格列数 | **6** | 9（多出 3 个空列，首列数据整体右移一格） |
| 两级表头 | 合并成 `本期发生额 / 借方` | 拆成两行数据行 |
| 扫描件 | 明确报「第 1 页没有文本层，不做 OCR」 | 输出空字符串，不解释 |
| 结果可信度 | 质量分 98/100 + 每表置信度 | 无 |

复现：`python examples/make_demo.py && python examples/benchmark_vs_markitdown.py`

markitdown 是个好工具，我们在它上面省了很多时间。但它面向的是“尽量转成文本”，`pdfmend` 面向的是“转完你敢直接拿去对账吗”。

---

## 支持作者 · Support the project

![微信赞赏码](docs/assets/donation.png)

pdfmend 是**免费、无功能限制**的（MIT 许可，源码全在仓库里）。如果它帮你省下了一个下午，可以扫上面的**微信赞赏码**请作者喝杯咖啡 —— 这是自愿的，不赞赏也不影响任何功能。

**反馈**：用着不对、转坏了、想要什么功能，发邮件到 **epoches@sohu.com**。程序里左侧栏有「反馈」按钮、「关于」窗口里可以直接点邮箱或按「写邮件反馈」，都会打开你的邮件客户端并预填主题。转坏的文件最好一起附上（请先确认里面没有不该外发的信息）。

**注册码**（可选，支持作者可换取一个长期注册码）：两步。

1. **申请**：在「关于 → 注册…」里填 **注册名、邮箱、赞助码/交易单号**，点「提交申请」。请求会带上本机机器码，发到 `https://jyang.top/api/regrequest.php`。
2. **注册**：作者审核后生成注册码并发到你的邮箱。收到后在同一窗口填 **注册名 + 注册码**，点「验证并注册」（也可用命令行）：

```bash
pdfmend request-code --user 你的注册名 --email you@example.com --txn 4200001234
pdfmend register --user 你的注册名 --code 20261117-XXXXXXXX
pdfmend license            # 查看注册状态与本机机器码
```

注册码由「注册名 + 签发日期 + 本机机器码」算出，所以拿到码之后**本机离线就能验算**（内网、断网都能用）；联网时还会向 `https://jyang.top/api/regfileconverter.php?id=…&code=…` 复核一次（`admin`/`admin` 是公开测试对）。**未注册的副本每转换 5 个文件会提醒一次打赏码，注册后不再提醒**；转换记录只写在本机 `tmp/conversions.jsonl`，不会上传。

说清楚这套东西的性质：它是「提醒 + 致谢」，不是 DRM。源码是 MIT，**对懂开发的人来说本来就没有任何限制** —— 改两行、或者干脆自己写个校验，都能绕过去；这点没必要藏着，就写在 README 里。软件界面不宣传它，因为普通用户不需要知道，也不该被这种话术打扰。它挡的是「随手把 exe 拷给全公司」，不是有意的破解者。所有功能对未注册用户同样开放。

<details>
<summary>English</summary>

pdfmend is free software with no feature limits (MIT, full source in this repo). If it saved you an afternoon, you can scan the WeChat QR code above and buy the author a coffee — entirely optional, nothing is locked behind it.

**Registration codes** (optional, a thank-you for supporters): two steps.

1. **Request** — in **About → Register…**, enter a *name*, your *email* and the *donation/order number*, then press "Submit request". The request carries this machine's code and goes to `https://jyang.top/api/regrequest.php`.
2. **Register** — once approved, the code is emailed to you. Enter *name + code* in the same dialog (or use the CLI):

```bash
pdfmend request-code --user NAME --email you@example.com --txn 4200001234
pdfmend register --user NAME --code 20261117-XXXXXXXX
```

The code is a keyed hash of `name + issue date + machine code`, so it verifies offline on that machine (works on intranets with no internet); when online the app also re-checks it against `https://jyang.top/api/regfileconverter.php?id=…&code=…`. Unregistered copies see the donation card once every five conversions; registered copies never do. Conversion history stays on your machine in `tmp/conversions.jsonl` — it is never uploaded. Licenses are per machine: a new computer needs a new code, which is why the request includes the machine code.

</details>


---

## 非标 PDF 才是重点（v0.2）

大模型能把版面规整的 PDF 转得不错，所以通用转换不是这个仓库的战场。真正没人愿意干、也最容易出错的是**版面不规整的 PDF**：没有表格线的表、双栏排版、每页重复的页眉页脚、一张表被切到下一页。

v0.2 的做法是绕开 PDF 自带的文字流，直接按字符坐标重建版面（`src/pdfmend/layout.py`）：

| 你遇到的情况 | pdfmend 现在怎么做 |
|---|---|
| 表格只有空格、没有框线（常见于扫描后 OCR 过的报表） | 按每列的 x 坐标聚类还原列 → 6 行 4 列，数字原样进 Excel |
| 正文是双栏/多栏，复制出来两句夹在一起 | 找到栏间空档，按栏读完再读下一栏 |
| 每页顶部/底部有公司名和页码，被当成正文混进表格 | 只删“跨 ≥60% 页面重复且贴页边”的行，正文一个字不动 |
| 一张表被分到两页，表头重复一遍 | 识别重复表头，合并成一张表，标 `continued`，`page_end` 记结束页 |

复现：`python examples/make_messy.py`，四个样例各对应上面一行；`pytest tests/test_layout.py` 是同一组的断言。

这里没有“大模型猜”，全是几何和统计，所以**本地、可解释、可测**。代价是规则有边界：竖排文字、印章盖字、手写批注仍然处理不了 —— 这类会走“报出来”而不是“猜一个”。

实测一份 67 页、14 张表的 HTML 导出研报（表格无框线、单元格大量换行）：转出 14 张表，总分 84 → **需抽查**，并点名“7 张表有大量空白格（单元格换行或纵向合并被拆开）”。它不会假装这份文件是干净的 —— 这正是这个工具存在的理由。

---

## 扫描件与 AI（v0.3–v0.4，都是可选的）

默认安装依然纯本地、零网络。下面两块要显式开启，不装也能正常转文字版 PDF。

### 扫描件：OpenCV 预处理 + PaddleOCR

```bash
pip install "pdfmend[ocr]"
pdfmend 扫描件.pdf --ocr auto      # 只对没有文本层的页做 OCR（默认）
pdfmend 扫描件.pdf --ocr always    # 扫描页必须识别，失败就报错退出
```

流程：200dpi 渲染 → 去噪（non-local means）→ 纠偏（投影法找 ±10° 内的倾斜）→ CLAHE 增强 → PaddleOCR（中文/英文/手写）。识别出的行按坐标合成段落、按阅读顺序插入原文位置，报告里会写「第 N 页由 OCR 识别（扫描/手写），数字与专有名词请核对」。

没装 `pdfmend[ocr]` 时 `--ocr auto` 不报错，只是继续老实说「该页没有文本层」——不会假装识别过。

边界：OCR 只产出文字行，**不重建表格结构**。同一基线上的单元格会用 `|` 连起来（`月份 | 收入 | 成本`），保留列顺序，但它不是表格：没有列校验、没有 bbox、没有置信度，数字请自己核。要表格请先拿到有文本层的原件；扫描件的表格适合配 `pdfmend fields` 按字段抽，而不是整表还原。`examples/make_scan.py` 会生成一张 200dpi、倾斜 1.8°、带噪点的合成扫描件，可用来对比识别结果（本机实测 7 行全对、质量分 80「需抽查」）。

Windows 上 **paddlepaddle 3.3.x 的 oneDNN 会直接 abort**（`ConvertPirAttribute2RuntimeAttribute not support`），所以依赖里钉了 `paddlepaddle>=3.0,<3.3`；检测到 3.3 时 pdfmend 自动关掉 MKLDNN 保命（慢约 3 倍），想手动控制用 `PDFMEND_OCR_MKLDNN=0/1`。

速度：本机（32 核 CPU、无 GPU）200dpi A4 页面，首张约 25–30 秒（含加载模型），之后每页约 15 秒；同一进程里多页只付一次模型加载。`--ocr auto` 只对「整页是图片」的页动手，所以普通文字 PDF 不会被拖慢。

### 复杂字段：`pdfmend fields`（DeepSeek / Qwen3-VL）

```bash
export DEEPSEEK_API_KEY=sk-...          # 只放环境变量
pdfmend fields 合同.pdf --schema examples/schema.example.json
pdfmend fields 合同.pdf --schema s.json --dry-run        # 只打印将发送的内容
pdfmend fields 扫描件.pdf --schema s.json --provider qwen --vision  # Qwen3-VL 直接看页面图
```

`--vision` 把前 3 页渲染成 PNG 一起发过去（每页约 30–60 KB base64）；扫描件、印章、手写、表格歪斜这类「文字抽不干净」的情况，视觉模型通常比纯文本可靠。代价是三件事：要选支持视觉的模型（`qwen3-vl-plus`、`gpt-4o-mini`，`deepseek-chat` 实测也能读图）、发送体积变大、隐私暴露面从文字扩大到整页图片——身份证、银行卡那种页面别开。

`--vision` 的 token 比想象中便宜：2026-11-17 实测，一张 A4 页面图约 1000 tokens，一张 420×160 的纯图约 200 tokens（deepseek-chat，同一张图里随机 4 位数字两次都读对了，说明不是「假装看见」）。

输出 `<文件名>.fields.json`（`file` / `provider` / `model` / `vision` / `fields`，不含 key）。

隐私：这一步会把提取到的文本发给所选服务商。含身份证号、银行账号的文件请先脱敏，或把 `PDFMEND_LLM_BASE_URL` 指向自建服务。`--dry-run` 可以先看清到底发了什么。

key 的规矩：只从环境变量读（`DEEPSEEK_API_KEY` / `DASHSCOPE_API_KEY` / `PDFMEND_LLM_API_KEY`），错误信息里自动打码，`.env` 已加入 `.gitignore`；`tests/test_secrets.py` 会扫全仓库的疑似真 key。示例见 [.env.example](.env.example)。

## V2：长文档分块抽取 + 文档结构（v0.5+，可选）

v0.4 之前 `fields` 只把全文前 12000 字符发给模型，67 页研报里靠后的「研究机构」永远抽不到。v0.5 把这件事拆成三步：**结构识别 → 分块抽取 → 合并补查**。

```bash
pdfmend structure 合同.pdf                     # 看结构：标题/段落/项目符号/条款/表格
pdfmend structure 合同.pdf --json -o doc.json  # 结构树 JSON（Markdown/HTML/JSON 同源，块带 id）
pdfmend fields 合同.pdf --profile contract      # 用内置模板（resume/contract/research_report/default）
pdfmend fields 研报.pdf --profile research_report
pdfmend fields 研报.pdf --profile research_report --no-chunk   # 退回整篇一次（调试用）
pdfmend feedback add --structure doc.json --block b15 --to clause --note "两条并成一段了"
pdfmend feedback stats                         # 看哪类错误反复出现
```

**结构识别**（规则 + 坐标，不靠大模型）：标题层级（字号比 + 第X章/节/条 + 一、）、项目符号（包括符号单独占一块、缩进连续、同行多个符号）、有序列表、条款 `1.1`、多栏阅读顺序、页眉页脚剔除。扫描页走 PaddleOCR 的框坐标，走同一套规则。

条款里的 `（1）（2）（3）` 现在会挂到所属条款下，Markdown 渲染成缩进子列表：

```
- 1.2 服务内容包括：
  - （1）系统架构设计；
  - （2）数据库设计；
```

只有一个括号（如「详见附件（1）」）不会被当成列表；没有上级条款的 `（1）` 仍按有序列表处理。

**人工纠错**（P2）：规则再全也有长尾。`pdfmend feedback add` 把「某个块本应是 X」记进 `corrections.jsonl`（一行一条，含文档、页码、块 id、原文、备注），`stats` 按 `原类型 → 新类型` 汇总。目前用来找反复出错的模式和攒回归样例，**不训练模型**；文件是追加写，不覆盖历史。

**分块抽取**：按页对齐切块（默认目标 6500 字符、上限 8000），块间重叠只作为「上文参考」不计入本块；每块单独调用模型，要求返回 `value / evidence / source_page / confidence`。

**合并**：同值合并证据与页码；不同值不是「取置信最高」，而是先看证据能否支持（日期按数字比对、金额按数值比对、字符串按子串），支持不了就记 `conflict`；合并后仍缺的字段，用模板里的线索词（如「研究所」「出品」）回查命中页，做第二轮定向抽取。

**输出**（`<文件名>.fields.json`）：

```json
{
  "profile": "contract", "chunked": true, "pages": 1, "chunks": 1, "passes": 2,
  "fields": {"合同名称": "技术服务合同", "合同金额": 100000},
  "evidence": {"合同名称": {"status": "ok", "source_pages": [1], "evidence": "技术服务合同", "confidence": 0.95}},
  "quality": {"score": 88, "verdict": "需抽查"}
}
```

边界：证据由模型给出，可能张冠李戴，金额、日期、甲乙方务必对照原件；扫描件的表格仍然只出文字行。

## 桌面版：PDFMend Desktop（v0.6–v0.8，Windows 10/11 x64）

不想开命令行的人，用同一个引擎做的图形界面：拖文件 → 选格式 → 看质量分 → 拿走 Markdown / Excel。

- 下载：到 [jyang.top/pdfmend](https://jyang.top/pdfmend/) 拿安装包或 `PDFMend-*-windows-x64.zip`（也可以走 [Releases](https://github.com/epoches/pdfmend/releases)）；解压双击 `PDFMend.exe`，**不需要装 Python**。
- 从源码跑：`pip install -e ".[desktop]"`，然后 `pdfmend-desktop`（或 `python -m pdfmend.desktop`）。
- 四个页面：首页（拖拽/最近）、文件转换（队列、格式、输出目录、进度、可取消）、结果预览（质量卡、Markdown、报告 JSON、输出文件、AI 字段抽取）、设置（格式/OCR/主题/语言/服务商/模型/Base URL/Key）。
- 批量队列跑在 `QThreadPool` 里，界面不冻结；转换逻辑与 CLI 是同一套 `services/conversion.py`，所以质量分不会两处不一致。
- **Key 存进 Windows 凭据管理器**（`keyring`），不写配置文件、不写日志；没 Key 时所有本地功能照常可用。
- 免费、MIT、无账号、无云上传；「支持作者」只是一页说明，不做支付、不加权限。
- v0.7：侧栏「关于」显示版本、作者 `epoch`、本机机器码、注册状态与微信赞赏码；注册码可选（见上文「支持作者」），**不注册也不限制任何功能**，只是未注册副本每 5 次转换提醒一次。
- v0.8：注册改成两步——「申请」（注册名 + 邮箱 + 赞助单号 → 提交到服务器）和「注册」（注册名 + 邮件里的码）。审核在服务端的人工页面完成，批准时自动生成并发邮件。
- 转换记录写在本机 `tmp/conversions.jsonl`（程序目录旁，绿色版可随身带）；只在本机，不上传。`PDFMEND_TMP` 可改位置，装到只读目录时自动退回 `%LOCALAPPDATA%\\PDFMend\\tmp`。

**中英双语**（界面、命令行、报告标签都能切换）：

- 桌面版：设置 → 语言 → 跟随系统 / 简体中文 / English，切换即时生效，不重启、队列和结果都不丢。
- 命令行：`pdfmend --lang en convert 报表.pdf`；`--lang` 要写在子命令**前面**。
- 环境变量：`PDFMEND_LANG=en`（优先级最高，适合批处理脚本和 CI）。
- 默认「跟随系统」：中文系统用简体中文，其他系统用英文；中文是源语言，缺翻译时回退到中文而不是报错。
- Markdown / HTML / Excel 里的质量分结论、原因和表头也跟着语言走（`to_html()` 会写对 `<html lang>`）。

自己打包：

```powershell
pip install -e ".[desktop,build]"
powershell -File packaging\build.ps1          # pytest → PyInstaller(onedir) → zip + SHA256
iscc packaging\installer.iss /DAppVersion=0.7.0   # 可选：Inno Setup 安装包
```

CI 里 `.github/workflows/release-windows.yml` 在打 `v*` tag 时自动跑测试、打包、算 SHA256 并挂到 Release。
Standard 版不含 OCR（体积小）；OCR 依赖（PaddleOCR/PaddlePaddle）单独作为可选包安装，许可证需自行核对后再分发。

## 安装

还没发 PyPI（v0.7.0），先源码安装：

```bash
git clone https://github.com/epoches/pdfmend.git
cd pdfmend
python -m venv .venv
.venv\Scripts\activate        # Windows；macOS/Linux: source .venv/bin/activate
pip install -e .
```

要求 Python ≥ 3.10。默认依赖只有 `pdfplumber`、`python-docx`、`openpyxl`、`python-pptx`，没有云端调用。`pip install "pdfmend[ocr]"` 才装 OpenCV/PaddleOCR；`pip install "pdfmend[desktop]"` 才装 PySide6（桌面版）；`pdfmend fields` 只用标准库 + 环境变量里的 key。

## 用法

```bash
pdfmend 报表.pdf                          # 默认输出 .md + .xlsx + .report.html
pdfmend 报表.pdf -f md                    # 只要 Markdown
pdfmend 目录/ -o out/ -f md,xlsx,json     # 批处理整个目录
pdfmend 报表.pdf --strict 85              # 质量分低于 85 时退出码 2（给 CI 用）
pdfmend check 报表.pdf                    # 只体检，不写文件
pdfmend --lang en 报表.pdf                # 英文界面 + 英文报告标签
```

`-f` 可选：`md`、`xlsx`、`json`、`html`。

Python API：

```python
from pathlib import Path
from pdfmend.extract import extract
from pdfmend.quality import score_document
from pdfmend.render import to_markdown, to_xlsx

report = score_document(extract(Path("报表.pdf")))
print(report.score, report.verdict, report.reasons)
for t in report.tables:
    print(t.id, t.shape, round(t.confidence, 2), t.flags)

Path("报表.md").write_text(to_markdown(report), encoding="utf-8")
to_xlsx(report, Path("报表.xlsx"))
```

## 输出长什么样

`报表.md` —— 表格是真的 Markdown 表格，页边界用 HTML 注释保留（渲染时看不见，RAG 切块时有用）：

```markdown
> **质量分 98/100 · 可直接使用** — 未发现明显问题

> 1 张表：表1 高置信（8x6）

<!-- page 1 -->

2026 年度利润表（节选）

| 科目 | 本期发生额 / 借方 | 贷方 | 上期发生额 / 借方 | 贷方 | 变动 / 比例 |
| --- | --- | --- | --- | --- | --- |
| 营业收入 | 1,284,300.00 | 0.00 | 1,102,450.00 | 0.00 | 16.5% |
| 营业成本 | 612,800.00 | 0.00 | 588,300.00 | 0.00 | 4.2% |
```

`报表.xlsx` —— `_report` 表给出总览和每张表的置信度/告警；每张表一个 sheet，表头加粗冻结，`1,284,300.00` 存成真数字 `1284300`，`16.5%` 存成 `0.165` 并带百分比格式。

`报表.report.html` —— 单文件、无外链，可直接发给人看：分数、告警、每张表的置信度色块。

## 质量分怎么算的

不是玄学，是四个可观测的量加权（每张表独立算，再按行数汇总到文档）：

```
confidence = 0.45 × 填充率
           + 0.25 × (1 − 参差行比例)
           + 0.20 × 类型一致性
           + 0.10 × 有无表头
```

触发这些标记会再扣分，并写进报告：

| 标记 | 含义 |
|---|---|
| `collapsed_single_column` | 表格塌成一列（PDF 提表的经典失败） |
| `ragged_rows` | 某些行列数不一致，多半是合并单元格或漏切 |
| `empty_cells` | 超过 40% 的格子是空的 |
| `mixed_types` | 数字列里混进了文字（页脚、备注掉进数据区） |
| `merged_cells_suspected` | 相邻格子重复，疑似纵向合并被展开 |
| `no_header` | 首行不像表头 |
| `too_small` | 少于 2 行或 2 列 |
| `continued` | 表格从上一页续过来，已合并（看 `page_end`） |
| `sparse_rows` | 多行只剩一两个格子有字：单元格换行被拆成了多行，或纵向合并被展开 |

文档级：≥85 可直接用，≥60 建议抽查，否则人工复核。**这是启发式，不是测量** —— 它宁可保守地喊一声，也不假装 100% 正确。

v0.5 起文档分是六个可测维度（不可测的维度会丢弃，剩下的重新归一）：

```
文字完整性 20 + 表格识别 20 + 段落结构 20
+ 阅读顺序 15 + 字段抽取 15 + OCR 质量 10 = 100
```

结构维度查的是可验证的事实：最长段落有没有超过 500 字（段落被吞）、出现多个列表符号却没有列表结构、出现「第X条」却没有条款结构、多页文档正文超过 1500 字却没有一个标题。

## 明确不做的事

- **不默认做 OCR。** 默认安装不碰 OCR；扫描件/图片页会检测出来并点名页码。装了 `pdfmend[ocr]` 并加 `--ocr auto` 才识别，且结果标注来源。
- **不默认联网。** `pdfmend fields` 是唯一会外发内容的命令，必须自己配 key、自己调用；`--dry-run` 可先审阅。
- **不做回填。** 不会把改好的 Excel 塞回 PDF（这是 `docs/why.md` 里记录的下一个真实需求）。
- **不碰 .doc / .xls 老格式。** 只支持 .docx / .xlsx / .pptx / .pdf。
- **不保证 100% 还原。** 跨页表会自动合并并标 continued；嵌套表、印章盖住表格仍会尽力转并标出来。

## 支持矩阵

| 格式 | 文本 | 表格 | 已知限制 |
|---|---|---|---|
| `.pdf` | ✅ | ✅ lines + cluster + text 三策略 | 无文本层的页报出来；装 `[ocr]` 后可识别；无框线表靠坐标聚类；识别不到时退化为文本 |
| `.docx` | ✅ | ✅ 按正文顺序 | 合并单元格保留内容、不重复；复杂嵌套表按外层处理 |
| `.xlsx` | — | ✅ 每个 sheet 一张表 | `read_only` 模式，单表最多 500 行 |
| `.pptx` | ✅ | ✅ | 图表/图片里的文字不提取 |

## 开发

```bash
pip install -e ".[dev]"
pytest                     # 157 个测试，含真实 PDF/DOCX/XLSX 夹具与离屏 GUI 测试
pip install -e ".[dev,desktop]"   # 桌面版：额外装 PySide6 + keyring
python examples/make_demo.py
python examples/make_messy.py
python examples/make_scan.py       # 合成扫描件，验证 OCR/--vision
python examples/make_contract.py   # 合成合同，验证条款/编号/列表结构
python examples/benchmark_vs_markitdown.py
```

`make_messy.py` 生成四个“难转”样例（无框线表、双栏、页眉页脚、跨页表），可以直接拿 `pdfmend` 和别的工具对比。

## English

`pdfmend` converts PDF / DOCX / PPTX / XLSX into Markdown + Excel, and **tells you when the result is likely wrong**.

- Tables stay tables (Markdown grid or Excel sheet), not paragraphs.
- Every table gets a confidence score; scanned pages, mojibake and suspected merged cells are flagged instead of silently dropped.
- Chinese-first: two-level headers, CJK text, and `1,234,500.00` are first-class cases.
- Local by default: files never leave your machine, no API keys needed.
- Optional v0.3–v0.4: `pdfmend[ocr]` adds OpenCV cleanup + PaddleOCR for scanned pages; `pdfmend fields` extracts JSON fields with DeepSeek / Qwen-VL (key from env only, `--dry-run` to inspect the payload); `--vision` sends the first pages as images for scans and stamps.
- v0.5 adds **structure and long documents**: headings, bullet lists, numbered lists and contract clauses are recovered as structure (`pdfmend structure`), long PDFs are chunked page-by-page and merged with per-field evidence and page numbers, and `--profile resume|contract|research_report` ships the field templates in-repo as JSON.
- v0.5.1 nests `(1)(2)(3)` sub-items under their clause and lets a reviewer record a fix (`pdfmend feedback add ...`) into an append-only `corrections.jsonl`, with `feedback stats` grouping the recurring confusions.
- v0.5.2 keeps two-column rows readable: a horizontal gap wider than `max(1.5×font size, 8pt)` becomes a word break, so a CV row no longer reads `2026.2法学|硕士新南威尔士大学`.
- v0.6 adds **PDFMend Desktop** (PySide6, Windows x64): drag files in, batch queue, quality cards, Markdown/JSON preview, AI field extraction, and a settings page whose API keys live in the Windows credential manager. The GUI calls the same `services/` layer as the CLI, so scores cannot drift. `pip install "pdfmend[desktop]"` or grab the release ZIP.
- v0.7 adds **About + optional registration**: the About box shows the author, the machine code and the WeChat donation QR; a code is `HMAC-SHA256(secret, user|date|machine)` rendered as `YYYYMMDD-BASE32`, so it verifies offline and is re-checked against `jyang.top` when online. Registered copies never see the donation reminder that unregistered ones get every five conversions. Conversion history stays local in `tmp/conversions.jsonl`.
- Unreleased: **bilingual UI and reports** — Simplified Chinese and English. The desktop app has Settings → Language (follow the system / 简体中文 / **English**), the CLI takes `--lang {auto,zh,en}` before the subcommand, and `PDFMEND_LANG` overrides both. Report summaries, quality verdicts and Excel/HTML headers follow the language too; Chinese stays the source language and the default.
- v0.2 recovers **non-standard layouts**: rule-less tables (whitespace-only columns), multi-column prose read in column order, repeated running heads/footers dropped, and a table split across pages merged back into one (`continued`).
- It does **not** round-trip back into PDF, guess OCR results silently, or read legacy `.doc/.xls`.

```bash
pip install -e .
pdfmend report.pdf            # -> report.md, report.xlsx, report.report.html
pdfmend report.pdf --strict 85
PDFMEND_LANG=en pdfmend report.pdf   # English UI and English report labels
```

## 为什么开源这个

`docs/why.md` 记录了完整推导：从百度下拉词、知乎/小红书原话，到 markitdown 的 272 个 table issue。结论是——**用户抱怨的不是慢和贵，是“转完是乱的”**。这个仓库先解决“可信”，再谈别的。

如果你手上有把工具转崩的文件（脱敏后），欢迎开 [issue](https://github.com/epoches/pdfmend/issues) 附上，失败样本比 star 有用。

## License

MIT

# 字段和生成方法

## 工作目录

脚本仅使用 Python 标准库。用 `python3 -B` 运行，Windows 可用 `py -3 -B` 及同义路径。命令中的变量先换成实际值。`SKILL` 是安装目录。`PROJECT` 是用户本次工作目录，使用新的私人目录，不放进公开仓库。

```sh
python3 -B "$SKILL/scripts/review.py" init "$PROJECT" --year "$YEAR" --sources files --photos off --output web
```

将 `--sources` 后的值换成用户实际选定的一项或多项，用空格分隔。`sessions` 为本机 Codex 会话，`usage` 为工作区统计、用量截图或手填数字，`files` 为指定文稿和表格，`projects` 为指定项目或作品来源，`interview` 为采访，`memory` 为用户指定的记忆。选项只记录范围，初始化和生成网页都不会主动扫描会话或登录账号。

`--output` 可选 `web`、`cards` 或 `both`。`--photos` 可选 `off`、`private` 或 `selected`。填写生成的 UTF-8 文件 `review.json`，保留 `year` 和 `options`。把无需出现在画面中的明确词语放入 `options.exclude` 字符串数组，生成时进行文字检查。主题和近义表达由主会话另外检查。选择统计截图不等同于选择个人照片。

## usage

只在本人同意读取当前工作区用量时使用 [Codex 用量接口](https://learn.chatgpt.com/docs/app-server#7-token-usage-chatgpt)。在已登录相应工作区的 Codex CLI 环境中执行。只要汇总就去掉 `--daily`。

```sh
python3 -B "$SKILL/scripts/usage.py" --daily --out "$PROJECT/private/usage.json"
```

脚本通过 `codex app-server` 请求 `account/usage/read`，仅保存汇总、采集时间和选定的每日统计。只接受提供的数字或截图时跳过命令。接口不支持、数据缺失或工作区不对时，改用本人提供的统计或跳过，绝不从大量历史日志外推账号累计。

- 原始统计文件根对象可以包含 `capturedAt`（实际采集日期或带时区的 ISO 时间）、`summary` 和 `dailyUsageBuckets`。`summary` 中 `lifetimeTokens`、`peakDailyTokens`、`longestRunningTurnSec`、`longestStreakDays`、`currentStreakDays` 分别为累计 Token、单日峰值、最长任务秒数、最长连续天数和采集时连续天数。只接收非负整数。未知项省略或填 `null`。截图有舍入时，把显示的原数值和单位直接存为下文 `facts`，不要反推精确整数。
- 每日记录为对象数组，每项有 `startDate`（YYYY-MM-DD）和 `tokens`（非负整数）。只使用服务返回的日期。若用户指定了年内截止日或起始日，先在私人目录生成只含该区间每日记录的副本。采集时累计仍单列。源文件里的重复日期先核实，冲突时暂停使用该数字。
- 在 `review.json` 根对象添加 `usage`，其 `file` 是相对项目路径，如 `private/usage.json`，`source` 写实际来源和统计范围，`share` 默认关闭。[个人资料统计](https://help.openai.com/en/articles/20001539-shareable-profiles-in-chatgpt) 按工作区理解。共用工作区应明确写出。不要把累计量称为全年或个人独占的用量。
- `metrics.py` 将所选年份与累计分开，用正用量日期计算连续区间及峰值，浅灰表示没有返回该日期，灰色表示零。缺失日期中断连续区间。网页仅保留展示字符串和方块颜色等级。没有真实每日记录则不会出现日历。

## 网页

`name` 为可选称呼，`intro.title` 为开场标题，`intro.lead` 和 `intro.body` 为可选短文。`pages` 是按阅读顺序排列的非空数组。每项都写 `chapter` 和 `title`，可加 `lead`、`body`、`kind`、`art`。文本用纯文本，使用 JSON 的 `\n` 换行。相邻同名章节自动归组，只有一章时序言直接进入正文。尽量让章节名在六个字以内，标题少于两行，正文保持三至五句。

| `kind` | 需要填写的字段 | 适合表现的内容 |
| --- | --- | --- |
| `story`（默认） | 正文与图案，或获准的 `photo` | 一个场景或成果 |
| `compare` | `items` 含 2 至 8 项，每项写 `label` 和 `text` | 按时间切换前后做法，可配照片 |
| `metrics` | `facts` 为 1 至 6 个指标编号组成的数组 | 切换大数字和指标说明 |
| `chart` | `unit` 和 `items`，1 至 12 项，每项有 `label`、非负数字 `value`，可加 `note` | 同一单位的一组数字，柱状图点击显示详情 |
| `usage` | 根对象 `usage` | 工作区汇总和年度方块图，按资料自动取舍 |
| `letter` | 短笺正文和插画，可选照片 | 用户选用的年度信 |

`art` 从 `book` 书页、`film` 胶片、`moon` 月亮、`orbit` 星轨、`knight` 棋子、`sea` 海面、`mail` 信件中选择。无照片时直接选择贴合主题的图案。目录采用每章第一页的图案。数字页的标题要能独立说明问题，计算范围写进 `lead`。不合适的页面直接省略。

自选数字在根对象 `facts` 中按不同编号存放。每个值是包含 `label`、`value` 的对象，两者都为字符串。可加 `unit`、`note`、`share`。`note` 写一句发现，只有网页使用。网页和图片按相同编号引用同一数字。图表数值使用原始数字，不在数字里拼接单位。

## 分享图

根对象 `cards` 是 1 至 9 项的数组。每一项填写 `title`（最多 14 字）、`headline`（最多 58 字，建议 18 字以内）、`caption`（最多 74 字，建议 36 字以内）和 `art`。可选 `signature` 放在根对象，默认“年度回顾”。只写适合分享的文字。手机上要看清每一个数字，指标和单位尽量短。

- 文字图只用上述字段。自选指标图增加 `facts` 编号数组，最多 5 项，第一项为主数字。加简短 `source` 标明来源与时间。只有明确选用于分享的指标才能设置 `share: true`。
- 如需完整的工作区汇总，在卡片设置 `usage: true`，并在根对象的 `usage` 确认 `share: true`。不可混用自选指标。只允许分享某几项时，单独选用已核对的 `facts`。年度数字同样按自选指标处理，用 `metrics.profile` 的年度结果核对，不能换成累计数字。
- 图组可以只讲一件事。开头选一个具体的变化或数字，中段放关键证据，结尾回到一个画面。每张应能单独阅读。不要把网页直接截图当分享图。

## 照片与隐私

`off` 时不要查找照片、打开照片附件或填写任意 `photo`。`private` 只在私人网页使用。`selected` 允许另外指定分享图的版本。只生成图片且照片只限私人网页时无需读取照片。

- 对用到照片的页面添加 `photo` 对象。`file` 是 `private-images/` 内的相对文件名，`alt` 是简短描述。用 JPG、PNG、WebP，每张小于 20 MiB，建议长边控制在 1920 像素左右。不要改变本人原件。
- 需要录屏遮挡时填 `masks` 数组。每个区域为 `[左边距比例,上边距比例,宽度比例,高度比例]`，按图像正常方向从左上角测量，取 0 到 1。逐张核对覆盖范围，默认开启遮挡。网页保存了原图数据，录屏开关无法保护转发出去的 HTML。
- 分享图的 `photo.file` 从 `public-images/` 单独取用。须由本人选定可公开的副本，事先清除元数据、永久遮挡敏感处并确认后才设 `approved: true`。不能用私人网页的遮挡开关代替预处理。无合适的公开副本就选无照片版。私人照片的字符画也属于私人内容。
- 检查人脸、未成年人、联系方式、住址、账号、二维码、项目代号、财务与未公开数据。只含分享内容的 `cards.html` 也可能内嵌所选公开照片副本。推荐只发最终 JPG 或图片压缩包。

## 生成和复查

```sh
python3 -B "$SKILL/scripts/review.py" build "$PROJECT/review.json" --out "$PROJECT/成品-01"
```

每次输出到新目录。网页为 `index.html`。图组包含 `cards.html`、`分享图/` 内的 1080 × 1440 JPG 和 `分享图.zip`。自动导出使用本机 Chrome、Chromium 或 Edge 的临时用户目录，找不到时可通过 `--browser` 指定可信浏览器程序。没有支持的浏览器就加 `--manual`，用离线 `cards.html` 手动保存单张或整组。不要把整个项目目录打包。

修改后对比本人选择、核对表和最终画面。检查空页面、长句、数字、日期、禁用项、滚动、键盘和触屏，以及各界面的按钮是否可用。图组检查 ZIP 文件数量、尺寸、清晰度、文本边界和敏感信息。仅报告实际验证的设备和结果。

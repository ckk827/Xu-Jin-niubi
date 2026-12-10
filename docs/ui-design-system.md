# 宿伴 Soulband · 浅色视觉规范与操作引导（v2 · 2026-12-08）

2026-12-10 更新：当前界面以根目录 [DESIGN.md](../DESIGN.md) 为准。已去掉重复引导、宣传语、装饰标签、渐变插画与面板边框阴影；本文件下方保留历史设计背景，不能用于恢复已删除的装饰。

本规范只约束**界面外观与引导文案**，不改动任何业务逻辑、接口、按钮行为与按钮文字。
落地文件：`soulband-demo/static/style.css`、`soulband-demo/static/model_settings.css`、
`soulband-demo/static/index.html`、`soulband-demo/desktop.py`（仅加载页颜色），
以及 `static/app.js` / `static/workflows.js` / `static/model_settings.js` 中仅用于**统一标题层级、
收纳测试入口、替换原生下拉**的模板片段。

---

## 0. v2 相对 v1 的变更

| 变更 | v1 | v2 |
| --- | --- | --- |
| 主色 | 紫 `#6657d6` | 墨蓝 `#2b66d0` |
| 页标题上方标签 | `.eyebrow`（英文小字） | 删除，全站不再有 eyebrow / kicker |
| 当前导航标识 | 左侧 3px 主色竖条 | 整圈主色描边 + 主色浅底 |
| 未读提醒标识 | 左侧 3px 主色竖条 | 整圈主色描边 + 主色浅底 |
| 最小字号 | 12px | 13px |
| 阴影 | 零偏移柔光 | 带偏移的柔和投影（`0 2px 6px -1px`） |
| 提示块 | 底色 + 描边 | 只用底色，不描边 |
| 弹窗遮罩 | `backdrop-filter: blur(3px)` | 纯色遮罩，无模糊 |
| 测试与演示入口 | 分散在「演示与设置」页各处 | 收进页内单一「测试与演示台」容器 |
| 设备信号下拉 | 原生 `<select>` | 自绘列表框（保留 `aria-label`） |

**为什么换主色**：`design-taste-frontend` 明确禁止 violet / lavender 作为页面自身的强调色；
`impeccable` 的 `craft-floor` 同时禁止 eyebrow/kicker 与「圆角盒一侧的竖条」。
v1 的紫色、`.eyebrow`、`.hero-kicker`、导航竖条、未读竖条都落在禁令内。

**为什么改自绘下拉**：Qt WebEngine 下原生 `<select>` 的弹出层会被带黑边的矩形遮挡（见 `docs/decisions-soulband.md`）。
自绘列表框是普通 DOM，不走原生弹出层，同时保留 `aria-label` 供 Playwright `get_by_label` 定位。

---

## 1. 原则

1. **浅色、克制、层级清晰**：白底 + 冷灰中性色 + 单一主色（墨蓝），语义色只用于状态，不做装饰。
2. **信息有主次**：每屏只有一个视觉焦点（页标题 → 引导条 → 主面板），其余降级为次要信息。
3. **可读优先**：最小字号 13px，正文 14px；不再出现 8–12px 的说明文字。
4. **先引导，再操作**：每个页面顶部用同一条「引导条」告诉用户**现在在哪、下一步做什么**。
5. **全站同组件**：卡片、按钮、标签、输入、提示、弹窗、提示条在所有页面使用同一套样式，
   不再出现某一页用裸 `<h2>`/`<p>`、另一页用 `.panel-title` 的情况。
6. **测试入口收在一处**：所有「演示 / 联调 / 调试」性质的功能只出现在「演示与设置」页的
   「测试与演示台」容器内，其余页面只放真实业务。

## 2. 色板（全部走 CSS 变量，禁止硬编码）

| 语义 | 变量 | 值 | 用途 |
| --- | --- | --- | --- |
| 页面底 | `--bg` | `#f5f7fa` | 整页背景、`meta theme-color` |
| 容器面 | `--surface` | `#ffffff` | 卡片、面板、弹窗 |
| 次级面 | `--surface-2` | `#f7f9fc` | 面板内嵌块、只读区、引导条 |
| 描边 | `--line` | `#e3e8ef` | 卡片/输入/分隔 |
| 弱描边 | `--line-soft` | `#edf1f6` | 列表分隔、虚线 |
| 主文字 | `--ink` | `#1f2733` | 标题、正文 |
| 次文字 | `--ink-2` | `#3d4858` | 说明、标签文字 |
| 弱文字 | `--ink-3` | `#5f6b80` | 脚注、时间戳 |
| 主色 | `--brand` | `#2b66d0` | 主按钮、当前页、强调 |
| 主色深 | `--brand-strong` | `#2449b8` | 悬停、选中态文字 |
| 主色浅底 | `--brand-soft` | `#eef3fd` | 当前导航、选中标签、引导当前步 |
| 主色描边 | `--brand-line` | `#d5e1f8` | 主色块描边、focus 外环 |
| 焦点色 | `--focus` | `#9db9f0` | `:focus-visible` 外环 |
| 成功 | `--ok` / `--ok-soft` / `--ok-line` | `#1f7a5c` / `#e9f5f0` / `#d3e9df` | 已生效、已确认、已完成 |
| 提醒 | `--warn` / `--warn-soft` / `--warn-line` | `#8a5a10` / `#fdf5e6` / `#f0e2c4` | 待处理、需注意 |
| 危险 | `--danger` / `--danger-soft` / `--danger-line` | `#b3261e` / `#fdf1f0` / `#f0cfcd` | 错误、连接失败 |

兼容别名（保留给旧引用）：`--purple`=`--brand`、`--purple-dark`=`--brand-strong`、`--soft`=`--brand-soft`、`--green`=`--ok`、`--muted`=`--ink-3`。

**对比度基线**：正文与占位 ≥4.5:1，大字 ≥3:1，控件/图标/focus 指示 ≥3:1；
彩色面上的次要文字从该色相取色，不用泛灰。

## 3. 字号阶梯（最小 13px）

| 变量 | 值 | 用途 |
| --- | --- | --- |
| `--fs-xs` | 13px | 脚注、标签、时间戳、引导步骤（**全站下限**） |
| `--fs-sm` | 13px | 次要说明、列表副标题、导航 |
| `--fs-base` | 14px | 正文、按钮、表单输入 |
| `--fs-md` | 16px | 面板标题 |
| `--fs-lg` | 20px | 区块标题、弹窗标题 |
| `--fs-xl` | 26px | 页标题、hero 主句 |

## 4. 间距、圆角、阴影

- 间距只取 `--sp-1..7` = 4 / 8 / 12 / 16 / 20 / 24 / 32 px。**组内紧、组间松，标题上方留白大于下方。**
- 圆角：`--r-sm` 8px（徽标、控件）、`--r-md` 12px（按钮、输入、提示块）、`--r-lg` 16px（卡片）、`--r-xl` 20px（hero、弹窗）。
- 阴影：`--shadow-sm`（轻分隔）、`--shadow`（卡片）、`--shadow-lg`（弹窗）；**必须带偏移**，零偏移彩色光晕视为装饰。
  提示类块不投影，只用底色。
- 正文行宽 65–75ch；`letter-spacing` 下限 -0.04em；标签不用 tracked capitals。

## 5. 组件约定

- **卡片 `.card`/`.panel`**：白底 + 1px `--line` + `--r-lg` + `--shadow`；`.panel` 内边距 24px（≤1250px 20px）。
  **禁止嵌套卡片**（卡片内的块只用底色或分隔线）。
- **面板标题 `.panel-title`**：16px/600，图标 + 文字，右侧可放 `.tag`。**所有面板（含「协商与工具」6 个面板）统一使用它。**
- **面板副标题 `.panel-sub`**：13px、`--ink-3`，紧跟标题，交代这个面板干什么。
- **页标题 `heading(title, sub, action)`**：只有 `h1` + 一句 `p`，**没有 eyebrow/kicker**。
- **按钮 `.btn`**：主（主色实心，全视图唯一填充强调）/ `.secondary`（白底描边）/ `.ghost`（浅底）/ `.light`（主色文字+轻投影）/ `.small`（34px 高）。文字与行为不变。
- **标签 `.tag`**：13px，`.green` 成功 / `.amber` 待处理 / `.gray` 中性；圆角 8px。
- **提示块**：`.notice`（整页提示）、`.panel-tip`（面板内提示）、`.fineprint`（脚注）、
  `.error-bar`（错误）、`.conflict`（冲突）——统一 13px、圆角 12px、**只靠底色区分语义，不描边**。
- **表单 `.field`**：标签 13px `--ink-2`，输入 14px、白底、描边 `--line`、focus 外环 `--brand-line`；
  复选/单选用 `.check-row` 排列。
- **弹窗 `dialog`**：20px 圆角、`--shadow-lg`、660px 宽；遮罩为纯色，不用 `backdrop-filter`；页脚按钮右对齐。
- **导航 `.nav`**：分三组（从这里开始 / 一起生活 / 我的空间）；当前页用**整圈主色描边 + 主色浅底**标识，不用竖条。
- **设备信号下拉 `.signal-picker`**：`<button class="signal-trigger" aria-label="…" aria-haspopup="listbox" aria-expanded>` +
  `<ul class="signal-menu" role="listbox" hidden>` + `<li role="option" aria-selected>`；点击外部、按 Escape、选择后均关闭。

## 6. 测试与演示台（v2 新增）

「演示与设置」页顶部一个容器收纳全部测试/演示功能：

```
<details class="bench" open>
  <summary class="bench-summary">测试与演示台 · 设备感知、模型连接、业务时钟、演示座位与执行记录</summary>
  <div class="bench-body"> … </div>
</details>
```

- 容器内依次：版本说明 `notice` → 同机四座位演示 → Windows 真实设备感知 → 原生 Android 配对 →
  模型连接 → 业务时钟 → 通知偏好 → 本人状态与模拟设备 → 可演示流程 → 判断与执行记录。
- 容器**默认展开（`open`）**：Playwright 以可见性为准，折叠会让 `#clock-time`、配对按钮、
  感知按钮、`#model-mode` 等定位器超时。
- 容器内所有按钮文字、`id`、`aria-label`、`data-action` 保持不变；不新增导航项。

## 7. 操作引导（只读信息，不新增按钮、不改动按钮文字）

统一组件 **`.guide`**：次级面卡片，标题「接下来可以做什么」，下方为步骤胶囊链
（`.guide-step`：`done` 已完成 / `current` 当前步 / 默认未开始），再下一行 `.guide-hint` 给出具体下一步。

| 位置 | 步骤链 | 作用 |
| --- | --- | --- |
| 寝室概览 | 收集诉求 → 生成草案 → 全员确认 → 收到提醒 | 新用户一眼看懂从哪开始 |
| 诉求与公约 | 写下诉求 → 生成草案 → 逐条核对 → 全员确认生效 | 明确「生成草案」和「确认生效」是两步 |
| 侧栏导航 | 三组分组标题 | 7 个入口不再平铺，降低选择成本 |
| 协商与工具 | 六个面板统一 `.panel-title` + 序号徽标 | 与其它页面视觉一致，按 1→6 顺序理解流程 |

引导条只读取现有状态（诉求数、草案数、是否生效、已确认人数），**不发起任何请求，不改变任何数据**。

## 8. 响应式

保持原断点：≥1600（大屏放大 hero）、≤1250（侧栏 200px、成员卡 2 列、`.connected` 隐藏）、
≤900（侧栏仅图标、设置/两栏/测试台单列）、≤700（底部 78px 导航条、内容底部留白 104px、信号菜单右对齐）。
≤700 时导航文字允许在按钮内换行（`white-space:normal` + `overflow-wrap:anywhere`），
避免 390px 下 5 字标签被裁切。390px 宽度下必须无横向溢出——所有引导块均 `flex-wrap`，不设置固定宽度。

## 9. 不变量（改动必须保持）

- 所有按钮/标题的可访问名与文字**完全不变**（Playwright 以 `exact=True` 定位导航与关键按钮）。
- 所有 `id`（表单字段、`#identity-select`、`#modal`、`#toast` 等）与 `data-action` / `data-*` 不变。
- `#identity-select`、`#model-mode`、`#need-visibility`、`#swap-own`、`#swap-other`、`#opinion-category`、
  `#access-owner` 必须保持原生 `<select>`（测试用 `select_option`）。只有设备信号下拉是自绘的。
- `get_by_label('<成员> <设备> 模拟信号')` 在配对后必须 `count()==0`，切回模拟后必须可见。
- 不新增重复文字的按钮，避免严格模式定位冲突。
- 无 JS 报错；390px 无横向溢出。

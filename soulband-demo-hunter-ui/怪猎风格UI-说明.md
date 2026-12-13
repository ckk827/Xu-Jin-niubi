# 宿伴 · 怪猎风格UI（实验版）

这是 `soulband-demo/` 的**外观实验分支**：业务逻辑、接口契约、数据库结构和测试脚本都与正式版一致，只换了视觉层、图标体系和两处空态插画。正式版 `soulband-demo/` 一个字节没动。

标记方式：页面标题为「宿伴 Soulband · 怪猎风格UI（实验版）」，顶栏面包屑后面固定显示红色小标签「怪猎风格UI · 实验版」。

预览站点：`http://127.0.0.1:8799/`（本机临时起的 uvicorn），数据库用 `data/hunter-preview.sqlite3`，不动正式库。

## 启动

双击两个入口任选其一（都不需要先配环境，用的是仓库根的 `..\.venv`）：

| 入口 | 效果 | 端口 |
| --- | --- | --- |
| `启动怪猎风格UI.cmd` | 打开原生桌面窗口（Qt / WebEngine），和正式版一样是可操作的完整界面 | 8781 |
| `启动怪猎风格UI_浏览器.cmd` | 起同一套服务，用默认浏览器打开 | 8799 |

命令行等价写法：

```powershell
cd soulband-demo-hunter-ui

# 桌面窗口
powershell -NoProfile -ExecutionPolicy Bypass -File .\Start-Hunter.ps1

# 浏览器
powershell -NoProfile -ExecutionPolicy Bypass -File .\Start-Hunter.ps1 -Browser -Port 8799

# 只做离屏启动自检（不弹窗，截图写到 screenshots\desktop-window.png）
powershell -NoProfile -ExecutionPolicy Bypass -File .\Start-Hunter.ps1 -SmokeTest -Port 8797
```

`Start-Hunter.ps1` 做的事：用 `..\.venv\Scripts\python.exe`；把数据库固定为 `data\hunter-preview.sqlite3`（独立预览库，不动正式版的 `soulband.sqlite3` 与 `acceptance-v0.4.sqlite3`；文件不存在时从验收库复制一份）；修一次 Qt 运行文件的完整性标记；检查 fastapi/uvicorn/httpx/PySide6 是否齐全；最后按参数启动 `desktop.py`。

端口特意和正式版错开：正式版一键入口占用 8765/8766，本变体默认 8781 / 8799，两边可以同时开。

其余用法与 `README.md` 相同（那是从正式版原样复制的说明）。

## 改了哪些文件

| 文件 | 改动 |
| --- | --- |
| `static/hunter.css` | 新增。整份外观层：纸张底纹、墨线面板、靛蓝标题带、朱砂方印、楷体标题、方角按钮 |
| `static/index.html` | 加一行 `<link rel="stylesheet" href="/static/hunter.css?v=hunter-20261211">`；改 `<title>` 与 theme-color |
| `static/app.js` | 图标体系重做（43 个，一功能一图）；两处空态换成带插画版本 |
| `static/workflows.js` | 「任务互换记录」标题图标换成双向箭头 |
| `static/img/palamute-rest.png`、`palico-chores.svg` | 新增，用在空态插画 |

样式全部靠 `hunter.css` 覆盖 `style.css`，没有改写 `style.css` 本身；把 `hunter.css` 删掉就退回正式版外观。

## 图标：43 个，一个功能一个图标

原来的问题（改动前审计）：

- `analyze`、`manual`、`revise`、`read` 四个名字在图标表里根本不存在，全部回退成同一个 `info`，六个不同按钮长得一模一样；
- 协商与工具、诉求与公约共用 `chat`；一起完成的小事与公共事务共用 `tasks`；寝室动态 / 待审核 / 业务时钟 / 提醒时段四处共用 `clock`；伙伴此刻 / 同机座位 / 本人状态 / 任务互换四处共用 `users`。

现在新增并接线：

| 图标 | 用在哪里 |
| --- | --- |
| `plug` | 模型连接（导航、顶栏「切换模型来源」） |
| `table` | 协商与工具（长凳加两只杯子） |
| `errand` | 一起完成的小事 |
| `timeline` | 寝室动态 |
| `seats` | 同机 2 座位演示 |
| `sliders` | 本人状态与模拟设备 |
| `log` | 判断与执行记录 |
| `analyze` | 重新判断 |
| `megaphone` | 体验主动提醒 |
| `manual` | 纠正我的状态 / 设置或清除我的状态 |
| `revise` | 改为新版本 |
| `read` | 我已读到 |
| `swap` | 任务互换（按钮与记录标题） |
| `hourglass` | 待审核 |
| `calendar` | 临时调整申请 |
| `flag` | 低压力异议与再次协商 |
| `bell-badge` | 通知偏好（铃加一个点，和「我的提醒」的 `bell` 区分） |

绘制规范与原图标一致：`viewBox="0 0 24 24"`、`fill="none"`、`stroke="currentColor"`、`stroke-width="1.55"`、圆头圆角。

图标总表（43 格，含中文用途）见 `output/hunter-ui-2026-12-11/shots/icon-sheet.png`。

## 验证

- `..\.venv\Scripts\python.exe tests\check_ui.py`：10 项全过（桌面首屏、四个身份审批、活动与提醒、通知已读同步、记账、私密表达、设置与时钟、公约澄清与重建、390px 手机导航无溢出、无 JS 报错），`errors: []`。
- 逐页截图（`output/hunter-ui-2026-12-11/shots/`）确认 1440 宽与 390 宽都没有横向溢出，控制台无报错。
- 未做：真实 Ollama 调用实测、Android 真机、Windows 客户端打包检查（这些和外观改动无关，沿用正式版结论）。

## 已知限制

- 楷体依赖 Windows 自带的 KaiTi / STKaiti，非 Windows 环境会退回宋体，观感会变。
- 空态用的狼插画是 1.8MB PNG，只在本地演示里加载，没有做压缩。
- 这只是外观分支：如果以后要合并回正式版，只需搬 `hunter.css` + `app.js` 的图标段 + `workflows.js` 那一处替换 + 两张插画。

# 宿伴 Soulband 项目导航

## 用户约束

1. 禁止未经用户审核确认的脚本批量删除文件。本轮整理不删除文件。
2. 每次任务结束，用简短直白的语言总结本次工作。
3. 用户要求生成图片时，优先使用 image2；不可用时如实说明。
4. 数据和步骤须有依据；猜测必须明确标注，不能编造测试结果。
5. 提出大改建议时说明可能产生的问题。
6. 对明显不妥的决定说明原因，由用户决定是否继续。

## 项目与落点

- `soulband-demo/`：Python 宿主服务、Windows Qt 入口和手机适配网页。
- `soulband-android/`：Kotlin 原生业务、采集、配对与提醒；v0.4 已补齐业务入口，iQOO 真机待测。
- `开始测试_宿伴_v0.5_2026-11-08.md`：当前交付启动与手工验收入口；v0.4 说明保留在原文件。`output/release-2026-11-08/REPORT.md` 为本轮证据索引（构建产物不在仓库）。
- `output/windows-v0.4.0-tls/Soulband-Windows/`：成员客户端 exe 与依赖，分发须复制整个文件夹；源码仓库不包含构建产物。
- `docs/decisions-soulband.md`：按编号保留的决策、历史场景及当前待定事项。
- `soulband-demo/README.md`：当前启动入口与检查命令。
- `soulband-android/README.md`：Android 构建、安装和 iQOO 12 待测清单。
- `soulband-demo/CHANGELOG.md`：版本变化。
- `soulband-demo/TEST_REPORT.md`：历史验证记录，不自动等于当前测试结果。
- `output/apk/`：v0.3 与 v0.4 调试安装包均保留；新版本另存，不覆盖历史包。

## 业务约束

- 公约须经相关成员确认；草案修订不继承旧确认。
- 活动判断与提醒决策属于模型职责，默认模拟模式不得冒充真实模型。
- 设备活动不是睡眠、噪声或违规证据；缺数据或过期时保留未知。
- 原生采集与模型模式独立；手机接口契约测试不能冒充真机测试。
- 宿主本机可切换演示身份；局域网成员通过配对凭据固定身份，不能信任调用者传入的成员编号。尚未配置密码账号、找回和公网 TLS。
- Windows 宿主只采集所在会话；成员电脑须运行已配对客户端。每人一个电脑摘要槽，不能声称已做多台物理电脑实测。
- 同窗口加入入口：`member_mode.py` 通过 `peer_desktop.create_member_widget` 复用成员端；保持单个 QApplication，不另启客户端进程。主持联机或宿主采集开启时先在软件内关闭，返回本机须暂停成员采集并退出会话。旧独立 CLI 保持兼容。
- 模型优化为活动与提醒两阶段；探索集已见过，不是独立盲测。程序拦截不能算成模型原始输出正确。

## 维护入口

- 服务端成员查找：`soulband-demo/members.py`；保留各接口原有错误提示。
- 授权入口：`soulband-demo/access.py`；业务补全：`business.py`；Windows 成员设备：`pc_api.py`、`peer_desktop.py`。
- 服务端默认策略参数：`soulband-demo/policy.py`。Windows 与 Android 过期时间不同；不要将窗口配置合并成同一个运行值。
- 缓存偏好：`soulband-demo/cache_settings.py`；软件管理的 Ollama 服务使用 11435，目录切换只允许停止 `managed_ollama.py` 按进程身份确认的自有服务，不动 11434，不自动迁移或删除旧缓存。缓存配置不能暴露给成员端；测试用 `SOULBAND_CACHE_CONFIG` 隔离。
- 本机运行环境迁移：`docs/RUNTIME-MIGRATION.md`；本机 `.soulband-runtime.json` 指向 D 盘运行目录，显式 `SOULBAND_CACHE_CONFIG` 仍优先。不要把本机绝对路径配置提交 Git，或删除共享 Python、其他 AVD 与签名文件。
- 私密沟通 `engine.private_reply` 输出“我对舍友说”的第一人称话术；公开异议使用独立 `opinion_preview`，不能把给用户的生活建议当作沟通话术。
- 成员留言：`room_messages.py`、`static/messages.js`、`docs/MESSAGES.md`；匿名作者关联仅存独立表，不进共享状态。留言与自动公约提醒分开，不送入模型提醒上下文，不占静音次数；只在本人明确确认发送后投递。
- 网页公共任务、轮值、互换及其审批统一在“公共事务”；`workflows.js` 复用操作函数，不能据文件名把表单重新放回“协商与工具”。
- 任务设置统一在 `task_settings.py`、`static/tasks.js`、Android `TaskSettingsUi.kt`；生成日期与任务须同事务保存，删除单次任务不得触发重建。规则及验证入口见 `docs/TASK-SETTINGS.md`。
- 下拉列表必须挂在当前打开的 dialog 内，不能挂 body 后被模态层挡住；后台重绘须避开弹窗及输入。`tests/check_task_pointer_ui.py` 用真实鼠标选择和后台写入验证，`tests/check_task_dropdown_qt.py` 验证 Qt 鼠标，不能仅用 select_option 冒充点击验收。
- 页面数据更新统一通过 `static/dom_patch.js` 保留现有节点，不得回退为整体替换应用 innerHTML。`tests/check_demand_stability_ui.py` 在连续真实数据更新后检查节点、焦点和输入；同一操作的同意/拒绝等按钮必须用完整操作参数区分节点。
- 软件内联机：`connection_api.py`、`static/connection.js`；HTTPS 为同应用额外监听且关闭 lifespan，不得另起同库业务宿主。管理接口仅宿主本机，使用现有 CA、禁用代理头信任；测试用独立数据库、CA 和端口，见 `docs/DEVICE-CONNECTION.md`。
- Android 端采样节奏与服务端配对返回值需一起检查；v0.4 已重建 APK，未更改协议采样数值。
- HTTPS：`docs/HTTPS.md`、`soulband-demo/prepare_tls.py`；私钥只留宿主，双端仅打包公有 CA。更换 CA 时 Android 与旧 Windows 客户端须重建，新 Windows 可本人核对后导入本次连接；不能关闭证书校验。
- Windows 加入邀请：`lan_trust.py` 保留 v1 公有连接信息；v2 包含候选地址、公有 CA、五分钟一次性登录码，属于敏感邀请，只发指定成员。本人确认加入后 API 与 Qt 同步信任本次 CA，不改本机/系统 CA，指纹可展开查看。`tests/check_embedded_member.py --quick-join` 用独立两端 CA、真实局域网地址及不可达首地址验证自动加入；默认旧流程检查保留，`--old-client-trust` 应失败。不得关闭 TLS 校验或把两端 CA 设置相同来过测试。
- TLS 错误保留 OpenSSL `verify_code`、`verify_detail` 和当前地址是否已确认宿主 CA；禁止合并成丢失原因的统一提示。连接诊断不得包含登录码、token 或私钥；原生双 CA 检查验证真实错误可复制及普通地址不会冒充已导入连接信息。
- SQLite：`soulband-demo/data/soulband.sqlite3`。测试必须使用独立数据库，不重置正常数据。
- 新一键入口使用 `soulband-demo/data/acceptance-v0.4.sqlite3`，是真实模型模式的持久化验收库，不覆盖原库。
- 原始项目方案和 v1.1 方案均保留；用户要求另存新版本时不得覆盖原文件。
- `.venv/`、构建缓存、数据库和截图是环境或验证产物，不默认通读，也不擅自删除。

## 验证

在 `soulband-demo/` 执行：

```powershell
..\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

网页相关改动另运行 `tests/check_ui.py`，手机配对相关改动运行 `tests/check_mobile_ui.py`；真实 Windows 采样检查为 `tests/check_sensing_live.py`。

用户已授权推送 GitHub，项目已初始化 Git；数据库、凭据、私钥、模型、缓存与构建产物禁止提交。未安装提交钩子或拆超大文件；不要把历史整理任务的可选建议视为已授权配置。Windows 打包需防止 PATH 中 Poppler 的 ICU 被误带入，实际 exe 必须重跑配对和 Qt 加载检查。

写新函数或规则前，先搜索已有实现；保留可运行行为，避免把样例通过当作完整产品验收。

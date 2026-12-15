# 宿伴 Soulband

## 下一版首要需求 · 奶蛙聊天的上下文连续性（待解决）

> [!IMPORTANT]
> **当前版本能提取部分记忆，但仍会在短回复后丢失话题。** 本轮保留现状，以下是后续开发和验收要求。

**复现场景**　用户说“今天和同学一起玩游戏了”，奶蛙根据记忆问“你之前提过《英雄联盟》，今天也是玩这个吗？”用户回答“对哦”，奶蛙却回复“嗯？怎么了？”，没有接住自己刚提出的问题。

**期望表现**　奶蛙应理解用户确认了今天和同学玩的是《英雄联盟》，可以接着问“跟同学一起开黑，今天玩得怎么样？”后续再问“刚才说玩了什么”，也应能答出游戏名。

**验收重点**

- 连续测试“对哦”“不是”“换了一个”“那你还记得吗”等简短回应，结合上一轮问题理解确认、否认、纠正和追问。换成其他话题也应成立。
- 区分长期偏好、当次经历和奶蛙自己的猜测。用户确认前不能当作事实，否认后不能继续沿用，缺少依据时不编造见闻。
- 明确换话题后停止引用无关记忆。对话中的临时确认不自动写入长期记忆。
- 使用本地 Qwen3 8B 做连续多轮验收，记录完整测试对话，检查每次回答是否承接前文。单句命中关键词不能算通过。

## 奶家风格UI + 奶蛙动画

配置好 [宿伴运行环境](./soulband-demo/README.md) 后，先退出旧宿主，再双击 [一键启动宿伴.cmd](./一键启动宿伴.cmd)。原来的 [启动奶家风格UI.cmd](./启动奶家风格UI.cmd) 也会启动同一版本。主入口沿用宿伴验收库，支持奶蛙气泡、右键快捷操作和安静时段联动。关闭主窗口会在后台继续运行，完整退出请使用奶蛙或托盘的右键菜单。

[预览奶蛙四种联动.cmd](./预览奶蛙四种联动.cmd) 使用独立测试库。也可使用 [普通界面合并版](./启动宿伴和奶蛙.cmd)、[Qt 独立桌宠](./Milk_Frog_Qt/README.md) 或 [原版奶蛙小家](./Milk_Frog_Family/README.md)。请保留两个奶蛙目录，Qt 版复用原版角色和音效。

宿伴的两个界面版本分别保存在 [怪猎风格-整合](./soulband-demo-hunter-ui/) 和 [怪猎风格UI-codex](./soulband-demo-hunter-ui-codex/) 目录中。

## 宿伴项目简介

课程项目：收集寝室成员需求，由本地大模型或外部 API 生成公约，经成员审核后记录；结合电脑、手机状态判断粗粒度活动，依据生效公约主动提醒。

包含 Python/FastAPI 宿主、Windows Qt 入口与成员客户端、响应式网页、Kotlin 原生 Android 应用。支持需求卡及公开范围、公约版本与全员确认、模型受控记录与查询、设备参与和人工纠正、提醒去重、临时安排审批、反馈协商、值日互换、分账与私密表达。

## 从源码启动（Windows）

已验证 Python 3.11.5（64 位），另需 Git。在 PowerShell 执行：

```powershell
git clone https://github.com/ckk827/Xu-Jin-niubi.git
cd Xu-Jin-niubi
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r soulband-demo/requirements.txt
.\一键启动宿伴.cmd
```

入口先打开界面，首次选择本地大模型或外部 API。本地模式点击保存后才准备 Ollama 和 `qwen3:8b`；外部模式填写 API 地址、模型名与密钥，不下载本地模型。已保存的选择会保留，详见 [模型连接](docs/MODELS.md)。模型下载或调用失败会明确报错，不会自动切换为模拟。

桌面服务地址为 `http://127.0.0.1:8765`。首次邀请前，在「设备联机」点击「创建寝室并开启联机」，选择包含房主在内的 2–6 人；系统会生成对应成员。已有寝室保留成员与历史记录。模型模式与设备来源分别标识，真实采集需本人主动开启。

若先体验无需模型的模拟流程，安装依赖后运行 `soulband-demo/启动宿伴Demo.cmd`，它使用单独的演示库。

## Android 和其他 Windows 电脑

Android 构建需要 JDK 17、Android SDK platform 35 / build-tools 35.0.0；项目包含 Gradle wrapper。先生成本机证书，再构建：

```powershell
.\.venv\Scripts\python.exe soulband-demo/prepare_tls.py
.\soulband-android\Build-APK.ps1 -JdkHome '你的JDK17目录' -SdkRoot '你的AndroidSDK目录'
```

脚本把公有 CA 同步到 Android 调试包，私钥只留宿主。APK 生成在 `output/apk/`。直接用 Android Studio 构建前也须先完成证书准备及公有 CA 同步。

Windows 成员端可运行 `soulband-demo/启动成员电脑.cmd`。需要 exe 时：

```powershell
.\.venv\Scripts\python.exe -m pip install -r soulband-demo/requirements-build.txt
.\soulband-demo\Build-Windows.ps1
```

双击根目录 `启动加密双端测试.cmd`，使用输出的局域网地址和本机生成的一次性配对码加入。双端须使用同一宿主 CA 构建。新克隆生成的 CA 与作者本机不同，不应沿用作者的证书指纹或已有客户端。浏览器信任与防火墙步骤见 [HTTPS 说明](docs/HTTPS.md)。

源码仓库不包含 APK、exe、模型、虚拟环境、证书或数据库。交付文档中的 `output/` 和截图链接指向构建或验证后生成的本地产物，不是已发布的仓库附件。

## 测试

```powershell
cd soulband-demo
..\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

测试使用独立数据库。网页检查另需安装 `requirements-dev.txt` 并使用 Microsoft Edge。详细步骤见 [宿主说明](soulband-demo/README.md)、[Android 说明](soulband-android/README.md) 与 [手工测试](开始测试_宿伴_v0.4_2026-11-08.md)。部分原生 UI 检查脚本使用开发机 SDK 路径和指定模拟器，其他电脑需按实际环境调整。

v0.4 的开发机历史验证包括后端 52 项、网页 22 项、Android API 35 模拟器 HTTPS 11 项、真实模型业务 10 项及 Windows 客户端、TLS 检查。新克隆需自行重跑；iQOO 12、OriginOS 省电和多台物理电脑尚未实测。探索评价案例已用于调试，不是独立盲测。

## 文档

- [方案 v1.1](宿伴_Soulband_项目方案_v1.1_2026-10-27.md)
- [原始方案](宿伴_项目方案.md)
- [决策记录](docs/decisions-soulband.md)
- [版本变化](soulband-demo/CHANGELOG.md)

设备状态不证明睡眠、噪声或违规；缺失、失败、过期保留未知。公约和调整须人工审核，成员身份采用局域网设备配对授权，本机身份切换仅用于演示。

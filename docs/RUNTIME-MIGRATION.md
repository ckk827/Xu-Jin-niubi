# 本机运行环境迁移记录 · 2026-12-09

本机宿伴运行环境集中于 `D:\soulband_codex_ram`。项目源码、数据库、证书和现有启动文件仍在原来的 D 盘项目目录。继续双击根目录的 `一键启动宿伴.cmd`。

| 子目录 | 用途 |
| --- | --- |
| `python` | Python 3.13.13 独立运行时，复制自原有环境，不包含共享环境的第三方包 |
| `cache` | 当前使用的 Ollama 程序、模型、下载临时文件及 WebEngine 缓存 |
| `settings` | 缓存偏好及托管模型进程记录 |
| `android-avd` | 宿伴 API 35 模拟器数据与设备描述 |
| `pip-cache` | pip 下载缓存；用户 pip 配置及 `PIP_CACHE_DIR` 指向这里 |
| `legacy_c/Soulband` | 原 C 盘宿伴目录备份；兼容模型服务 11434 从这里运行，模型仍使用项目 D 盘 `output/runtime/ollama/models` |
| `migration-2026-12-09` | 复制日志、逐文件 SHA-256 清单、验证结果、旧配置及清理记录 |

项目 `.venv` 位置及依赖版本不变，`pyvenv.cfg` 的基础解释器已改为 D 盘独立 Python。项目根目录的 `.soulband-runtime.json` 是不提交 Git 的本机路径配置，使已有启动器无需重开 Windows 会话即可找到新的 `settings`。测试设置 `SOULBAND_CACHE_CONFIG` 时仍优先使用测试路径。

迁移的四组目录共 2,715 个文件，复制后逐文件比较 SHA-256；完整结果见运行目录中的 `migration-2026-12-09/verified-copies.json`。模型服务启动后日志、模拟器启动后的磁盘文件会正常变化，初始哈希清单记录的是迁移切换之前的内容。

验证包括：Python 移除 C 盘 Miniforge PATH 后导入标准库及 Qt；依赖版本前后对比及 `pip check`；122 项单元测试（121 通过、1 项因 Windows Low integrity 测试条件跳过）；Qt 文件夹选择及一键入口原生 Qt 冒烟检查；11435 上 qwen2.5:7b 实际推理；迁移后的 API 35 模拟器冷启动、SDK 版本和已安装 APK 查询。模拟器验证完成后关闭，不能替代 iQOO 真机测试。

清理只针对已验证的三个旧目录：`%LOCALAPPDATA%\Soulband`、`%USERPROFILE%\.android\avd\Soulband_API35.avd` 和 `%LOCALAPPDATA%\pip\Cache`。C 盘共享 Miniforge、其他模拟器、Android 签名文件及共享 Ollama 密钥保留。C 盘的 pip 配置和宿伴 AVD 描述只是指向 D 盘的少量配置文件；保留 AVD 描述可避免影响其他模拟器的默认查找。

`D:\soulband_download` 的历史副本尚保留，没有清理其他 D 盘资料。新的下载及缓存使用 `D:\soulband_codex_ram\cache`。不要删除新运行目录或擅自更换 Android 签名、TLS CA。需要换盘时先复制、验证，再修改 `.soulband-runtime.json`、`.venv/pyvenv.cfg`、pip 配置和 AVD 描述；仅移动文件夹会导致启动失败。

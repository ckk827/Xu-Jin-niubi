package cn.soulband.app

import android.text.InputType
import android.widget.LinearLayout

internal fun MainActivity.modelConfigSection(box: LinearLayout) = with(ui) {
    val local = DirectLlm.load(ctx)
    val mode = state.optString("mode")
    val hostModel = state.optString("model")
    box.add(label(if (local.ready) "手机直连：已配置 (${local.model})" else "手机直连：未配置", 14, INK, true))
    if (connected) {
        val status = when (mode) {
            "external" -> "外部 API ($hostModel)"
            "ollama" -> "Ollama"
            "demo" -> "模拟模式"
            else -> "未配置"
        }
        box.add(label("寝室宿主：$status"))
        val relay = state.optJSONObject("relay")
        val relayOnline = relay?.optBoolean("online") == true
        val relayModel = relay?.optString("model").orEmpty()
        if (relayOnline) {
            box.add(label("电脑本地模型中转：在线（${relayModel.ifBlank { "Ollama" }}）· 免费调用电脑算力", 14, BRAND_DARK, true))
        } else {
            box.add(label("电脑本地模型中转：离线（在电脑宿伴开启 Ollama 并登录同一云端账号即可自动接入）", 12, MUTED))
        }
    }
    box.add(label("直连和宿主回答失败后的自动回退会向服务商发送问题、最近对话、寝室名、待办、公约和未结账单。", 12, MUTED))
    val baseInput = field("API 地址（HTTPS，如 https://api.deepseek.com/v1）",
        local.baseUrl.ifBlank { state.optString("api_base_url") })
    val modelInput = field("模型名称（如 deepseek-chat）",
        local.model.ifBlank { if (mode == "external") hostModel else "" })
    val keyInput = field(if (local.apiKey.isBlank()) "粘贴你的 API Key（sk-...）" else "已保存本地密钥，留空保持不变").apply {
        inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
        isSaveEnabled = false
    }
    DirectLlm.presets.chunked(2).forEach { pair ->
        box.add(row().apply {
            pair.forEach { preset ->
                addView(pill(preset.label) {
                    baseInput.setText(preset.baseUrl)
                    modelInput.setText(preset.model)
                }, spaced())
            }
        })
    }
    box.add(baseInput)
    box.add(modelInput)
    box.add(keyInput)
    if (connected && actor == "m1") box.add(label("保存时会将配置和 API Key 同步到 HTTPS 寝室宿主，供公约生成和协商建议使用。", 12, MUTED))

    fun withConfig(action: (DirectLlm.Config) -> Unit) {
        val key = keyInput.text.toString()
        val config = runCatching {
            DirectLlm.validate(baseInput.text.toString(), modelInput.text.toString(), key.ifBlank { local.apiKey })
        }.getOrElse { return toast(it.message ?: "请检查配置") }
        if (key.isBlank() && config.baseUrl != local.baseUrl) {
            confirm("API 地址已更改，确认在 ${config.baseUrl} 使用原有密钥？") { action(config) }
        } else action(config)
    }

    fun save(config: DirectLlm.Config) {
        DirectLlm.save(ctx, config.baseUrl, config.model, config.apiKey)
        keyInput.setText("")
        if (!connected || actor != "m1") {
            toast("模型配置仅保存在本机")
            refreshModelPanel()
            return
        }
        val base = Store.get(ctx, "base")
        if (!base.startsWith("https://")) {
            toast("已保存到本机，密钥仅可同步到 HTTPS 宿主")
            refreshModelPanel()
            return
        }
        val token = Store.get(ctx, "token")
        val data = json("mode" to "external", "model" to config.model,
            "api_base_url" to config.baseUrl, "api_key" to config.apiKey)
        runBackground({
            check(Api.request(base, "/api/settings", token, data, "PUT").optBoolean("ok"))
        }, {
            toast("已保存到本机，寝室宿主同步失败")
            refreshModelPanel()
        }) {
            state.put("mode", "external").put("model", config.model).put("api_base_url", config.baseUrl)
            toast("已保存到本机并同步到寝室宿主")
            refreshModelPanel()
        }
    }

    box.add(row().apply {
        addView(pill("测试连接", BRAND_SOFT) {
            withConfig { config ->
                runBackground({ DirectLlm.testConnection(config.baseUrl, config.model, config.apiKey) },
                    ::toast) { toast("连接成功") }
            }
        }, spaced())
        addView(pill("保存配置", BRAND) { withConfig(::save) }, spaced())
    })
    if (local.ready) box.add(pill("清除本地模型配置", DANGER_SOFT) {
        confirm("清除本机模型配置和密钥？寝室宿主的配置会保留。") {
            DirectLlm.clear(ctx)
            refreshModelPanel()
        }
    })
    Unit
}

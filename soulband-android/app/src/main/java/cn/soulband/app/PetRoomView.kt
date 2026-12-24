package cn.soulband.app

import android.view.*
import android.view.inputmethod.EditorInfo
import android.widget.*

internal class PetRoomView(private val host: MainActivity) {
    private class Message(var text: String, val mine: Boolean = false, var task: String = "", var pending: Boolean = false)
    private val history = mutableMapOf<String, MutableList<Message>>()
    private var refreshChat: (() -> Unit)? = null
    private var draft = ""

    private fun growth() = host.state.optJSONObject("identity")?.optJSONObject("growth")
    fun active(): Pet {
        val current = growth()?.optString("active_character").orEmpty().ifBlank {
            growth()?.rows("characters")?.find { it.optBoolean("active") }?.optString("key")
        }
        return pets.find { it.key == current } ?: pets.first()
    }

    fun show(page: LinearLayout) = with(host.ui) {
        val scene = FrameLayout(ctx).apply {
            background = shape(BUTTER)
            clipToOutline = true
        }
        page.addView(scene, LinearLayout.LayoutParams(dp(312), dp(312)).apply { gravity = Gravity.CENTER_HORIZONTAL })
        val room = FrogRoomCanvasView(ctx).apply { onInteract = { host.recordGrowthEvent("play") } }
        scene.addView(room, -1, -1)
        val title = badge("", CREAM)
        scene.addView(title, FrameLayout.LayoutParams(-2, -2).apply { setMargins(dp(8), dp(6), 0, 0) })
        lateinit var soundBtn: TextView
        soundBtn = badge("🔊", CREAM).apply {
            setOnClickListener {
                val muted = room.toggleMute()
                soundBtn.text = if (muted) "🔇" else "🔊"
                contentDescription = if (muted) "已静音，点按开启音效" else "音效已开，点按静音"
            }
            contentDescription = "音效已开，点按静音"
        }
        scene.addView(soundBtn, FrameLayout.LayoutParams(-2, -2, Gravity.TOP or Gravity.END).apply { setMargins(0, dp(6), dp(8), 0) })
        val pet = active()
        scene.addOnAttachStateChangeListener(object : View.OnAttachStateChangeListener {
            override fun onViewAttachedToWindow(v: View) = Unit
            override fun onViewDetachedFromWindow(v: View) { refreshChat = null }
        })
        page.add(handbookEntry(pet) { host.openHandbook() }, full = false)
        val chat = page.card().apply { pad(12) }
        val localLlm = DirectLlm.isConfigured(ctx)
        val hostMode = host.state.optString("mode")
        val hostReady = host.connected && hostMode in setOf("external", "ollama", "demo")
        val relay = host.state.optJSONObject("relay")
        val relayOnline = host.connected && relay?.optBoolean("online") == true
        val relayModel = relay?.optString("model").orEmpty()
        chat.add(label(when {
            hostReady && hostMode == "demo" -> "宿主处于模拟模式"
            hostReady -> "已连接寝室模型：${host.state.optString("model").ifBlank { hostMode }}"
            relayOnline -> "已通过云端连接电脑本地模型：${relayModel.ifBlank { "Ollama" }}"
            localLlm -> "手机直连大模型：${DirectLlm.load(ctx).model}"
            else -> "未接入大模型：可在「我的 → 模型与 AI 配置」填写 API Key，或在电脑宿伴开启本地模型并登录同一云端账号。"
        }, 12, MUTED))
        val feed = column()
        val scroll = object : ScrollView(ctx) {
            override fun dispatchTouchEvent(event: MotionEvent): Boolean {
                if (event.actionMasked == MotionEvent.ACTION_DOWN && (canScrollVertically(-1) || canScrollVertically(1))) {
                    parent.requestDisallowInterceptTouchEvent(true)
                }
                return super.dispatchTouchEvent(event)
            }
        }
        scroll.addView(feed)
        chat.addView(scroll, -1, dp(88))
        val input = field("想问点什么？", draft).apply {
            imeOptions = EditorInfo.IME_ACTION_SEND
        }
        input.addTextChangedListener(object : android.text.TextWatcher {
            override fun afterTextChanged(s: android.text.Editable?) { draft = s.toString() }
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {}
        })
        fun messages() = history.getOrPut(active().key) { mutableListOf(Message(active().greeting)) }
        fun render() {
            feed.removeAllViews()
            messages().forEach { message ->
                val mine = message.mine
                val side = if (mine) Gravity.END else Gravity.START
                val line = label(message.text, 15, if (mine) CARD else INK).apply {
                    background = shape(if (mine) BRAND else CREAM, 16)
                    pad(12, 9)
                    maxWidth = dp(252)
                }
                feed.addView(line, LinearLayout.LayoutParams(-2, -2).apply { gravity = side; topMargin = dp(6) })
                if (message.task.isNotBlank()) feed.add(pill("确认完成任务") {
                    host.mutate("/tasks/${message.task}/complete") {
                        message.task = ""
                        refreshChat?.invoke()
                    }
                }, full = false)
            }
            scroll.post { scroll.scrollTo(0, feed.height) }
        }
        refreshChat = ::render
        fun send(raw: String) {
            val question = raw.trim()
            if (question.isEmpty()) return
            host.recordGrowthEvent("chat")
            val log = messages()
            val currentPet = active()
            val recentHistory = log.filterNot { it.pending }.takeLast(6).map { it.mine to it.text }
            val pending = Message("正在询问宿主…", pending = true)
            log.add(Message(question, true))
            log.add(pending)
            input.setText("")
            fun finish(reply: String, task: String = "") {
                pending.text = reply
                pending.task = task
                pending.pending = false
                refreshChat?.invoke()
            }
            fun sendDirect(question: String) {
                pending.text = "正在直连模型…"
                refreshChat?.invoke()
                val state = host.state
                host.runBackground({ DirectLlm.chat(ctx, currentPet, state, recentHistory, question) },
                    { finish("手机直连失败：$it") }) { finish(it) }
            }
            fun fallback(reason: String) {
                if (DirectLlm.isConfigured(ctx)) sendDirect(question)
                else finish(if (!host.connected) host.localAnswer(question) else "没有收到回复：$reason")
            }
            val mode = host.state.optString("mode")
            val relayOnline = host.connected && host.state.optJSONObject("relay")?.optBoolean("online") == true
            val canUseHost = host.connected && (mode in setOf("external", "ollama", "demo") || relayOnline)
            if (!canUseHost) {
                if (DirectLlm.isConfigured(ctx)) sendDirect(question) else finish(host.localAnswer(question))
                return
            }
            if (relayOnline && mode == "unconfigured") pending.text = "正在调用电脑本地模型…"
            render()
            val started = host.request("/assistant", json("text" to question), failed = ::fallback) { result ->
                if (result.isNull("reply") || result.optString("reply").isBlank()) fallback("宿主回复为空")
                else finish(result.getString("reply"), if (result.isNull("confirm_task_id")) "" else result.optString("confirm_task_id"))
            }
            if (!started) fallback("请先绑定寝室")
        }
        val chips = row()
        listOf("查值日" to "今天谁值日？", "看公约" to "现在生效的公约是什么？", "查账单" to "还有哪些账单没结清？").forEach { (name, question) ->
            chips.addView(pill(name) { send(question) }, chips.spaced())
        }
        chat.add(chips)
        input.setOnEditorActionListener { _, action, _ ->
            if (action == EditorInfo.IME_ACTION_SEND) { send(input.text.toString()); true } else false
        }
        chat.add(row().apply {
            addView(input, flex().apply { marginEnd = dp(8) })
            addView(pill("发送", BRAND) { send(input.text.toString()) })
        })
        title.text = pet.title
        room.select(pet)
        scene.alpha = .7f
        scene.animate().alpha(1f).setDuration(240).start()
        render()
    }
}

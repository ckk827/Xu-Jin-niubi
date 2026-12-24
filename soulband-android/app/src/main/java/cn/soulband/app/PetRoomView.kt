package cn.soulband.app

import android.view.*
import android.view.inputmethod.EditorInfo
import android.widget.*

internal class PetRoomView(private val host: MainActivity) {
    private data class Message(val text: String, val mine: Boolean = false, var task: String = "")
    private val history = mutableMapOf<String, MutableList<Message>>()
    private var selection: String? = null
    private var refreshChat: (() -> Unit)? = null
    private var draft = ""

    private fun growth() = host.state.optJSONObject("identity")?.optJSONObject("growth")
    fun active(): Pet {
        val current = growth()?.optString("active_character").orEmpty().ifBlank {
            growth()?.rows("characters")?.find { it.optBoolean("active") }?.optString("key")
        }
        return pets.find { it.key == selection } ?: pets.find { it.key == current } ?: pets.first()
    }

    fun show(page: LinearLayout) = with(host.ui) {
        val scene = FrameLayout(ctx).apply {
            background = shape(BUTTER)
            clipToOutline = true
        }
        page.addView(scene, LinearLayout.LayoutParams(dp(286), dp(286)).apply { gravity = Gravity.CENTER_HORIZONTAL })
        val room = FrogRoomCanvasView(ctx)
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
        val actions = row()
        page.add(actions)
        var pet = active()
        scene.addOnAttachStateChangeListener(object : View.OnAttachStateChangeListener {
            override fun onViewAttachedToWindow(v: View) = Unit
            override fun onViewDetachedFromWindow(v: View) { refreshChat = null }
        })
        fun bindActions() {
            val a = roomActions.getValue(pet.key)
            actions.removeAllViews()
            fun action(name: String, weight: Float, click: () -> Unit) {
                actions.addView(pill(name, if (weight > 1) BUTTER else BRAND_SOFT, click).apply {
                    textSize = 13f
                    pad(2, 10)
                }, actions.spaced(LinearLayout.LayoutParams(0, -2, weight)))
            }
            action("打招呼", 1f, room::greet)
            action(a.signature.name, 1.55f, room::signature)
            action("小憩", .78f, room::nap)
            action("摸摸头", 1f, room::petHead)
        }
        val rail = row()
        page.add(HorizontalScrollView(ctx).apply { isHorizontalScrollBarEnabled = false; addView(rail) })
        val chat = page.card().apply { pad(12) }
        if (!host.connected) chat.add(label("离线时可查询本机值日、公约和账单。", 12, MUTED))
        else chat.add(label(when (host.state.optString("mode")) {
            "demo" -> "宿主处于模拟模式"
            "external" -> "提问将发送至宿主配置的外部模型"
            else -> "由寝室宿主回答待办、公约与账单问题"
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
            val log = messages()
            if (!host.connected) {
                log.add(Message(question, true))
                log.add(Message(host.localAnswer(question)))
                input.setText("")
                render()
                return
            }
            val pending = Message("正在询问宿主…")
            if (host.request("/assistant", json("text" to question), failed = {
                log.remove(pending)
                log.add(Message(if (!host.connected) host.localAnswer(question) else "没有收到回复：$it"))
                refreshChat?.invoke()
            }) { result ->
                log.remove(pending)
                log.add(Message(result.optString("reply"), task = if (result.isNull("confirm_task_id")) "" else result.optString("confirm_task_id")))
                refreshChat?.invoke()
            }) {
                log.add(Message(question, true))
                log.add(pending)
                input.setText("")
                render()
            }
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
        fun switchPet(next: Pet) {
            pet = next
            title.text = pet.title
            room.select(pet)
            bindActions()
            scene.alpha = .7f
            scene.animate().alpha(1f).setDuration(240).start()
            rail.removeAllViews()
            pets.forEach { option ->
                rail.addView(pill(option.name, if (option == pet) BRAND else CARD) {
                    selection = option.key
                    switchPet(option)
                    if (growth()?.rows("characters")?.any { it.optString("key") == option.key && it.optBoolean("unlocked") } == true)
                        host.selectCharacter(option.key)
                }, rail.spaced(LinearLayout.LayoutParams(-2, -2)))
            }
            render()
        }
        switchPet(active())
    }
}

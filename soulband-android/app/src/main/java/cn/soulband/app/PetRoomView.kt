package cn.soulband.app

import android.animation.ObjectAnimator
import android.animation.ValueAnimator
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
    private fun available(): List<Pet> {
        val unlocked = growth()?.rows("characters").orEmpty().filter { it.optBoolean("unlocked") }
        return pets.filter { pet -> unlocked.any { it.optString("key") == pet.key } }.ifEmpty { pets }
    }
    fun active(): Pet {
        val options = available()
        val current = growth()?.optString("active_character")
            .orEmpty().ifBlank { growth()?.rows("characters")?.find { it.optBoolean("active") }?.optString("key") }
        return options.find { it.key == selection } ?: options.find { it.key == current } ?: options.first()
    }

    fun show(page: LinearLayout) = with(host.ui) {
        val scene = FrameLayout(ctx).apply {
            background = shape(BUTTER)
            outlineProvider = ViewOutlineProvider.BACKGROUND
            clipToOutline = true
        }
        page.addView(scene, -1, dp(238))
        val room = picture("room_${active().key}.jpg").apply {
            scaleType = ImageView.ScaleType.MATRIX
            addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ ->
                val image = drawable ?: return@addOnLayoutChangeListener
                val scale = maxOf(width.toFloat() / image.intrinsicWidth, height.toFloat() / image.intrinsicHeight)
                imageMatrix = android.graphics.Matrix().apply {
                    setScale(scale, scale)
                    postTranslate((width - image.intrinsicWidth * scale) / 2, (height - image.intrinsicHeight * scale) * .8f)
                }
            }
        }
        scene.addView(room, -1, -1)
        val title = badge("", CREAM)
        scene.addView(title, FrameLayout.LayoutParams(-2, -2).apply { setMargins(dp(12), dp(12), 0, 0) })
        val stand = FrameLayout(ctx)
        scene.addView(stand, FrameLayout.LayoutParams(dp(122), dp(122), Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL).apply {
            bottomMargin = dp(24)
        })
        val sprite = ImageView(ctx)
        stand.clipChildren = false
        stand.addView(sprite, -1, -1)
        val breathing = ObjectAnimator.ofFloat(stand, View.TRANSLATION_Y, 0f, -dp(4).toFloat()).apply {
            duration = 1400
            repeatMode = ValueAnimator.REVERSE
            repeatCount = ValueAnimator.INFINITE
        }
        val bubble = label("", 14, BRAND_DARK, true).apply {
            background = shape(CREAM, 16, 0xFFE7C86B.toInt())
            pad(14, 8)
            visibility = View.GONE
        }
        scene.addView(bubble, FrameLayout.LayoutParams(-2, -2, Gravity.CENTER_HORIZONTAL).apply { topMargin = dp(46) })
        val hide = Runnable { bubble.visibility = View.GONE }
        scene.addOnAttachStateChangeListener(object : View.OnAttachStateChangeListener {
            override fun onViewAttachedToWindow(v: View) { breathing.start() }
            override fun onViewDetachedFromWindow(v: View) {
                breathing.cancel()
                bubble.removeCallbacks(hide)
                refreshChat = null
            }
        })
        sprite.setOnClickListener {
            bubble.text = active().taps.filter { it != bubble.text }.random()
            bubble.visibility = View.VISIBLE
            bubble.removeCallbacks(hide)
            bubble.postDelayed(hide, 2600)
            sprite.pivotY = sprite.height.toFloat()
            sprite.animate().scaleX(1.13f).scaleY(.85f).translationY(0f).setDuration(95).withEndAction {
                sprite.animate().scaleX(.93f).scaleY(1.08f).translationY(-dp(15).toFloat()).setDuration(155).withEndAction {
                    sprite.animate().scaleX(1f).scaleY(1f).translationY(0f).setDuration(185).start()
                }.start()
            }.start()
        }
        val rail = row()
        page.add(HorizontalScrollView(ctx).apply { isHorizontalScrollBarEnabled = false; addView(rail) })
        val chat = page.card("小屋对话")
        if (!host.paired) chat.add(label("先到「我的」绑定寝室，就能向伙伴提问啦。"))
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
        chat.addView(scroll, -1, dp(166))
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
            val pending = Message("正在询问宿主…")
            if (host.request("/assistant", json("text" to question), failed = {
                log.remove(pending)
                log.add(Message("没有收到回复：$it"))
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
            chips.addView(pill(name) { send(question) }, flex().apply { marginEnd = dp(3) })
        }
        chat.add(chips)
        input.setOnEditorActionListener { _, action, _ ->
            if (action == EditorInfo.IME_ACTION_SEND) { send(input.text.toString()); true } else false
        }
        chat.add(row().apply {
            addView(input, flex().apply { marginEnd = dp(6) })
            addView(pill("发送", BRAND) { send(input.text.toString()) })
        })
        fun switchPet(pet: Pet) {
            title.text = pet.title
            bubble.visibility = View.GONE
            room.setImageDrawable(picture("room_${pet.key}.jpg").drawable)
            sprite.setImageDrawable(picture("pet_${pet.key}.png").drawable)
            sprite.contentDescription = "摸摸${pet.name}"
            scene.alpha = .5f
            scene.animate().alpha(1f).setDuration(240).start()
            rail.removeAllViews()
            available().forEach { option ->
                rail.addView(pill(option.name, if (option == pet) BRAND else CARD) {
                    selection = option.key
                    switchPet(option)
                }, LinearLayout.LayoutParams(-2, -2).apply { marginEnd = dp(6) })
            }
            render()
        }
        switchPet(active())
    }
}

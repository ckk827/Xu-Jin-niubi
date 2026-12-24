package cn.soulband.app

import kotlin.math.*
import android.view.animation.LinearInterpolator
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
        page.addView(scene, -1, dp(230))
        val room = ImageView(ctx).apply { scaleType = ImageView.ScaleType.MATRIX }
        scene.addView(room, -1, -1)
        val title = badge("", CREAM)
        scene.addView(title, FrameLayout.LayoutParams(-2, -2).apply { setMargins(dp(8), dp(6), 0, 0) })
        val sprite = ImageView(ctx)
        scene.addView(sprite, FrameLayout.LayoutParams(dp(104), dp(104), Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL).apply {
            bottomMargin = dp(12)
        })
        val bubble = label("", 13, BRAND_DARK, true).apply {
            background = shape(CREAM, 16, CREAM_BORDER)
            pad(12, 6)
            visibility = View.GONE
        }
        val particle = label("", 21, BRAND_DARK, true).apply {
            setShadowLayer(4f, 0f, 0f, CARD)
        }
        val actions = row()
        page.add(actions)
        var pet = active()
        var pose = "idle"
        var signature = false
        var offset = 0f
        val cycle = ValueAnimator.ofFloat(0f, 1f).apply {
            duration = 2400
            interpolator = LinearInterpolator()
            repeatCount = ValueAnimator.INFINITE
            addUpdateListener {
                val t = it.animatedFraction
                val phase = t * 2f * PI.toFloat()
                val envelope = minOf(1f, t * 6, (1 - t) * 6)
                val bounce = max(0f, -cos(phase * 2)) * envelope
                val stretch = when (pose) {
                    "happy" -> -cos(phase * 2) * envelope * .12f
                    "nap" -> -.08f * envelope
                    else -> .025f * sin(phase)
                }
                sprite.pivotY = sprite.height.toFloat()
                sprite.scaleX = 1f - stretch * .7f
                sprite.scaleY = 1f + stretch
                sprite.translationX = scene.width * offset * envelope
                sprite.translationY = when (pose) {
                    "happy" -> -dp(if (signature) 34 else 18) * bounce
                    "nap" -> dp(8) * envelope
                    else -> 0f
                }
                sprite.rotation = when {
                    signature && pet.key == "milk_mouse" -> 360f * ((t - .14f) / .27f).coerceIn(0f, 1f)
                    signature -> 16f * sin(phase * 3) * envelope
                    pose == "wave" -> 9f * sin(phase * 2) * envelope
                    else -> 0f
                }
                particle.translationX = sprite.translationX + dp(52) + dp(6) * sin(phase * 2)
                particle.translationY = -dp(53) * t
                particle.alpha = envelope
            }
        }
        fun setPose(next: String) {
            pose = next
            sprite.setImageDrawable(picture("pet_${pet.key}_$pose.png").drawable)
            sprite.alpha = .65f
            sprite.animate().alpha(1f).setDuration(150).start()
            cycle.currentPlayTime = 0
        }
        val idle = Runnable {
            signature = false
            offset = 0f
            bubble.visibility = View.GONE
            particle.visibility = View.GONE
            setPose("idle")
        }
        fun play(next: String, symbol: String, line: String, dx: Float = 0f, special: Boolean = false) {
            scene.removeCallbacks(idle)
            signature = special
            offset = dx
            setPose(next)
            bubble.text = line
            bubble.visibility = View.VISIBLE
            particle.text = symbol
            particle.setTextColor(if (symbol == "♥") DANGER else BRAND_DARK)
            particle.visibility = View.VISIBLE
            scene.postDelayed(idle, 2400)
        }
        fun touch() = play(if (pose == "wave") "happy" else "wave", "♥", pet.taps.filter { it != bubble.text }.random())
        sprite.setOnClickListener { touch() }
        scene.addOnAttachStateChangeListener(object : View.OnAttachStateChangeListener {
            override fun onViewAttachedToWindow(v: View) { cycle.start() }
            override fun onViewDetachedFromWindow(v: View) {
                cycle.cancel()
                scene.removeCallbacks(idle)
                refreshChat = null
            }
        })
        val targets = List(4) {
            FrameLayout(ctx).apply {
                addView(label("✦", 13, BRAND, true).apply {
                    gravity = Gravity.CENTER
                    background = shape(0xE6FFF9EC.toInt(), 20, CREAM_BORDER)
                }, FrameLayout.LayoutParams(dp(22), dp(22), Gravity.CENTER))
                scene.addView(this, dp(48), dp(48))
            }
        }
        val toy = View(ctx)
        scene.addView(toy, dp(54), dp(48))
        scene.addView(particle, FrameLayout.LayoutParams(-2, -2, Gravity.CENTER))
        scene.addView(bubble, FrameLayout.LayoutParams(-2, -2, Gravity.CENTER_HORIZONTAL).apply { topMargin = dp(36) })
        // Crop the same vertical slice from each square illustration. Use its matrix for touch targets too.
        fun position() {
            val image = room.drawable ?: return
            if (scene.width == 0) return
            val matrix = android.graphics.Matrix().apply {
                setScale(scene.width.toFloat() / image.intrinsicWidth, scene.height / (.86f * image.intrinsicHeight))
                postTranslate(0f, -scene.height * .10f / .86f)
            }
            room.imageMatrix = matrix
            fun place(view: View, x: Float, y: Float) {
                val pt = floatArrayOf(x * image.intrinsicWidth, y * image.intrinsicHeight)
                matrix.mapPoints(pt)
                view.x = pt[0] - view.layoutParams.width / 2f
                view.y = pt[1] - view.layoutParams.height / 2f
            }
            val a = roomActions.getValue(pet.key)
            listOf(a.bed, a.craft, a.stage, a.window).forEachIndexed { i, spot ->
                place(targets[i], spot.x, spot.y)
            }
            place(toy, .13f, if (pet.key == "milk_mouse") .69f else .61f)
        }
        scene.addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ -> position() }
        fun bindActions() {
            val a = roomActions.getValue(pet.key)
            fun nap() = play("nap", "Zzz", a.bed.line, -.23f)
            fun move() = play("happy", "★", a.stage.line, .10f, true)
            fun greet() = play("wave", "♪", a.window.line)
            fun bind(view: View, spot: Spot, action: () -> Unit) {
                view.contentDescription = spot.name
                view.setOnClickListener { action() }
            }
            bind(targets[0], a.bed, ::nap)
            bind(targets[1], a.craft) { play("happy", "✨", a.craft.line, -.09f) }
            bind(targets[2], a.stage, ::move)
            bind(targets[3], a.window, ::greet)
            toy.visibility = if (pet.key == "milk_frog") View.GONE else View.VISIBLE
            bind(toy, a.stage, ::move)
            actions.removeAllViews()
            fun action(name: String, weight: Float, click: () -> Unit) {
                actions.addView(pill(name, if (weight > 1) BUTTER else BRAND_SOFT, click).apply {
                    textSize = 13f
                    pad(2, 10)
                }, actions.spaced(LinearLayout.LayoutParams(0, -2, weight)))
            }
            action("打招呼", 1f, ::greet)
            action(a.stage.name, 1.55f, ::move)
            action("小憩", .78f, ::nap)
            action("摸摸头", 1f, ::touch)
            position()
        }
        val rail = row()
        page.add(HorizontalScrollView(ctx).apply { isHorizontalScrollBarEnabled = false; addView(rail) })
        val chat = page.card().apply { pad(12) }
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
            scene.removeCallbacks(idle)
            idle.run()
            room.setImageDrawable(picture("room_${pet.key}.jpg").drawable)
            sprite.contentDescription = "摸摸${pet.name}"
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

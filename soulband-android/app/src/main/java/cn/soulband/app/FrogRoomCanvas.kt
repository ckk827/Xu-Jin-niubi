package cn.soulband.app

import android.content.Context
import android.graphics.*
import android.os.SystemClock
import android.view.MotionEvent
import android.view.View
import android.view.ViewConfiguration
import java.time.LocalTime
import kotlin.math.*
import kotlin.random.Random

private const val SIDE = 1254f
private const val UNIT = SIDE / 600f
private const val PI_F = 3.1415927f
private val RUNGS = arrayOf(721 to 819, 712 to 688, 704 to 604, 691 to 522, 675 to 438, 654 to 357)
private fun mix(a: Float, b: Float, u: Float) = a + (b - a) * u
private fun ease(t: Float): Float {
    val u = t.coerceIn(0f, 1f)
    return u * u * (3 - 2 * u)
}

internal class FrogRoomCanvasView(context: Context) : View(context) {
    private enum class Phase {
        IDLE, WALK, WAVE, PET, CLIMB, SETTLE, SLEEP, WAKE, DESCEND, MOUNT, DISMOUNT,
        PICKUP, CARRY, WAIT, HOP, CRAFT, STAGE, WINDOW, HAPPY, SCOUT
    }

    private lateinit var pet: Pet
    private lateinit var room: RoomActions
    private val key get() = pet.key
    private val frog get() = key == "milk_frog"
    private val mouse get() = key == "milk_mouse"
    private var backgroundImage: Bitmap? = null
    private var sheetA: Bitmap? = null
    private var sheetB: Bitmap? = null
    private val danceSheets = arrayOfNulls<Bitmap>(5)
    @Volatile private var danceLoading = false
    private val src = Rect()
    private val cell = RectF(-135f, -261.56f, 135f, 25.31f)
    private val bounds = RectF(0f, 0f, SIDE, SIDE)
    private val bitmapPaint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
    private val cover = Path()
    private val fx = RoomEffects()
    private var sound: RoomSound? = null
    private var lastStep = -1
    private var muted = false
    fun isMuted() = muted
    fun toggleMute(): Boolean {
        muted = !muted
        sound?.muted = muted
        return muted
    }
    private var phase = Phase.IDLE
    private var goal: Spot? = null
    private var pending: (() -> Unit)? = null
    private var start = 0L
    private var duration = 1
    private var x = 300f
    private var y = 470f
    private var fromX = x
    private var fromY = y
    private var targetX = x
    private var targetY = y
    private var px = x * UNIT
    private var py = y * UNIT
    private var scale = 1f
    private var angle = 0f
    private var line = ""
    private var visible = false
    private val visibleBounds = Rect()
    private val scrollListener = android.view.ViewTreeObserver.OnScrollChangedListener {
        updateVisibility(isShown && windowVisibility == VISIBLE && getGlobalVisibleRect(visibleBounds))
    }
    private var pausedAt = 0L
    private var lightCheck = 0L
    private var night = false
    private var tint = 0

    fun select(next: Pet) {
        if (::pet.isInitialized && pet == next) return
        sound?.stopAll()
        release()
        pet = next
        room = roomActions.getValue(key)
        contentDescription = "${pet.name}的小屋，轻触伙伴或闪光的家具"
        cover.rewind()
        // Foreground paths traced in frog_room.py, in the illustration's native pixels.
        with(cover) {
            when (key) {
                "milk_frog" -> {
                    moveTo(60f,236f)
                    cubicTo(150f,206f,215f,211f,315f,211f)
                    lineTo(315f,204f)
                    quadTo(382f,183f,495f,177f)
                    lineTo(495f,430f)
                    lineTo(60f,430f)
                }
                "milk_egg" -> {
                    moveTo(100f,571f)
                    cubicTo(176f,545f,148f,647f,202f,626f)
                    cubicTo(254f,603f,254f,696f,329f,678f)
                    quadTo(354f,674f,427f,605f)
                    lineTo(427f,770f)
                    lineTo(100f,770f)
                }
                "milk_mouse" -> {
                    moveTo(170f,580f)
                    cubicTo(246f,612f,343f,556f,440f,579f)
                    lineTo(440f,745f)
                    lineTo(170f,745f)
                }
            }
            close()
        }
        x = 300f
        y = 470f
        pending = null
        idle()
        if (isAttachedToWindow) load()
        invalidate()
    }

    private fun load() {
        if (!::pet.isInitialized || sheetA != null) return
        fun decode(file: String) = context.assets.open("milk/$file").use { requireNotNull(BitmapFactory.decodeStream(it)) }
        backgroundImage = decode("room_$key.jpg")
        sheetA = decode("hd_${key}_a.webp")
        sheetB = decode("hd_${key}_b.webp")
    }

    private fun preloadDance() {
        if (!frog || danceLoading || danceSheets[0] != null) return
        danceLoading = true
        val appCtx = context.applicationContext
        Thread {
            val loaded = arrayOfNulls<Bitmap>(5)
            for (i in 0 until 5) {
                loaded[i] = runCatching {
                    appCtx.assets.open("milk/frog_dance_$i.webp").use { BitmapFactory.decodeStream(it) }
                }.getOrNull()
            }
            post {
                danceLoading = false
                if (!isAttachedToWindow || !frog) {
                    loaded.forEach { it?.recycle() }
                    return@post
                }
                for (i in 0 until 5) {
                    danceSheets[i]?.recycle()
                    danceSheets[i] = loaded[i]
                }
            }
        }.start()
    }

    private fun releaseDance() {
        for (i in danceSheets.indices) {
            danceSheets[i]?.recycle()
            danceSheets[i] = null
        }
    }

    private fun release() {
        sheetA?.recycle()
        sheetA = null
        sheetB?.recycle()
        sheetB = null
        releaseDance()
        backgroundImage?.recycle()
        backgroundImage = null
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        viewTreeObserver.addOnScrollChangedListener(scrollListener)
        if (sound == null) sound = RoomSound(context).also { it.muted = muted }
        load()
    }

    override fun onDetachedFromWindow() {
        viewTreeObserver.removeOnScrollChangedListener(scrollListener)
        updateVisibility(false)
        sound?.release()
        sound = null
        release()
        super.onDetachedFromWindow()
    }

    override fun onVisibilityAggregated(isVisible: Boolean) {
        super.onVisibilityAggregated(isVisible)
        updateVisibility(isVisible && isShown && windowVisibility == VISIBLE)
    }

    override fun onVisibilityChanged(changedView: View, visibility: Int) {
        super.onVisibilityChanged(changedView, visibility)
        updateVisibility(isAttachedToWindow && isShown && windowVisibility == VISIBLE)
    }

    override fun onWindowVisibilityChanged(visibility: Int) {
        super.onWindowVisibilityChanged(visibility)
        updateVisibility(isAttachedToWindow && isShown && visibility == VISIBLE)
    }

    private fun updateVisibility(isVisible: Boolean) {
        if (visible == isVisible) return
        visible = isVisible
        val now = SystemClock.uptimeMillis()
        if (isVisible) {
            if (pausedAt != 0L) start += now - max(pausedAt, start)
            pausedAt = 0L
            postInvalidateOnAnimation()
        } else {
            sound?.stopAll()
            if (pausedAt == 0L) pausedAt = now
        }
    }

    private fun begin(next: Phase, ms: Int) {
        if (phase == Phase.STAGE && next != Phase.STAGE) {
            sound?.stopMusic()
            if (frog) releaseDance()
        }
        if (frog && (next == Phase.PICKUP || next == Phase.CARRY || next == Phase.STAGE)) preloadDance()
        phase = next
        start = SystemClock.uptimeMillis()
        duration = ms
        lastStep = -1
        val clip = when (next) {
            Phase.PET -> listOf("pat", "nuzzle", "tickle").random()
            Phase.WAVE -> "nuzzle"
            Phase.HAPPY -> "wag_hop"
            Phase.STAGE -> when (key) {
                "milk_frog" -> "dance"
                "milk_egg" -> "wobble_hatch"
                "milk_dog" -> "dog_bounce"
                "milk_capy" -> "capy_splash"
                "milk_mouse" -> "mouse_wheel"
                "soy_milk" -> "boss_spin"
                else -> ""
            }
            Phase.CRAFT -> when (key) {
                "milk_egg" -> "egg_ding"
                "milk_dog" -> "dog_crunch"
                "milk_capy" -> "capy_bubbles"
                "milk_mouse" -> "mouse_nibble"
                "soy_milk" -> "soy_jazz"
                else -> ""
            }
            Phase.WINDOW -> when (key) {
                "milk_egg" -> "egg_chime"
                "milk_dog" -> "dog_yard"
                "milk_capy" -> "capy_reef"
                "milk_mouse" -> "mouse_peek"
                "soy_milk" -> "soy_skyline"
                else -> ""
            }
            else -> ""
        }
        if (clip.isNotEmpty()) sound?.play(clip)
    }

    private fun idle() {
        goal = null
        begin(Phase.IDLE, Random.nextInt(5000, 8001))
    }

    private fun walk(tx: Float, ty: Float, spot: Spot? = null, carry: Boolean = false) {
        goal = spot
        fromX = x
        fromY = y
        targetX = tx
        targetY = ty
        begin(if (carry) Phase.CARRY else Phase.WALK, max(420, (260 + hypot(tx-x, ty-y)*6.4f).roundToInt()))
    }

    private fun visit(spot: Spot) = walk(spot.walkX.toFloat(), spot.walkY.toFloat(), spot)

    // Keep floor coordinates separate from the interpolated ladder, bed and stool positions.
    private fun interrupt(action: (() -> Unit)? = null) {
        pending = action
        when (phase) {
            Phase.SLEEP -> begin(Phase.WAKE, room.wake)
            Phase.SETTLE, Phase.CLIMB, Phase.MOUNT -> {
                val fraction = ((SystemClock.uptimeMillis()-start).toFloat()/duration).coerceIn(0f,1f)
                when (phase) {
                    Phase.CLIMB -> begin(Phase.DESCEND, 2100)
                    Phase.SETTLE -> begin(Phase.WAKE, room.wake)
                    else -> begin(Phase.DISMOUNT, if (frog) 660 else 620)
                }
                start -= ((1-fraction)*duration).toLong()
            }
            Phase.WAKE, Phase.DESCEND, Phase.DISMOUNT -> Unit
            Phase.CRAFT -> if (frog) begin(Phase.DISMOUNT, 660) else finishVisit()
            Phase.STAGE -> if (mouse) begin(Phase.DISMOUNT, 620) else finishVisit()
            else -> finishVisit()
        }
    }

    private fun finishVisit() {
        val next = pending
        pending = null
        goal = null
        if (next != null) next() else walk(300f,470f)
    }

    fun greet() = interrupt { line = "你好呀！"; begin(Phase.WAVE, 1650) }
    fun signature() = interrupt { visit(room.signature) }
    fun nap() {
        if (phase == Phase.SLEEP) interrupt() else interrupt { visit(room.bed) }
    }
    fun petHead() = interrupt { line = pet.taps.random(); begin(Phase.PET, 2100) }

    private fun advance() {
        when (phase) {
            Phase.IDLE -> if (Random.nextInt(3) == 0) visit(room.spots.random())
                else walk(Random.nextInt(120,481).toFloat(), Random.nextInt(415,541).toFloat())
            Phase.WALK, Phase.CARRY -> {
                x = targetX
                y = targetY
                when (goal) {
                    room.bed -> if (frog) begin(Phase.CLIMB,2100) else begin(Phase.SETTLE,room.settle)
                    room.craft -> when (key) {
                        "milk_frog" -> begin(Phase.MOUNT,660)
                        "milk_egg" -> begin(Phase.WAIT,1650)
                        else -> begin(Phase.CRAFT,room.craftMs)
                    }
                    room.stage -> when {
                        frog && phase != Phase.CARRY -> begin(Phase.PICKUP,760)
                        mouse -> begin(Phase.MOUNT,580)
                        else -> begin(Phase.STAGE,room.stageMs)
                    }
                    room.window -> if (key == "milk_egg") begin(Phase.HOP,420) else begin(Phase.WINDOW,room.windowMs)
                    else -> idle()
                }
            }
            Phase.CLIMB -> begin(Phase.SETTLE,room.settle)
            Phase.SETTLE -> begin(Phase.SLEEP,5600)
            Phase.SLEEP -> begin(Phase.WAKE,room.wake)
            Phase.WAKE -> if (frog) begin(Phase.DESCEND,2100) else finishVisit()
            Phase.PICKUP -> walk(300f,470f,room.stage,true)
            Phase.MOUNT -> if (mouse) begin(Phase.STAGE,room.stageMs) else begin(Phase.CRAFT,room.craftMs)
            Phase.WAIT -> begin(Phase.CRAFT,room.craftMs)
            Phase.HOP -> begin(Phase.WINDOW,room.windowMs)
            Phase.CRAFT -> when (key) {
                "milk_frog" -> begin(Phase.DISMOUNT,660)
                "milk_dog" -> begin(Phase.HAPPY,2200)
                else -> finishVisit()
            }
            Phase.STAGE -> when {
                mouse -> begin(Phase.DISMOUNT,620)
                frog -> idle()
                else -> finishVisit()
            }
            Phase.WINDOW -> if (mouse) begin(Phase.SCOUT,1650) else finishVisit()
            Phase.PET, Phase.WAVE -> idle()
            Phase.DESCEND, Phase.DISMOUNT -> { sound?.play("land"); finishVisit() }
            else -> finishVisit()
        }
    }


    var onInteract: (() -> Unit)? = null
    private val slop = ViewConfiguration.get(context).scaledTouchSlop
    private var downX = 0f
    private var downY = 0f
    override fun onTouchEvent(event: MotionEvent): Boolean {
        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                downX = event.x
                downY = event.y
            }
            MotionEvent.ACTION_UP -> if (hypot(event.x-downX,event.y-downY) <= slop) {
                super.performClick()
                val tx = event.x * SIDE / width
                val ty = event.y * SIDE / height
                // Markers are painted above the pet, including the bowl near its head.
                val marker = room.spots.firstOrNull { hypot(tx-it.x,ty-it.y) < 70f }
                val spot = if (room.stage.contains(tx,ty)) room.stage else room.spots.firstOrNull { it.contains(tx,ty) }
                when {
                    phase == Phase.IDLE && marker != null -> { visit(marker); onInteract?.invoke() }
                    phase == Phase.SLEEP && (spot == room.bed || spot == null && ty < 800) -> {
                        interrupt()
                        if (spot == room.bed) onInteract?.invoke()
                    }
                    abs(tx-px) < 85*scale*UNIT && ty in (py-202*scale*UNIT)..(py+18*scale*UNIT) -> { petHead(); onInteract?.invoke() }
                    spot != null -> { interrupt { visit(spot) }; onInteract?.invoke() }
                    ty > SIDE*.64f -> interrupt { walk((tx/UNIT).coerceIn(100f,500f), (ty/UNIT).coerceIn(392f,540f)) }
                    else -> interrupt { idle() }
                }
            }
        }
        return true
    }

    override fun performClick(): Boolean {
        super.performClick()
        petHead()
        onInteract?.invoke()
        return true
    }

    private fun position(t: Float, u: Float) {
        if (phase == Phase.WALK || phase == Phase.CARRY) {
            x = mix(fromX,targetX,ease(u))
            y = mix(fromY,targetY,ease(u))
        }
        px = x*UNIT
        py = y*UNIT
        scale = 1 + (y-470)*.0023f
        angle = 0f
        if (mouse) scale *= mix(.73f,1f,ease(hypot(x-368,y-396)/78))
        if (key == "soy_milk") scale = mix(.66f,scale,ease(hypot(x-60,y-440)/150))
        val edge = min(t,duration-t)
        when (phase) {
            Phase.CLIMB, Phase.DESCEND -> {
                val step = (if (phase == Phase.CLIMB) u else 1-u)*5
                val i = min(4,step.toInt())
                val f = step-i
                val a = RUNGS[i]
                val b = RUNGS[i+1]
                px = mix(a.first.toFloat(),b.first.toFloat(),ease(f)) + 8*sin(PI_F*step)
                py = mix(a.second.toFloat(),b.second.toFloat(),ease(f)) - 9*sin(PI_F*f)
                scale = if (step < 3) mix(.82f,.53f,ease(step/3)) else mix(.53f,.45f,ease((step-3)/2))
                angle = 4*sin(PI_F*step)
            }
            Phase.SETTLE, Phase.SLEEP, Phase.WAKE -> {
                val v = when (phase) {
                    Phase.SLEEP -> 1f
                    Phase.WAKE -> 1-u
                    else -> u
                }
                if (frog) {
                    px = mix(654f,480f,ease(v/.45f)) - 241*ease((v-.45f)/.55f)
                    py = 357 - 192*ease(v/.42f) + 18*ease((v-.42f)/.23f) + 107*ease((v-.65f)/.35f)
                    scale = .45f-.09f*ease(v/.42f)+.06f*ease((v-.42f)/.58f)
                    angle = -9*sin(PI_F*v)
                } else {
                    val f = ease(v)
                    val hop = sin(PI_F*f)
                    px = mix(px,room.bedX.toFloat(),f)
                    py = mix(py,room.bedY.toFloat(),f)
                    scale = mix(scale,room.bedScale,f)
                    py -= UNIT*hop*when (key) {
                        "milk_egg" -> { angle = -42*hop; 58f }
                        "milk_mouse" -> 43f
                        "milk_dog" -> { px += 30*UNIT*sin(2*PI_F*f); 26*hop }
                        "milk_capy" -> 18f
                        else -> 29f
                    }
                }
                if (frog || mouse && ease(v) > .78f || key == "milk_egg" && ease(v) > .7f) clipped = true
            }
            Phase.MOUNT, Phase.DISMOUNT, Phase.CRAFT, Phase.STAGE -> {
                val v = when (phase) {
                    Phase.MOUNT -> ease(u)
                    Phase.DISMOUNT -> 1-ease(u)
                    else -> 1f
                }
                if (frog && goal == room.craft || mouse && goal == room.stage) {
                    px = mix(px,if (frog) 369f else 195f,v)
                    py = mix(py,if (frog) 624f else 950f,v) - UNIT*(if (frog) 39 else 43)*sin(PI_F*v)
                    scale = mix(scale,if (frog) .50f else .55f,v)
                    if (phase == Phase.CRAFT) py -= 11*sin(PI_F*(t%750)/750)
                } else if (phase == Phase.CRAFT) when (key) {
                    "milk_egg" -> {
                        val flip = max(0f,t-450)
                        angle = 360*ease(flip/600)
                        py -= 45*UNIT*abs(sin(PI_F*flip/600))
                    }
                    "milk_dog" -> px += 78*scale*UNIT*ease(edge/260)
                    "milk_mouse" -> angle = -7*sin(PI_F*u)
                    "milk_capy" -> angle = -3+4*sin(t/390)
                    "soy_milk" -> angle = 6*sin(PI_F*t/600)
                }
            }
            Phase.WAIT -> py -= 7*UNIT*abs(sin(3*PI_F*u))
            Phase.HOP -> py -= 114*UNIT*sin(PI_F*u/2)
            Phase.SCOUT -> angle = -13*sin(PI_F*u)
            Phase.WINDOW -> when (key) {
                "milk_frog" -> {
                    val f = ease(edge/730)
                    px = mix(px,SIDE*.735f,f)
                    py -= SIDE*.066f*f
                    scale *= 1-.29f*f
                    angle = 3*sin(t/540)
                }
                "milk_egg" -> { py -= 114*UNIT*max(0f,1-(t/420)*(t/420)); angle = 5*sin(t/390) }
                "milk_dog" -> angle = 6+4*sin(t/330)
                "milk_capy" -> scale *= 1-.23f*ease(edge/540)
                "milk_mouse" -> { px += 42*sin(PI_F*u); angle = 11*sin(PI_F*u) }
            }
            else -> Unit
        }
    }

    private var clipped = false
    // 0..59 => sheetA (0..15 idle, 16..39 walk, 40..59 wave); 60..119 => sheetB (60..75 nap, 76..119 sig / frog 76..111 dance, 112 back, 113..119 climb)
    private fun frame(t: Float, u: Float, now: Long): Int {
        val gait = 16 + (t * 24 / 690).toInt() % 24
        return when (phase) {
            Phase.WALK, Phase.CARRY -> gait
            Phase.PET, Phase.WAVE -> 40 + (u * 20).toInt().coerceIn(0, 19)
            Phase.SLEEP -> 60 + (t / 220).toInt() % 16
            Phase.CLIMB, Phase.DESCEND -> 113 + (t / 70).toInt() % 7
            Phase.MOUNT, Phase.DISMOUNT -> if (frog) 112 else gait
            Phase.SETTLE, Phase.WAKE -> if (frog) gait else 0
            Phase.STAGE -> when {
                mouse -> 16 + (t * 40 / 690).toInt() % 24
                frog && t >= duration - 1550 -> 40 + ((t - duration + 1550) * 20 / 1550).toInt().coerceIn(0, 19)
                frog -> 76 + (t / 55).toInt() % 36
                else -> 76 + (u * 44).toInt().coerceIn(0, 43)
            }
            Phase.HAPPY -> 76 + (u * 44).toInt().coerceIn(0, 43)
            Phase.CRAFT -> if (frog) 112 else if (mouse) 76 + (u * 44).toInt().coerceIn(0, 43) else 0
            Phase.WINDOW -> if (frog) 112 else (t / 200).toInt() % 12
            else -> if (now % 4400 < 240) 12 + (now % 4400 / 60).toInt().coerceIn(0, 3) else (now / 200 % 12).toInt()
        }
    }


    override fun onDraw(canvas: Canvas) {
        if (!visible) return
        val spritesA = sheetA ?: return
        val spritesB = sheetB ?: return
        val now = SystemClock.uptimeMillis()
        if (now-start >= duration) advance()
        val t = (now-start).coerceAtLeast(0).toFloat()
        if (phase == Phase.WALK || phase == Phase.CARRY || phase == Phase.CLIMB || phase == Phase.DESCEND) {
            val step = (t / 345f).toInt()
            if (step != lastStep) {
                if (lastStep >= 0) sound?.play(if (step % 2 == 0) "step0" else "step1")
                lastStep = step
            }
        }
        val u = t/duration
        clipped = false
        position(t,u)
        if (now >= lightCheck) {
            val hour = LocalTime.now().hour
            night = hour < 6 || hour >= 20
            tint = when {
                night -> 0x38182962
                hour in 6..8 || hour in 16..19 -> 0x26ff922a
                else -> Color.TRANSPARENT
            }
            lightCheck = now + 60000
        }
        canvas.save()
        canvas.scale(width/SIDE,height/SIDE)
        canvas.drawBitmap(backgroundImage!!,null,bounds,bitmapPaint)
        canvas.drawColor(tint)
        with(fx) {
            when (phase) {
                Phase.SLEEP -> canvas.sleepLight(key,t)
                Phase.WAIT, Phase.CRAFT -> canvas.craft(key,t,u)
                Phase.STAGE -> canvas.stage(key,t,u)
                Phase.WINDOW, Phase.SCOUT, Phase.HOP -> canvas.window(key,t,night,phase == Phase.SCOUT)
                else -> Unit
            }
        }

        canvas.save()
        if (clipped) canvas.clipOutPath(cover)
        canvas.translate(px,py)
        canvas.scale(scale*UNIT,scale*UNIT)
        if (!clipped && phase != Phase.CLIMB && phase != Phase.DESCEND) fx.shadow(canvas)
        val index = frame(t,u,now)
        if (index in 16..39 && (phase == Phase.SETTLE || phase == Phase.WALK && targetX < fromX)) canvas.scale(-1f,1f)
        canvas.rotate(angle,0f,if (key == "milk_egg") -80f else 0f)
        if (phase == Phase.PICKUP) {
            val dip = sin(PI_F*u)
            canvas.skew(.16f*dip,0f)
            canvas.scale(1+.08f*dip,1-.27f*dip)
        } else if (phase == Phase.CRAFT && key == "milk_dog") {
            val beat = sin(PI_F*t/420)
            val bite = beat*beat
            canvas.skew(ease(min(t,duration-t)/260)*(.12f+.28f*bite),0f)
            canvas.scale(1+.05f*bite,1-.33f*bite)
        }
        val danceFrame = if (frog && phase == Phase.STAGE) ((t / 23000f) * 460f).toInt().coerceIn(0, 459) else -1
        val danceSheet = if (danceFrame >= 0) danceSheets[danceFrame / 100] else null
        if (danceSheet != null) {
            val local = danceFrame % 100
            val left = local % 10 * 256
            val top = local / 10 * 272
            src.set(left, top, left + 256, top + 272)
            canvas.drawBitmap(danceSheet, src, cell, bitmapPaint)
        } else {
            val sprites = if (index < 60) spritesA else spritesB
            val local = if (index < 60) index else index - 60
            val left = local % 10 * 320
            val top = local / 10 * 340
            src.set(left, top, left + 320, top + 340)
            canvas.drawBitmap(sprites, src, cell, bitmapPaint)
        }
        canvas.restore()

        with(fx) {
            if (frog) when (phase) {
                Phase.PICKUP -> canvas.basketball(px,py,scale*UNIT,ease((t-270)/490),-1f)
                Phase.CARRY -> canvas.basketball(px,py,scale*UNIT,1f,-1f)
                Phase.STAGE -> when {
                    t < 11000f -> Unit
                    t <= 12550f -> canvas.basketball(px,py,scale*UNIT,0f,t-11000f)
                    else -> canvas.basketball(px,py,scale*UNIT,0f,-1f)
                }
                else -> canvas.basketball(px,py,scale*UNIT,0f,-1f)
            }
            when (phase) {
                Phase.IDLE -> room.spots.forEachIndexed { i, spot -> canvas.marker(spot,t,i) }
                Phase.SLEEP -> canvas.symbols("Zzz",px+85,py-155*scale*UNIT,t,104f,CREAM)
                Phase.PET, Phase.WAVE -> {
                    canvas.speech(line,px,py-208*scale*UNIT)
                    canvas.symbols(if (phase == Phase.PET) "♥✦♥" else "✦✦",px+118*scale,py-166,t,122f,0xffff7387.toInt())
                }
                Phase.STAGE -> if (key == "soy_milk") canvas.speech("本小姐就是豆奶啦",245f,560f)
                else -> Unit
            }
        }
        canvas.restore()
        if (isAttachedToWindow && visible && isShown) postInvalidateOnAnimation()
    }
}

private class RoomEffects {
    private val brush = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        textAlign = Paint.Align.CENTER
        typeface = Typeface.DEFAULT_BOLD
        strokeCap = Paint.Cap.ROUND
    }
    private val path = Path()
    private val gold = 0xffffdf74.toInt()
    private val aqua = 0xff98fbff.toInt()
    private val shadowShader = RadialGradient(0f,0f,93f,0x622c2b0d,0x002c2b0d,Shader.TileMode.CLAMP)
    private val tennis = RadialGradient(-13f,-16f,58f,
        intArrayOf(0xfffffca6.toInt(),0xffd7e736.toInt(),0xff97ad22.toInt()),floatArrayOf(0f,.63f,1f),Shader.TileMode.CLAMP)
    private val cone = LinearGradient(365f,0f,135f,950f,
        intArrayOf(0x23fff499,0x58ffa0a8,0x76ffda7c),null,Shader.TileMode.CLAMP)
    private val lights = mutableMapOf<Int,RadialGradient>()
    private fun paint(color: Int, width: Float = 0f, alpha: Float = 1f): Paint {
        brush.shader = null
        brush.color = color
        brush.alpha = (Color.alpha(color)*alpha).toInt().coerceIn(0,255)
        brush.style = if (width > 0) Paint.Style.STROKE else Paint.Style.FILL
        brush.strokeWidth = width
        return brush
    }

    fun shadow(c: Canvas) {
        c.save()
        c.scale(1f,.19f)
        c.drawCircle(0f,0f,93f,paint(Color.WHITE).apply { shader = shadowShader })
        c.restore()
    }

    private fun Canvas.glow(x: Float, y: Float, r: Float, color: Int, alpha: Float = .7f) {
        val gradient = lights.getOrPut(color) { RadialGradient(0f,0f,1f,color,color and 0xffffff,Shader.TileMode.CLAMP) }
        save()
        translate(x,y)
        scale(r,r)
        drawCircle(0f,0f,1f,paint(Color.WHITE,alpha=alpha).apply { shader = gradient })
        restore()
    }

    private fun Canvas.star(x: Float, y: Float, r: Float, color: Int = gold, alpha: Float = 1f) {
        path.rewind()
        path.moveTo(x,y-r)
        path.quadTo(x,y,x+r*.75f,y)
        path.quadTo(x,y,x,y+r)
        path.quadTo(x,y,x-r*.75f,y)
        path.quadTo(x,y,x,y-r)
        drawPath(path,paint(color,alpha=alpha))
    }

    fun Canvas.marker(spot: Spot, t: Float, i: Int) {
        val pulse = sin(t/520+i)
        val x = spot.x.toFloat()
        val y = spot.y.toFloat()
        val r = 42f + 6f * pulse
        drawCircle(x, y, r, paint(0x66FFE066.toInt(), 12f, .52f + .24f * pulse))
        drawCircle(x, y, r, paint(0xFFFFE57F.toInt(), 5f, .76f + .20f * pulse))
    }

    fun Canvas.speech(text: String, x: Float, y: Float) {
        brush.textSize = 51f
        val half = brush.measureText(text)/2+33
        val cx = x.coerceIn(half+12,SIDE-half-12)
        val cy = y.coerceIn(105f,1130f)
        drawRoundRect(cx-half,cy-52,cx+half,cy+48,42f,42f,paint(CREAM))
        drawRoundRect(cx-half,cy-52,cx+half,cy+48,42f,42f,paint(CREAM_BORDER,4f))
        drawText(text,cx,cy+16,paint(BRAND_DARK))
    }

    fun Canvas.symbols(chars: String, x: Float, y: Float, t: Float, rise: Float, color: Int) {
        for (i in chars.indices) {
            val v = (t/1730+i.toFloat()/chars.length)%1
            val cx = (x+43*sin(v*5+i)).coerceIn(36f,1218f)
            val cy = max(65f,y-rise*v)
            brush.textSize = 46+19*v
            drawText(chars,i,i+1,cx,cy,paint(BRAND_DARK,6f,.55f*sin(PI_F*v)))
            drawText(chars,i,i+1,cx,cy,paint(color,alpha=sin(PI_F*v)))
        }
    }

    fun Canvas.sleepLight(key: String,t: Float) {
        when (key) {
            "milk_egg" -> glow(265f,561f,198f,gold)
            "milk_dog" -> glow(302f,641f,146f,gold)
            "milk_capy" -> {
                glow(325f,626f,224f,0xffffdefb.toInt(),.65f+.13f*sin(t/630))
                bubbles(t,394f,620f,225f,6)
            }
            "milk_mouse" -> {
                glow(86f,682f,151+9*sin(t/85),0xffff971f.toInt(),.66f+.13f*sin(t/71))
                glow(86f,682f,62+5*sin(t/137),gold)
            }
            "soy_milk" -> glow(376f,405f,195+14*sin(t/490),gold)
        }
    }

    fun Canvas.basketball(x: Float,y: Float,s: Float,lift: Float,elapsed: Float) {
        var bx = mix(98f,x-51*s,lift)
        var by = mix(757f,y-75*s,lift)
        var r = mix(51f,20*s,lift)
        var angle = -24f
        var ground = by+r
        if (elapsed in 0f..1550f) {
            val u = elapsed/1550
            val v = u*(2-u)
            bx = mix(x-113*s,98f,v)
            r = mix(20*s,51f,v)
            ground = mix(y,808f,v)
            fun bounce(start: Int,ms: Int,h: Int): Float {
                val f = (elapsed-start)/ms
                return h*4*f*(1-f)
            }
            by = ground-r-s*when {
                elapsed < 730 -> 189*(1-elapsed*elapsed/(730*730))
                elapsed < 1150 -> bounce(730,420,55)
                elapsed < 1410 -> bounce(1150,260,19)
                else -> bounce(1410,140,6)
            }
            angle -= 354*v
        }
        if (lift == 0f) drawOval(bx-r,ground-8,bx+r,ground+8,paint(0x4046270a))
        save()
        translate(bx,by)
        rotate(angle)
        drawCircle(0f,0f,r,paint(0xffee8437.toInt()))
        val seam = paint(0xff753c23.toInt(),4f)
        drawCircle(0f,0f,r,seam)
        drawLine(-r,0f,r,0f,seam)
        drawLine(0f,-r,0f,r,seam)
        repeat(2) {
            rotate(180f)
            path.rewind()
            path.moveTo(-.76f*r,-.65f*r)
            path.quadTo(.12f*r,0f,-.76f*r,.65f*r)
            drawPath(path,seam)
        }
        restore()
    }

    private fun Canvas.monitor(t: Float) {
        glow(287f,455f,144f,aqua,.35f)
        save()
        path.rewind()
        path.addRoundRect(222f,404f,354f,506f,28f,28f,Path.Direction.CW)
        clipPath(path)
        drawColor(0xff153d41.toInt())
        glow(288f,450f,80f,0xff387977.toInt(),1f)
        repeat(7) { drawCircle(227f+it*41%115,419f+it*17%32,2f,paint(aqua)) }
        val v = t%750/750
        repeat(4) {
            val cx = 257+(it-v)*48
            drawOval(cx-16,472f,cx+16,482f,paint(0xff92db79.toInt()))
            drawLine(cx-11,487f,cx+11,487f,paint(aqua,2f))
        }
        translate(257f,473-132*v*(1-v))
        drawRoundRect(-10f,-22f,10f,0f,9f,8f,paint(gold))
        repeat(2) {
            drawCircle(-5f+10*it,-19f,5f,paint(gold))
            drawCircle(-5f+10*it,-17f,2f,paint(BRAND_DARK))
        }
        restore()
    }


    private fun Canvas.bubbles(t: Float,x: Float,y: Float,h: Float,count: Int) {
        repeat(count) { i ->
            val v = (t/2200+i*.37f)%1
            val cx = x+54*sin(7*v+i*23)
            val cy = y-h*v
            val r = 7+12*v+i%5
            drawCircle(cx,cy,r,paint(0x41bfffff))
            drawArc(cx-r,cy-r,cx+r,cy+r,40f,180f,false,paint(aqua,3f))
            drawArc(cx-r,cy-r,cx+r,cy+r,220f,180f,false,paint(0xffffd2ed.toInt(),3f))
            drawCircle(cx-r*.4f,cy-r*.45f,3f,paint(Color.WHITE))
        }
    }

    private fun Canvas.crumbs(t: Float,x: Float,y: Float,cheese: Boolean) {
        repeat(12) { i ->
            val v = (t/840+i*.23f)%1
            val cx = x+(i-6)*23*v
            val cy = y-4*v*(1-v)*(52+i*37%88)+36*v
            if (i%3 == 0) star(cx,cy,20*sin(PI_F*v),CREAM)
            else if (cheese) drawRoundRect(cx-9,cy-6,cx+9,cy+6,3f,3f,paint(gold))
            else drawCircle(cx,cy,8f,paint(0xffac5b24.toInt()))
        }
    }

    fun Canvas.craft(key: String,t: Float,u: Float) {
        when (key) {
            "milk_frog" -> monitor(t)
            "milk_egg" -> {
                glow(639f,526f,155f,0xffffa016.toInt())
                drawRoundRect(582f,488f,696f,566f,14f,14f,paint(0x77ffca55))
                repeat(3) {
                    val v = (t/1350+it*.33f)%1
                    val x = 594f+42*it
                    val y = 486-v*118
                    path.rewind()
                    path.moveTo(x,y)
                    path.cubicTo(x-48,y-29,x+48,y-53,x,y-87)
                    drawPath(path,paint(CREAM,8f,sin(PI_F*v)))
                }
            }
            "milk_dog" -> crumbs(t,557f,692f,false)
            "milk_mouse" -> crumbs(t,651f,603f,true)
            "milk_capy" -> {
                glow(596f,540f,134+24*sin(t/300),aqua)
                glow(596f,540f,58f,Color.WHITE)
                bubbles(t,596f,516f,216f,11)
            }
            "soy_milk" -> {
                repeat(3) {
                    val v = (u*4800/1800+it/3f)%1
                    drawCircle(625f,455f,52+109*v,paint(gold,5f,sin(PI_F*v)))
                }
                symbols("♪♫♪♫",624f,438f,t,109f,gold)
            }
        }
    }

    private fun Canvas.tennisBall(u: Float) {
        val arc = 3*u%1
        val h = 4*arc*(1-arc)*(320-170*u)
        val cx = 476+207*sin(PI_F*u)
        val radius = 48-h*.065f
        val stretch = 1+.14f*abs(2*arc-1)-.42f*max(0f,1-14*min(arc,1-arc))
        drawOval(cx-radius,881f,cx+radius,903f,paint(0x625e3812,alpha=1-h/410))
        save()
        translate(cx,892-h-39*stretch)
        scale(1/stretch,stretch)
        rotate(720*u)
        drawCircle(0f,0f,39f,paint(Color.WHITE).apply { shader = tennis })
        drawCircle(0f,0f,39f,paint(0xff9ca321.toInt(),2f))
        repeat(2) {
            rotate(180f)
            path.rewind()
            path.moveTo(29f,-24f)
            path.cubicTo(8f,-16f,8f,16f,29f,24f)
            drawPath(path,paint(CREAM,5f))
        }
        restore()
    }

    fun Canvas.stage(key: String,t: Float,u: Float) {
        when (key) {
            "milk_egg" -> {
                save()
                translate(104f,751f)
                rotate(23*sin(t/168))
                repeat(2) {
                    val r = 86f+it*22
                    drawArc(-r,-r-9,r,r+9,-27f,54f,false,paint(gold,7f))
                    drawArc(-r,-r-9,r,r+9,153f,54f,false,paint(gold,7f))
                }
                restore()
            }
            "milk_dog" -> tennisBall(u)
            "milk_capy" -> {
                val v = t%710/710
                val r = 40+67*v
                drawOval(136-r,820-r*.23f,136+r,820+r*.23f,paint(Color.WHITE,5f,1-v))
                repeat(12) {
                    val f = (v+it*.31f)%1
                    val cx = 182+(it-6)*24*f
                    val cy = 840-4*f*(1-f)*(66+it*43%132)
                    drawOval(cx-6,cy-11,cx+6,cy+11,paint(aqua))
                    drawOval(cx-6,cy-11,cx+6,cy+11,paint(Color.WHITE,2f))
                }
            }
            "milk_mouse" -> {
                repeat(3) {
                    drawArc(82f,731f,305f,966f,it*120+t*.43f,59f,false,paint(gold,9f))
                }
                repeat(10) {
                    val f = (t/450+it*.31f)%1
                    val cx = 165-119*f
                    val cy = 755f+it*22
                    drawLine(cx,cy,cx-40,cy,paint(CREAM,5f,1-f))
                    star(302+45*f,cy,16*sin(PI_F*f))
                }
            }
            "soy_milk" -> {
                path.rewind()
                path.moveTo(352f,0f)
                path.lineTo(-38f,935f)
                path.quadTo(111f,1020f,306f,935f)
                path.lineTo(414f,0f)
                drawPath(path,paint(Color.WHITE).apply { shader = cone })
                glow(127f,930f,180f,0xffff9093.toInt())
            }
        }
    }

    private fun Canvas.beam(x: Float,y: Float,end: Float,bottom: Float,color: Int) {
        path.rewind()
        path.moveTo(x,y)
        path.lineTo(x+22,y)
        path.lineTo(end+84,bottom)
        path.lineTo(end-84,bottom)
        drawPath(path,paint(color,alpha=.18f))
    }

    fun Canvas.window(key: String,t: Float,night: Boolean,scout: Boolean) {
        save()
        when (key) {
            "milk_frog" -> {
                repeat(4) {
                    val v = (t/1950+it*.25f)%1
                    val cx = 975f+it*49
                    val cy = 527f+it*32
                    val r = 12+56*v
                    drawOval(cx-r,cy-r*.25f,cx+r,cy+r*.25f,paint(aqua,4f,1-v))
                }
                if (night) repeat(14) {
                    val cx = 923+it*67%217+23*sin(t/690+it)
                    val cy = 225+it*83%390+30*sin(t/560+it*13)
                    glow(cx,cy,33f,gold,.65f+.35f*sin(t/319+it))
                    drawCircle(cx,cy,5f,paint(CREAM))
                }
            }
            "milk_egg", "milk_dog" -> {
                glow(1045f,295f,180f,gold)
                repeat(3) { beam(978f+it*68,189f,798+it*144+46*sin(t/950),805f,gold) }
                if (key == "milk_egg") repeat(12) {
                    val v = (t/2400+it*.27f)%1
                    star(885+it*77%277+23*sin(v*6),275+420*v,23*sin(PI_F*v))
                } else {
                    translate(1086+49*sin(t/470),509+102*sin(t/565)+16*sin(t/110))
                    glow(0f,0f,103f,gold)
                    scale(.65f+.32f*sin(t/68),1f)
                    repeat(2) {
                        scale(-1f,1f)
                        drawOval(0f,-39f,48f,8f,paint(gold))
                        drawOval(0f,-3f,31f,29f,paint(0xffff995a.toInt()))
                        drawCircle(31f,-21f,8f,paint(CREAM))
                    }
                    drawLine(0f,-19f,0f,20f,paint(INK,7f))
                }
            }
            "milk_capy" -> {
                clipRect(885f,105f,1254f,695f)
                repeat(4) { beam(960f+it*76,105f,865+it*102+59*sin(t/730),695f,aqua) }
                bubbles(t,1170f,668f,474f,9)
                repeat(5) {
                    save()
                    translate(845+(t*.105f+it*103)%467,256+it*53+16*sin(t/360+it))
                    val body = paint(if (it%2 == 0) gold else aqua)
                    drawOval(-27f,-13f,27f,13f,body)
                    path.rewind()
                    path.moveTo(-19f,0f)
                    path.lineTo(-44f,-15f)
                    path.lineTo(-44f,15f)
                    drawPath(path,body)
                    drawCircle(16f,-2f,3f,paint(BRAND_DARK))
                    restore()
                }
            }
            "milk_mouse" -> {
                repeat(30) {
                    val v = (t/3300+it*.17f)%1
                    drawCircle(860+it*47%302+19*sin(t/530+it),716-335*v,3f+it%4,paint(gold,alpha=sin(PI_F*v)))
                }
                speech(if (scout) "!" else "?",1080f,573+9*sin(t/168))
            }
            "soy_milk" -> {
                clipRect(895f,108f,1205f,735f)
                repeat(2) {
                    beam(934f+it*170,644f,1050+200*sin(t/1050+it*3),110f,CREAM)
                    val v = (t/2100+it*.5f)%1
                    val cx = 1220-380*v
                    val cy = 158+it*88+177*v
                    drawLine(cx,cy,cx+95,cy-44,paint(CREAM,4f,1-v))
                    star(cx,cy,17f)
                }
                repeat(42) {
                    val cx = 913f+it*41%267
                    val cy = 434f+it*59%230
                    val light = .55f+.45f*sin(t/350+it*12)
                    glow(cx,cy,17f,gold,light)
                    drawRect(cx-4,cy-7,cx+4,cy+7,paint(gold,alpha=light))
                }
            }
        }
        restore()
    }
}

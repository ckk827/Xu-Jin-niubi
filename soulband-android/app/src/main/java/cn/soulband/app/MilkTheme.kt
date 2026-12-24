package cn.soulband.app

import android.content.Context
import android.graphics.*
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.content.res.ColorStateList
import android.os.Build
import android.util.LruCache
import android.view.*
import android.widget.*
import org.json.*

internal val BG = 0xFFF8F7EF.toInt()
internal val CARD = Color.WHITE
internal val CARD_STROKE = 0xFFEAE7D8.toInt()
internal val BRAND = 0xFF21594C.toInt()
internal val BRAND_DARK = 0xFF164638.toInt()
internal val BRAND_SOFT = 0xFFE4F3E9.toInt()
internal val BRAND_LINE = 0xFFC8E4D5.toInt()
internal val BUTTER = 0xFFFFEDAC.toInt()
internal val CREAM = 0xFFFFF9EC.toInt()
internal val CREAM_BORDER = 0xFFF0E4C9.toInt()
internal val INK = 0xFF243D36.toInt()
internal val INK2 = 0xFF42594D.toInt()
internal val MUTED = 0xFF627368.toInt()
internal val DANGER = 0xFFB84239.toInt()
internal val DANGER_SOFT = 0xFFFBE6E5.toInt()

internal data class Pet(val key: String, val name: String, val greeting: String, val taps: List<String>) {
    val title get() = "${name}的小屋"
}

// Openings mirror frog_chat.CHARACTER_OPENINGS.
internal val pets = listOf(
    Pet("milk_frog", "奶蛙", "我在呢。今天过得怎么样？", listOf("呱，分你一片小荷叶。", "坐近一点，听听雨声吧。", "今天也接住你啦！")),
    Pet("milk_egg", "奶蛋", "咕噜……我滚过来啦。今天累不累呀？", listOf("咦，谁在敲蛋壳？", "咕噜，滚进你手心！", "我先探个小脑袋～")),
    Pet("milk_dog", "奶狗", "你来啦！尾巴都要摇成小风扇了，今天过得开心吗？", listOf("汪！出门晒太阳吗？", "来，握爪！", "再摸摸耳朵嘛！")),
    Pet("milk_capy", "奶豚", "呼噜……浮上来冒个泡。今天过得还顺心吗？", listOf("一起泡个热水澡吧。", "嘘，橘子快睡着了。", "慢慢来，我等你。")),
    Pet("milk_mouse", "奶鼠", "吱！刚藏好小零食就听见你来了，今天有什么新鲜事？", listOf("吱，奶酪分你一半！", "胡须收到你的信号啦。", "小饼干藏哪儿了？")),
    Pet("soy_milk", "豆奶", "哼，本小姐可算等到你了。说吧，今天有啥好玩的事？", listOf("本小姐批准你再摸一下。", "哼，才没有想你呢。", "今天的甜度你说了算！"))
)

internal fun JSONObject.rows(key: String): List<JSONObject> {
    val list = optJSONArray(key) ?: return emptyList()
    return (0 until list.length()).mapNotNull { list.optJSONObject(it) }
}
internal fun JSONObject.strings(key: String): List<String> {
    val list = optJSONArray(key) ?: return emptyList()
    return (0 until list.length()).map { list.optString(it) }
}
internal fun json(vararg fields: Pair<String, Any>) = JSONObject().apply {
    fields.forEach { put(it.first, it.second) }
}

@Suppress("DEPRECATION")
internal fun View.safeInsets() {
    setOnApplyWindowInsetsListener { v, insets ->
        val bars = if (Build.VERSION.SDK_INT >= 30) {
            insets.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout() or WindowInsets.Type.ime())
        } else insets.systemWindowInsets
        v.setPadding(bars.left, bars.top, bars.right, bars.bottom)
        insets
    }
}

private val bitmaps = object : LruCache<String, Bitmap>(16 * 1024 * 1024) {
    override fun sizeOf(key: String, value: Bitmap) = value.byteCount + key.length * 2
}

internal fun squareAvatar(source: ImageDecoder.Source): Bitmap =
    ImageDecoder.decodeBitmap(source) { decoder, info, _ ->
        val w = info.size.width
        val h = info.size.height
        val side = minOf(w, h)
        require(maxOf(w, h) <= side * 20L) { "请使用比例更接近正方形的照片" }
        val width = (192L * w / side).toInt()
        val height = (192L * h / side).toInt()
        decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
        decoder.setTargetSize(width, height)
        val x = (width - 192) / 2
        val y = (height - 192) / 2
        decoder.crop = Rect(x, y, x + 192, y + 192)
    }

internal class MilkTheme(val ctx: Context) {
    fun dp(n: Int) = (n * ctx.resources.displayMetrics.density + .5f).toInt()
    fun shape(fill: Int, radius: Int = 20, border: Int = 0) = GradientDrawable().apply {
        cornerRadius = dp(radius).toFloat()
        setColor(fill)
        if (border != 0) setStroke(dp(1), border)
    }
    fun View.pad(x: Int, y: Int = x) = setPadding(dp(x), dp(y), dp(x), dp(y))
    fun flex() = LinearLayout.LayoutParams(0, -2, 1f)
    fun LinearLayout.spaced(params: LinearLayout.LayoutParams = flex()) = params.apply {
        if (childCount > 0) marginStart = dp(8)
    }
    fun row() = LinearLayout(ctx).apply { gravity = Gravity.CENTER_VERTICAL }
    fun column() = LinearLayout(ctx).apply { orientation = LinearLayout.VERTICAL }
    fun LinearLayout.add(child: View, gap: Int = 8, full: Boolean = true) {
        addView(child, LinearLayout.LayoutParams(if (full) -1 else -2, -2).apply {
            if (childCount > 0) topMargin = dp(gap)
        })
    }
    fun LinearLayout.card(title: String = "", fill: Int = CARD, border: Int = CARD_STROKE) = column().also {
        it.background = shape(fill, 20, border)
        it.pad(16)
        if (title.isNotEmpty()) it.add(label(title, 18, INK, true))
        add(it, 14)
    }
    fun label(value: String, size: Int = 14, color: Int = INK2, bold: Boolean = false) = TextView(ctx).apply {
        text = value
        textSize = size.toFloat()
        setTextColor(color)
        if (bold) setTypeface(null, Typeface.BOLD)
        setLineSpacing(dp(2).toFloat(), 1f)
    }
    fun badge(value: String, fill: Int = BRAND_SOFT, color: Int = BRAND) = label(value, 12, color, true).apply {
        pad(10, 5)
        background = shape(fill, 40)
    }
    fun pill(value: String, fill: Int = BRAND_SOFT, click: () -> Unit) = Button(ctx).apply {
        text = value
        isAllCaps = false
        textSize = 14f
        minWidth = 0
        minimumWidth = 0
        minHeight = 0
        minimumHeight = 0
        stateListAnimator = null
        elevation = 0f
        letterSpacing = 0f
        pad(10, 8)
        setTextColor(when (fill) { BRAND -> CARD; DANGER_SOFT -> DANGER; else -> BRAND_DARK })
        background = RippleDrawable(ColorStateList.valueOf(0x24000000),
            shape(fill, 40, if (fill == BRAND_SOFT) BRAND_LINE else 0), null)
        setOnClickListener { click() }
    }
    fun field(title: String, value: String = "") = EditText(ctx).apply {
        hint = title
        contentDescription = title
        textSize = 15f
        setTextColor(INK)
        setHintTextColor(MUTED)
        setSingleLine()
        setText(value)
        pad(12, 10)
        minHeight = dp(48)
        background = shape(CREAM, 16, CREAM_BORDER)
    }
    private fun bitmap(file: String) = bitmaps.get(file) ?: runCatching {
        ctx.assets.open("milk/$file").use { BitmapFactory.decodeStream(it) }
    }.getOrNull()?.also { bitmaps.put(file, it) }

    fun picture(file: String) = ImageView(ctx).apply { setImageBitmap(bitmap(file)) }
    private val loading = mutableMapOf<String, MutableList<ImageView>>()

    fun avatar(key: String, name: String, size: Int = 36): View {
        val allowed = key == "big" || key == "little" || pets.any { it.key == key }
        val legacy = key.startsWith("custom:") && ctx is MainActivity
        val cacheKey = if (legacy) Store.get(ctx, "base") + "/" + key else key
        val image = when {
            legacy -> bitmaps.get(cacheKey)
            allowed -> bitmap("avatar_$key.jpg")
            key.startsWith("data:image/") && key.length <= 1_000_000 && key.contains(";base64,") ->
                bitmaps.get(key) ?: runCatching {
                    val bytes = android.util.Base64.decode(key.substringAfter(','), android.util.Base64.DEFAULT)
                    squareAvatar(ImageDecoder.createSource(java.nio.ByteBuffer.wrap(bytes)))
                }.getOrNull()?.also { bitmaps.put(key, it) }
            else -> null
        }
        val view = if (image != null || legacy) ImageView(ctx).apply {
            scaleType = ImageView.ScaleType.CENTER_CROP
            setImageBitmap(image)
            if (image == null && ctx is MainActivity) {
                val pending = loading.getOrPut(cacheKey) { mutableListOf() }
                pending.add(this)
                if (pending.size == 1) ctx.fetchAvatar(key.removePrefix("custom:")) { result ->
                    val targets = loading.remove(cacheKey)
                    if (result != null) {
                        bitmaps.put(cacheKey, result)
                        targets?.forEach { it.setImageBitmap(result) }
                    }
                }
            }
        } else label(name.take(1), 16, BRAND_DARK, true).apply { gravity = Gravity.CENTER }
        return view.apply {
            layoutParams = LinearLayout.LayoutParams(dp(size), dp(size)).apply { marginEnd = dp(10) }
            background = shape(if (name.hashCode() % 2 == 0) BUTTER else BRAND_SOFT, size)
            clipToOutline = true
        }
    }
}

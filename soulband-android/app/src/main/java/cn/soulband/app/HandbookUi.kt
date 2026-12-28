package cn.soulband.app

import android.app.AlertDialog
import android.content.res.ColorStateList
import android.graphics.Outline
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.view.View
import android.view.ViewOutlineProvider
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView

internal fun MilkTheme.petPortrait(pet: Pet) =
    picture(if (pet.key == "milk_frog") "avatar_little.jpg" else "avatar_${pet.key}.jpg").apply {
        scaleType = ImageView.ScaleType.CENTER_CROP
        outlineProvider = object : ViewOutlineProvider() {
            override fun getOutline(view: View, outline: Outline) {
                outline.setOval(0, 0, view.width, view.height)
            }
        }
        clipToOutline = true
    }

private val PAPER = 0xFFFFFBF0.toInt()
private val PARCHMENT = 0xFFFFF8DC.toInt()
private val GOLD_LINE = 0xFFE5CFA0.toInt()
private val BROWN = 0xFF714C1C.toInt()

private val Pet.handbookTitle get() = "${name}修炼手册"
private fun MilkTheme.bookArt(pet: Pet) = picture("reading_${pet.key}.webp")

// Offline quests can retain the previous pet's name from the last sync.
private val questPet = Regex(pets.joinToString("|", prefix = "伙伴|") { Regex.escape(it.name) })

internal fun MilkTheme.handbookEntry(pet: Pet, open: () -> Unit) = row().apply {
    background = RippleDrawable(ColorStateList.valueOf(0x20714C1C), shape(PAPER, 40, GOLD_LINE), null)
    minimumHeight = dp(48)
    pad(12, 6)
    addView(bookArt(pet), dp(26), dp(26))
    addView(label(pet.handbookTitle, 14, BRAND_DARK, true), spaced(LinearLayout.LayoutParams(-2, -2)))
    isFocusable = true
    setOnClickListener { open() }
}

private fun questTab(key: String) = when (key.removePrefix("weekly_")) {
    "play", "chat" -> 1
    "agreement", "covenant" -> 2
    "duty", "affairs", "task" -> 3
    else -> 4
}

internal fun MainActivity.openHandbook() = with(ui) {
    val pet = activePet
    val growth = OfflineStore.handbookGrowth(state, !connected)
    val info = growth.rows("characters").find { it.optString("key") == pet.key } ?: growth
    val xp = info.optInt("xp", growth.optInt("xp"))
    val level = info.optInt("level", growth.optInt("level", 1)).coerceIn(1, 4)
    val start = info.optInt("level_start", growth.optInt("level_start", levelThresholds[level - 1]))
    val next = info.optInt("next_level", growth.optInt("next_level", levelThresholds.getOrNull(level) ?: 0))
    val full = level == 4 || next <= start
    val fraction = if (full) 1f else ((xp - start).toFloat() / (next - start)).coerceIn(0f, 1f)
    val body = column().apply {
        setPadding(dp(18), dp(14), dp(12), dp(16))
    }
    val pages = ScrollView(ctx).apply {
        background = shape(PAPER, 16, GOLD_LINE).apply {
            orientation = GradientDrawable.Orientation.LEFT_RIGHT
            setColors(intArrayOf(GOLD_LINE, PAPER, PAPER), floatArrayOf(0f, .06f, 1f))
        }
        clipToOutline = true
        addView(body)
    }
    val dialog = AlertDialog.Builder(ctx).setView(pages).create()
    val summary = body.card(fill = PARCHMENT, border = GOLD_LINE).apply { pad(12) }
    summary.add(row().apply {
        addView(bookArt(pet), dp(56), dp(56))
        addView(column().apply {
            add(label(pet.handbookTitle, 18, BRAND_DARK, true))
            add(label("陪${pet.name}一起完成每日小事，攒经验解锁更多奶家伙伴", 12, BROWN), 3)
        }, spaced())
    })
    summary.add(row().apply {
        addView(badge("Lv.$level", BRAND, PAPER))
        val progress = if (full) "$xp XP · 已满级" else "$xp / $next XP · 还差 ${next - xp} 经验"
        addView(label(progress, 12, BROWN, true), spaced())
    }, 12)
    summary.add(row().apply {
        weightSum = 1f
        background = shape(0xFFEFE2BF.toInt(), 6)
        addView(View(ctx).apply {
            background = shape(BRAND, 6).apply {
                orientation = GradientDrawable.Orientation.LEFT_RIGHT
                colors = intArrayOf(0xFF479570.toInt(), 0xFFE4B649.toInt())
            }
        }, LinearLayout.LayoutParams(0, dp(8), fraction))
    })

    for ((period, heading) in listOf("daily" to "每日修炼", "weekly" to "每周修炼", "starter" to "新手修炼")) {
        val quests = growth.rows(period).toMutableList()
        if (period == "starter" && quests.none { it.optString("key") == "connection" }) {
            val available = growth.optJSONObject("available")
            quests.add(json("key" to "connection", "title" to "体验成员联机（云端/局域网）",
                "xp" to 20, "done" to (available != null && !available.has("connection"))))
        }
        if (quests.isEmpty()) continue
        body.add(row().apply {
            addView(label(heading, 17, BRAND, true))
            addView(View(ctx).apply { setBackgroundColor(GOLD_LINE) },
                spaced(LinearLayout.LayoutParams(0, dp(1), 1f)))
        }, 18)
        for (quest in quests) {
            val target = quest.optInt("target", 1)
            val count = if (target > 1) "  ${quest.optInt("count")}/$target" else ""
            val title = quest.optString("title").replace(questPet, pet.name)
            body.add(row().apply {
                background = shape(PAPER, 14, GOLD_LINE)
                pad(12, 10)
                addView(column().apply {
                    add(label(title + count, 14, INK, true))
                    add(badge("+${quest.optInt("xp")} XP", 0xFFFFE39A.toInt(), BROWN), 5, false)
                }, flex().apply { marginEnd = dp(8) })
                if (quest.optString("key") == "connection") setOnClickListener {
                    dialog.dismiss()
                    navigateToQuest(4, connection = true)
                }
                if (quest.optBoolean("done")) {
                    addView(badge("✓ 已完成", BRAND_SOFT, BRAND))
                } else {
                    addView(pill("去完成", BUTTER) {
                        dialog.dismiss()
                        val key = quest.optString("key")
                        navigateToQuest(questTab(key), connection = key == "connection")
                    })
                }
            })
        }
    }
    body.add(pill("关闭", BRAND) { dialog.dismiss() }, 14)
    dialog.window?.setBackgroundDrawable(shape(PAPER, 16))
    dialog.show()
}

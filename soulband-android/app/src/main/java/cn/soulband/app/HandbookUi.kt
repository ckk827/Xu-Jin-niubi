package cn.soulband.app

import android.app.AlertDialog
import android.graphics.Outline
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
    val start = growth.optInt("level_start", levelThresholds[level - 1])
    val next = info.optInt("next_level", growth.optInt("next_level", levelThresholds.getOrNull(level) ?: 0))
    val full = level == 4 || next <= start
    val fraction = if (full) 1f else ((xp - start).toFloat() / (next - start)).coerceIn(0f, 1f)
    val body = column().apply { pad(16) }
    val dialog = AlertDialog.Builder(ctx).setView(ScrollView(ctx).apply { addView(body) }).create()
    body.add(label("${pet.name}修炼手册", 20, BRAND_DARK, true), 0)
    val summary = body.card()
    summary.add(row().apply {
        addView(petPortrait(pet), dp(52), dp(52))
        addView(column().apply {
            add(row().apply {
                addView(label(pet.name, 16, BRAND, true), flex())
                addView(badge("Lv.$level"))
            }, 0)
            add(label("累计 $xp 经验", 13), 3)
        }, spaced())
    }, 0)
    summary.add(row().apply {
        weightSum = 1f
        background = shape(BRAND_SOFT, 6)
        addView(View(ctx).apply { background = shape(0xFF48A579.toInt(), 6) },
            LinearLayout.LayoutParams(0, dp(8), fraction))
    })
    summary.add(label(if (full) "已满级" else "再得 ${next - xp} 经验升级", 12, MUTED), 4)

    for ((period, heading) in listOf("daily" to "每日任务", "weekly" to "每周任务", "starter" to "新手任务")) {
        val quests = growth.rows(period)
        if (quests.isEmpty()) continue
        val section = body.card(heading)
        for (quest in quests) {
            val target = quest.optInt("target", 1)
            val count = if (target > 1) "  ${quest.optInt("count")}/$target" else ""
            section.add(row().apply {
                addView(column().apply {
                    add(label(quest.optString("title") + count, 14, INK, true), 0)
                    add(badge("+${quest.optInt("xp")} XP", BUTTER, 0xFF795013.toInt()), 4, false)
                }, flex())
                if (quest.optBoolean("done")) addView(badge("已完成 ✓", BRAND_SOFT, BRAND))
                else addView(pill("去完成") {
                    dialog.dismiss()
                    navigateToQuest(questTab(quest.optString("key")))
                })
            }, 12)
        }
    }
    body.add(pill("关闭", BRAND) { dialog.dismiss() }, 14)
    dialog.window?.setBackgroundDrawable(shape(CREAM))
    dialog.show()
}

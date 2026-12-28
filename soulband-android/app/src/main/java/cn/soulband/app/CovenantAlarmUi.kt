package cn.soulband.app

import android.view.View
import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject
import java.time.LocalDate
import java.time.LocalTime

private const val ALARMS = "/covenant-alarms"
private val repeatNames = linkedMapOf("daily" to "每天", "weekdays" to "工作日", "weekends" to "周末",
    "once" to "仅一次", "custom" to "自定义")
private const val DAYS = "一二三四五六日"

private fun repeatLabel(alarm: JSONObject): String = when (val type = alarm.optString("repeat")) {
    "once" -> "仅一次 · ${alarm.optString("date")}"
    "custom" -> {
        val days = alarm.optJSONArray("weekdays") ?: JSONArray()
        "每周" + (0 until days.length()).mapNotNull { DAYS.getOrNull(days.optInt(it, -1)) }.joinToString("、")
    }
    else -> repeatNames[type] ?: type
}

internal fun MainActivity.covenantAlarms(page: LinearLayout) = with(ui) {
    val box = page.card("⏰ 公约定时广播提醒（可选）")
    if (!connected) box.add(label("离线新建的提醒仅保存在本机，联网后可发布到寝室。", 13, MUTED))
    for (alarm in state.rows("covenant_alarms")) {
        val id = alarm.getString("id")
        val draft = id.startsWith("local_")
        val enabled = alarm.optBoolean("enabled", true)
        box.add(row().apply {
            addView(label(alarm.optString("time"), 22, INK, true))
            addView(badge(repeatLabel(alarm)), spaced())
        }, 16)
        box.add(label(alarm.optString("message"), 15), 4)
        if (draft) box.add(badge("本机草稿", BUTTER), full = false)
        if (connected || draft) {
            box.add(row().apply {
                addView(pill(if (enabled) "已开启" else "已关闭", if (enabled) BRAND else BG) {
                    mutate("$ALARMS/$id/toggle", json("enabled" to !enabled), "PATCH")
                }, spaced())
                addView(pill("删除", DANGER_SOFT) {
                    confirm("确认删除这条定时提醒？") { mutate("$ALARMS/$id", method = "DELETE") }
                }, spaced())
            })
        } else box.add(label("联网后可更改寝室广播", 13, MUTED))
        if (draft && connected) box.add(pill("发布到寝室") {
            val body = JSONObject(alarm.toString()).apply { remove("id") }
            publishAlarm(id, body)
        })
    }
    box.add(pill("+ 新增定时提醒", BRAND) { newAlarm() }, 16)
}

private fun MainActivity.newAlarm() = with(ui) {
    val form = column().apply { pad(18) }
    val time = field("HH:MM", "23:00")
    val date = field("YYYY-MM-DD", LocalDate.now().toString())
    val message = field("输入广播内容（最多 200 字）").apply { setSingleLine(false); minLines = 2 }
    val repeats = column()
    val days = row()
    var repeat = "daily"
    val selected = sortedSetOf<Int>()
    fun redraw() {
        repeats.removeAllViews()
        repeatNames.entries.chunked(3).forEach { group ->
            repeats.add(row().apply {
                group.forEach { (key, title) ->
                    addView(pill(title, if (repeat == key) BRAND else BRAND_SOFT) {
                        repeat = key
                        redraw()
                    }.apply { pad(2, 9) }, spaced())
                }
            })
        }
        date.visibility = if (repeat == "once") View.VISIBLE else View.GONE
        days.visibility = if (repeat == "custom") View.VISIBLE else View.GONE
        days.removeAllViews()
        for (day in listOf(6, 0, 1, 2, 3, 4, 5)) {
            days.addView(pill(DAYS[day].toString(), if (day in selected) BRAND else BG) {
                if (!selected.add(day)) selected.remove(day)
                redraw()
            }.apply { pad(0, 9) }, days.spaced())
        }
    }
    form.add(label("时间（HH:MM）", 14, INK, true))
    form.add(time)
    form.add(label("重复", 14, INK, true))
    form.add(repeats, 0)
    form.add(date)
    form.add(days)
    form.add(message)
    redraw()
    val dialog = modal("新增定时提醒", form)
    form.add(pill("保存", BRAND) {
        val at = time.text.toString().trim()
        val once = if (repeat == "once") date.text.toString().trim() else ""
        val text = message.text.toString().trim()
        when {
            at.length != 5 || runCatching { LocalTime.parse(at) }.isFailure -> toast("请输入有效时间，例如 23:00")
            repeat == "once" && (once.length != 10 || runCatching { LocalDate.parse(once) }.isFailure) ->
                toast("请输入有效日期（YYYY-MM-DD）")
            repeat == "custom" && selected.isEmpty() -> toast("请至少选择一天")
            text.length > 200 -> toast("广播内容最多 200 字")
            else -> mutate(ALARMS, json("time" to at, "repeat" to repeat, "date" to once,
                "enabled" to true, "weekdays" to if (repeat == "custom") JSONArray(selected) else JSONArray(),
                "message" to text.ifBlank { "寝室公约定时提醒时间到了" })) { dialog.dismiss() }
        }
    })
}

package cn.soulband.app

import android.content.ClipData
import android.content.ClipboardManager
import android.text.InputType
import android.widget.LinearLayout
import org.json.JSONObject
import java.util.Locale

internal fun MainActivity.cloudRoomSection(parent: LinearLayout) = with(ui) {
    parent.add(label("云端寝室房间", 17, INK, true), 16)
    val box = column()
    parent.add(box)
    var busy = false

    fun load(action: String, body: JSONObject? = null) {
        if (busy) return
        busy = true
        request("/rooms/$action", body, failed = { error ->
            busy = false
            if (action == "mine") {
                box.removeAllViews()
                box.add(label(error, 13, DANGER))
                box.add(pill("重新加载房间") { load("mine") })
            } else toast(error)
        }) { room ->
            busy = false
            box.removeAllViews()
            val joined = room.optBoolean("in_room")
            if (joined) {
                box.add(label(room.optString("room_name"), 18, BRAND, true))
                room.rows("members").forEach { person ->
                    val name = person.optString("name")
                    box.add(row().apply {
                        addView(avatar(person.optString("avatar"), name))
                        addView(memberLabel(person, name), flex())
                        if (person.optBoolean("is_owner")) addView(badge("房主", BUTTER))
                    })
                }
                val code = if (room.isNull("room_code")) "" else room.optString("room_code")
                if (room.optBoolean("is_owner") && code.isNotBlank()) {
                    val card = box.card(fill = CREAM)
                    card.add(label("寝室房间号（仅房主可见）：$code", 19, BRAND, true))
                    card.add(row().apply {
                        addView(pill("复制房间号", BRAND) {
                            ctx.getSystemService(ClipboardManager::class.java)
                                .setPrimaryClip(ClipData.newPlainText("寝室房间号", code))
                            toast("房间号已复制")
                        }, spaced())
                        addView(pill("重置房间号") {
                            confirm("重置后旧房间号将失效，确认重置？") { load("reset-code", JSONObject()) }
                        }, spaced())
                    })
                } else box.add(label("寝室房间号仅房主可见"))
                box.add(pill("退出当前寝室", DANGER_SOFT) {
                    confirm("确认退出当前寝室？") { load("leave", JSONObject()) }
                })
            }
            fun switchRoom(title: String, action: () -> Unit) {
                if (joined) confirm("将退出当前寝室，确认$title？", action) else action()
            }
            val codeInput = field("输入 6 位房间号加入寝室").apply {
                inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_CHARACTERS
            }
            box.add(codeInput, 16)
            val join = if (joined) "加入其他寝室" else "加入寝室"
            box.add(pill(join, BRAND) {
                val code = codeInput.text.toString().trim().uppercase(Locale.ROOT)
                if (!code.matches(Regex("[A-Z0-9]{6}"))) toast("请输入 6 位字母或数字房间号")
                else switchRoom(join) { load("join", json("room_code" to code)) }
            })
            val nameInput = field("寝室名称（1–24 个字符）")
            box.add(nameInput, 16)
            val create = if (joined) "创建新寝室" else "创建寝室"
            box.add(pill(create) {
                val name = nameInput.text.toString().trim()
                if (name.length !in 1..24) toast("请输入 1–24 个字符的寝室名称")
                else switchRoom(create) { load("create", json("room_name" to name)) }
            })
        }
    }
    box.add(label("正在加载房间…"))
    load("mine")
}

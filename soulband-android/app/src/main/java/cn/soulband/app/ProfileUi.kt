package cn.soulband.app

import android.graphics.ColorMatrix
import android.graphics.ColorMatrixColorFilter
import android.view.Gravity
import android.widget.LinearLayout
import org.json.JSONObject

private fun JSONObject?.value(key: String) = if (this == null || isNull(key)) "" else optString(key)
private fun JSONObject?.titleText() = this?.optJSONObject("equipped_title").value("title")
    .ifBlank { value("title") }.ifBlank { value("equipped_title") }

private fun MilkTheme.titleBadge(title: String) = badge("✦ $title", BUTTER, 0xFF795013.toInt())

internal fun MilkTheme.memberLabel(person: JSONObject?, name: String) = column().apply {
    add(label(name, 14, INK))
    person.titleText().takeIf { it.isNotBlank() }?.let { add(titleBadge(it), 3, false) }
}

internal fun MainActivity.profileHero(page: LinearLayout, me: JSONObject?, identity: JSONObject?, connected: Boolean) = with(ui) {
    val nick = me.value("name").ifBlank { Store.get(ctx, "member_name") }.ifBlank { "宿伴访客" }
    val title = identity.titleText().ifBlank { me.titleText() }
    val hero = page.card(fill = CREAM, border = CREAM_BORDER)
    hero.add(row().apply {
        addView(avatar(me.value("avatar"), nick, 58))
        addView(column().apply {
            add(label(nick, 19, BRAND_DARK, true))
            identity.value("account").takeIf { it.isNotBlank() }?.let { add(label("账号：$it", 12, MUTED), 3) }
            if (title.isNotBlank()) add(titleBadge(title), 5, false)
        }, flex())
        addView(if (connected) badge("已连接") else badge("未连接", BG, MUTED))
    })
}

internal fun MainActivity.profilePicker(box: LinearLayout, me: JSONObject?) = with(ui) {
    if (actor == "m1") {
        val room = field("寝室名称", state.optString("room_name").ifBlank { "我们的寝室" })
        box.add(label("寝室名称", 13, BRAND, true))
        box.add(row().apply {
            addView(room, flex())
            addView(pill("保存", BRAND) {
                val name = room.text.toString().trim()
                if (name.codePointCount(0, name.length) !in 1..24) toast("寝室名称须为 1–24 个字符")
                else mutate("/room/name", json("name" to name), "PUT")
            }, spaced(LinearLayout.LayoutParams(-2, -2)))
        })
        box.add(label("昵称", 13, BRAND, true))
    }
    val current = me.value("avatar").ifBlank { "initial" }
    val nick = field("昵称", me.value("name"))
    fun save(key: String) {
        val name = nick.text.toString().trim()
        if (me == null) toast("请先连接寝室并同步资料")
        else if (name.isEmpty()) toast("昵称不能为空")
        else mutate("/profile", json("name" to name, "avatar" to key), "PUT")
    }
    box.add(row().apply {
        addView(nick, flex())
        addView(pill("保存", BRAND) { save(current) }, spaced(LinearLayout.LayoutParams(-2, -2)))
    })
    val choices = listOf("initial" to "昵称缩写", "big" to "大奶蛙", "little" to "小奶蛙") +
        pets.drop(1).map { it.key to it.name }
    choices.chunked(4).forEach { group ->
        box.add(row().apply {
            group.forEach { (key, name) ->
                addView(column().apply {
                    gravity = Gravity.CENTER
                    pad(0, 6)
                    if (key == current) background = shape(BRAND_SOFT, 14, BRAND_LINE)
                    addView(avatar(key, nick.text.toString().ifBlank { "我" }, 40), dp(40), dp(40))
                    add(label(name, 12, BRAND, key == current).apply { gravity = Gravity.CENTER }, 4)
                    setOnClickListener { save(key) }
                }, spaced())
            }
        })
    }
    box.add(pill("从相册上传头像") {
        if (me != null) uploadAvatar() else toast("请先连接寝室并同步资料")
    })
}

internal fun MainActivity.petRoster(box: LinearLayout, identity: JSONObject?) = with(ui) {
    val growth = identity?.optJSONObject("growth")
    val serverChars = growth?.rows("characters").orEmpty().associateBy { it.optString("key") }
    val activeKey = growth?.optString("active_character").orEmpty().ifBlank {
        serverChars.values.find { it.optBoolean("active") }?.optString("key").orEmpty()
    }.ifBlank { "milk_frog" }
    val visiblePets = pets.filter { p ->
        p.key != "soy_milk" || serverChars[p.key]?.optBoolean("unlocked") == true
    }
    visiblePets.chunked(2).forEach { group ->
        box.add(row().apply {
            gravity = Gravity.TOP
            group.forEach { p ->
                val info = serverChars[p.key]
                val unlocked = info?.optBoolean("unlocked") ?: (p.key == "milk_frog")
                val active = unlocked && p.key == activeKey
                val level = info?.optInt("level", 1) ?: 1
                val xp = info?.optInt("xp", 0) ?: 0
                addView(column().apply {
                    gravity = Gravity.CENTER_HORIZONTAL
                    background = shape(if (active) CREAM else BG, 16, if (active) BRAND else CREAM_BORDER)
                    pad(10, 10)
                    val iconBox = android.widget.FrameLayout(ctx)
                    val icon = petPortrait(p).apply {
                        if (!unlocked) colorFilter = android.graphics.PorterDuffColorFilter(
                            0xFF2B2B2B.toInt(), android.graphics.PorterDuff.Mode.SRC_IN)
                    }
                    iconBox.addView(icon, android.widget.FrameLayout.LayoutParams(dp(54), dp(54), Gravity.CENTER))
                    if (!unlocked) {
                        iconBox.addView(label("?", 24, CARD, true).apply { gravity = Gravity.CENTER },
                            android.widget.FrameLayout.LayoutParams(dp(54), dp(54), Gravity.CENTER))
                    }
                    addView(iconBox, dp(54), dp(54))
                    add(label(if (unlocked) p.name else "未解锁伙伴", 14, INK, true).apply { gravity = Gravity.CENTER }, 5)
                    add(label(if (unlocked) "Lv.$level · 累计 $xp 经验" else "上一伙伴满级解锁", 11, MUTED).apply { gravity = Gravity.CENTER }, 2)
                    if (active) {
                        add(badge("✦ 出战中", BRAND_SOFT, BRAND_DARK), 6, false)
                    } else if (unlocked) {
                        add(pill("设为出战", BRAND) { selectCharacter(p.key) }, 6)
                    } else if (info?.optBoolean("can_unlock") == true) {
                        add(pill("解锁伙伴", BRAND) {
                            mutate("/growth/character/unlock", json("key" to p.key))
                        }, 6)
                    } else {
                        add(badge("未解锁", CARD, MUTED), 6, false)
                    }
                }, spaced())
            }
            if (group.size == 1) addView(android.widget.Space(ctx), spaced())
        })
    }
}

internal fun MainActivity.achievements(identity: JSONObject?) =
    identity?.rows("achievement_items").orEmpty().filter {
        !it.optBoolean("hidden") || it.optBoolean("unlocked")
    }

internal fun defaultAchievements(): List<JSONObject> {
    fun item(key: String, title: String, desc: String) = json("key" to key, "title" to title, "desc" to desc, "unlocked" to (key == "milk_frog"))
    return listOf(
        item("warm_home", "温暖的家", "注册本机账户并创建寝室"),
        item("not_alone", "并不孤单", "邀请其他成员加入寝室"),
        item("milk_frog", "奶蛙", "完成本机账户配置，解锁初始伙伴奶蛙")
    ) + pets.drop(1).filter { it.key != "soy_milk" }.map { item(it.key, it.name, "解锁伙伴" + it.name) } +
        item("master_of_milk", "the master of 奶", "解锁并练满全部非隐藏奶家角色")
}

internal fun MainActivity.medalGrid(box: LinearLayout, items: List<JSONObject>, identity: JSONObject?) = with(ui) {
    if (items.isEmpty()) box.add(label("宿主暂未提供此账号的成就。"))
    items.chunked(2).forEach { group ->
        box.add(row().apply {
            gravity = Gravity.TOP
            group.forEach { item ->
                val key = item.getString("key")
                val unlocked = item.optBoolean("unlocked")
                val equipped = item.optBoolean("equipped") || key == identity?.optJSONObject("equipped_title").value("key")
                addView(column().apply {
                    gravity = Gravity.CENTER_HORIZONTAL
                    background = shape(if (equipped) CREAM else BG, 16)
                    pad(8)
                    addView(picture("achievements/$key.png").apply {
                        if (!unlocked) {
                            colorFilter = ColorMatrixColorFilter(ColorMatrix().apply { setSaturation(0f) })
                            alpha = .43f
                        }
                    }, dp(68), dp(68))
                    add(label(item.value("title"), 14, INK, true).apply { gravity = Gravity.CENTER }, 4)
                    add(label(item.value("desc").ifBlank { item.value("description") }, 12, MUTED).apply {
                        gravity = Gravity.CENTER
                        minLines = 2
                    }, 4)
                    if (unlocked) add(pill(if (equipped) "取消佩戴" else "佩戴称号", if (equipped) BUTTER else BRAND_SOFT) {
                        mutate("/growth/title", json("key" to if (equipped) JSONObject.NULL else key))
                    }) else add(badge("未解锁", CARD, MUTED), full = false)
                }, spaced())
            }
            if (group.size == 1) addView(android.widget.Space(ctx), spaced())
        })
    }
}

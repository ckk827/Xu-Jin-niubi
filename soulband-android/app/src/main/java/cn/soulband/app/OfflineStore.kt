package cn.soulband.app

import android.content.Context
import android.util.AtomicFile
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.time.LocalDate
import java.util.UUID

internal val levelThresholds = listOf(0, 20, 50, 90)

internal object OfflineStore {
    private const val STATE = "offline_state.json"
    private const val SYNC = "offline_sync.json"

    private fun read(ctx: Context, name: String): JSONObject? {
        val file = AtomicFile(File(ctx.filesDir, name))
        return if (file.baseFile.exists()) JSONObject(file.readFully().decodeToString()) else null
    }

    private fun write(ctx: Context, name: String, value: JSONObject) {
        val file = AtomicFile(File(ctx.filesDir, name))
        val stream = file.startWrite()
        try {
            stream.write(value.toString().toByteArray())
            file.finishWrite(stream)
        } catch (e: Exception) {
            file.failWrite(stream)
            throw e
        }
    }

    private fun dailyQuests() = JSONArray(listOf(
        json("key" to "play", "title" to "陪伙伴玩耍", "xp" to 10),
        json("key" to "chat", "title" to "和伙伴聊一句", "xp" to 10),
        json("key" to "duty", "title" to "完成今日值日", "xp" to 15)
    ))

    fun handbookGrowth(state: JSONObject, offline: Boolean): JSONObject {
        val source = state.optJSONObject("identity")?.optJSONObject("growth") ?: state.optJSONObject("growth")
        val growth = JSONObject(source?.toString() ?: "{}")
        val periods = growth.optJSONObject("periods") ?: JSONObject().also { growth.put("periods", it) }
        val today = LocalDate.now()
        val day = periods.optString("daily")
        if (growth.rows("daily").isEmpty() || (offline && day != today.toString())) {
            growth.put("daily", dailyQuests())
            periods.put("daily", today.toString())
        }
        if (offline) growth.rows("daily").forEach { quest ->
            if (state.optString("_paid_${quest.optString("key")}") == today.toString())
                quest.put("done", true).put("count", quest.optInt("target", 1))
        }
        if (offline && periods.optString("weekly") != today.with(java.time.DayOfWeek.MONDAY).toString())
            growth.remove("weekly")
        if (growth.rows("starter").isEmpty()) growth.optJSONObject("available")?.let { available ->
            val titles = mapOf("agreement" to "查看寝室公约", "affairs" to "查看公共事务", "settings" to "查看个人设置")
            growth.put("starter", JSONArray(titles.filterKeys { available.has(it) }.map { (key, title) ->
                json("key" to key, "title" to title, "xp" to available.optInt(key))
            }))
        }
        return growth
    }

    private fun updateRoster(state: JSONObject, growth: JSONObject) {
        val byKey = growth.rows("characters").associateBy { it.optString("key") }
        val selected = growth.optString("active_character").ifBlank { "milk_frog" }
        var previousMax = false
        val roster = JSONArray()
        for (pet in pets) {
            val item = byKey[pet.key] ?: json("key" to pet.key)
            val unlocked = pet.key == "milk_frog" || item.optBoolean("unlocked")
            val active = selected == pet.key
            val xp = item.optInt("xp")
            val level = levelThresholds.count { xp >= it }.coerceAtLeast(1)
            item.put("unlocked", unlocked).put("active", active)
                .put("can_unlock", !unlocked && previousMax && pet.key != "soy_milk")
                .put("level", level).put("max_level", 4).put("next_level", levelThresholds.getOrNull(level))
            previousMax = unlocked && xp >= levelThresholds.last()
            if (active) growth.put("xp", xp).put("level", level).put("level_start", levelThresholds[level - 1])
                .put("next_level", levelThresholds.getOrNull(level)).put("active_character", selected)
            roster.put(item)
        }
        growth.put("characters", roster)
        state.getJSONObject("identity").put("growth", growth)
        state.put("growth", growth)
    }

    private fun award(state: JSONObject, sync: JSONObject, kind: String, taskId: String? = null): Boolean {
        val growth = handbookGrowth(state, true)
        val quest = growth.rows("daily").find { it.optString("key") == kind }
        val today = LocalDate.now().toString()
        if (taskId != null) {
            if (taskId in state.strings("_rewardedTasks")) return false
            state.record("_rewardedTasks", taskId)
        } else if (quest?.optBoolean("done") == true || state.optString("_paid_$kind") == today) return false
        state.put("_paid_$kind", today)
        quest?.put("done", true)?.put("count", quest.optInt("target", 1))
        updateRoster(state, growth)
        growth.rows("characters").first { it.optBoolean("active") }.apply {
            put("xp", optInt("xp") + if (taskId == null) 10 else 15)
        }
        updateRoster(state, growth)
        sync.put("characters", true)
        return true
    }

    fun retainRewards(local: JSONObject, latest: JSONObject) {
        for (key in listOf("_rewardedTasks", "_paid_play", "_paid_chat", "_paid_duty"))
            if (local.has(key)) latest.put(key, local.get(key))
    }

    fun defaultState(): JSONObject {
        val growth = json("active_character" to "milk_frog", "equipped_title" to "", "daily" to dailyQuests(),
            "periods" to json("daily" to LocalDate.now().toString()),
            "characters" to JSONArray(pets.map { json("key" to it.key, "unlocked" to (it.key == "milk_frog")) }))
        val identity = json("member_id" to "m1", "growth" to growth,
            "achievement_items" to JSONArray(defaultAchievements()))
        return json("room_name" to "我们的寝室", "mode" to "offline", "identity" to identity,
            "clock" to json("date" to LocalDate.now().toString()), "growth" to growth,
            "members" to JSONArray((1..4).map { json("id" to "m$it", "name" to "成员 $it", "avatar" to "initial") }),
            "tasks" to JSONArray(), "bills" to JSONArray(), "demands" to JSONArray(),
            "rules" to JSONArray(), "proposals" to JSONArray())
    }

    private fun emptySync() = json("dirty" to false, "pendingCount" to 0,
        "deleted_task_ids" to JSONArray(), "deleted_bill_ids" to JSONArray())

    private fun pending(ctx: Context) = read(ctx, SYNC) ?: emptySync()
    fun isDirty(ctx: Context) = pending(ctx).optBoolean("dirty")
    fun pendingCount(ctx: Context) = pending(ctx).optInt("pendingCount")
    fun isPending(ctx: Context, path: String): Boolean {
        val sync = pending(ctx)
        val parts = path.trim('/').split('/')
        return when (parts.first()) {
            "profile" -> sync.optBoolean("profile")
            "room" -> sync.optBoolean("room_name")
            "growth" -> sync.optBoolean("characters") || sync.optBoolean("active_character") || sync.optBoolean("equipped_title")
            else -> parts.getOrNull(1) in sync.strings(parts.first())
        }
    }
    fun clearPending(ctx: Context) = write(ctx, SYNC, emptySync())
    fun saveState(ctx: Context, state: JSONObject) = write(ctx, STATE, state)

    fun loadState(ctx: Context): JSONObject {
        val state = read(ctx, STATE) ?: defaultState().also { saveState(ctx, it) }
        // Recover a write interrupted between the two atomic file replacements.
        state.optJSONObject("_pending")?.let {
            write(ctx, SYNC, it)
            state.remove("_pending")
            saveState(ctx, state)
        }
        if (read(ctx, SYNC) == null) clearPending(ctx)
        return state
    }

    private fun JSONObject.array(key: String) = optJSONArray(key) ?: JSONArray().also { put(key, it) }
    private fun JSONObject.record(key: String, id: String) {
        if (id !in strings(key)) array(key).put(id)
    }

    private fun bill(data: JSONObject, actor: String): JSONObject {
        fun cents(value: String): Long {
            require(value.matches(Regex("[0-9]{1,6}([.][0-9]{1,2})?"))) { "金额最多六位整数和两位小数" }
            val n = value.toBigDecimalOrNull()?.movePointRight(2)
            require(n != null && n.signum() >= 0 && n.scale() <= 0 && n <= 99999999.toBigDecimal()) {
                "请输入有效金额，最多两位小数"
            }
            return n.longValueExact()
        }
        val title = data.getString("title").trim()
        require(title.isNotEmpty()) { "账单名称不能为空" }
        val manual = data.optString("split_mode") == "manual"
        val shares = if (manual) data.rows("custom_shares").map {
            json("member_id" to it.getString("member_id"), "cents" to cents(it.getString("amount")))
        } else {
            val ids = data.strings("participants")
            require(ids.isNotEmpty()) { "请至少选择一位成员" }
            val total = cents(data.getString("amount"))
            ids.mapIndexed { i, id ->
                json("member_id" to id, "cents" to total / ids.size + if (i < total % ids.size) 1 else 0)
            }
        }.filter { it.getLong("cents") > 0 }
        val total = shares.sumOf { it.getLong("cents") }
        require(total in 1..99999999L) { "账单总金额应在 0.01 到 999999.99 元之间" }
        return json("id" to "b_${UUID.randomUUID()}", "title" to title, "created_by" to actor,
            "total_cents" to total, "shares" to JSONArray(shares), "settled" to JSONArray(),
            "split_mode" to if (manual) "manual" else "equal")
    }

    private fun equip(state: JSONObject, key: String) {
        val identity = state.getJSONObject("identity")
        val items = identity.rows("achievement_items")
        val item = items.find { it.optString("key") == key && it.optBoolean("unlocked") }
        require(key.isBlank() || item != null) { "尚未解锁该称号" }
        items.forEach { it.put("equipped", it == item) }
        val title = item?.let { json("key" to key, "title" to it.optString("title")) }
        identity.put("equipped_title", title)
        state.rows("members").find { it.optString("id") == identity.optString("member_id") }
            ?.put("equipped_title", title)
    }

    // Alarm endpoints are separate from /mobile/sync. Keep drafts scoped to this archive.
    fun changeAlarm(ctx: Context, original: JSONObject, path: String, data: JSONObject, method: String): JSONObject {
        val state = JSONObject(original.toString())
        val alarms = state.array("covenant_alarms")
        if (method == "POST") {
            require(alarms.length() < 20) { "最多设置 20 条公约定时提醒" }
            alarms.put(JSONObject(data.toString()).put("id", "local_" + UUID.randomUUID()))
        } else {
            val id = path.split('/')[2]
            val item = state.rows("covenant_alarms").first { it.getString("id") == id }
            if (method == "DELETE") {
                state.put("covenant_alarms", JSONArray(state.rows("covenant_alarms").filterNot { it === item }))
            } else item.put("enabled", data.getBoolean("enabled"))
        }
        saveState(ctx, state)
        return state
    }

    fun retainAlarmDrafts(local: JSONObject, latest: JSONObject) {
        local.rows("covenant_alarms").filter { it.optString("id").startsWith("local_") }
            .forEach { latest.array("covenant_alarms").put(it) }
    }

    fun mutate(ctx: Context, original: JSONObject, actor: String, path: String, data: JSONObject, method: String): JSONObject {
        val state = JSONObject(original.toString())
        val sync = pending(ctx)
        val parts = path.trim('/').split('/')
        val id = parts.getOrNull(1).orEmpty()
        val action = parts.getOrNull(2)
        fun add(list: String, item: JSONObject) {
            state.array(list).put(item)
            sync.record(list, item.getString("id"))
        }
        fun delete(list: String, key: String) {
            state.put(list, JSONArray(state.rows(list).filterNot { it.optString("id") == id }))
            sync.record(key, id)
        }
        when {
            path == "/tasks" -> add("tasks", JSONObject(data.toString()).put("id", "t_${UUID.randomUUID()}").put("done", false))
            parts.first() == "tasks" -> {
                val task = state.rows("tasks").first { it.getString("id") == id }
                when {
                    method == "DELETE" -> delete("tasks", "deleted_task_ids")
                    method == "PUT" -> task.put("title", data.getString("title")).put("owner", data.getString("owner"))
                    action == "toggle" || action == "complete" -> {
                        require(task.optString("owner") == actor) { "仅负责人可确认" }
                        val wasDone = task.optBoolean("done")
                        task.put("done", action == "complete" || !wasDone)
                        if (!wasDone && task.optBoolean("done") && actor == "m1") award(state, sync, "duty", id)
                    }
                    else -> error("此操作需要连接寝室")
                }
                sync.record("tasks", id)
            }
            path == "/bills" -> add("bills", bill(data, actor))
            parts.first() == "bills" -> {
                val item = state.rows("bills").first { it.getString("id") == id }
                when {
                    action == "settle" -> {
                        require(item.rows("shares").any { it.optString("member_id") == actor }) { "本人未参与" }
                        item.record("settled", actor)
                    }
                    action == "cancel" || method == "DELETE" -> {
                        require(item.optString("created_by") == actor) { "仅创建人可撤销" }
                        delete("bills", "deleted_bill_ids")
                    }
                    else -> error("此操作需要连接寝室")
                }
                sync.record("bills", id)
            }
            path == "/demands" -> add("demands", json("id" to "d_${UUID.randomUUID()}",
                "text" to data.getString("text"), "member_id" to actor))
            path == "/room/name" && method == "PUT" -> {
                require(actor == "m1") { "仅限房主修改寝室名称" }
                val name = data.getString("name").trim()
                require(name.codePointCount(0, name.length) in 1..24) { "寝室名称须为 1–24 个字符" }
                state.put("room_name", name)
                sync.put("room_name", true)
            }
            path == "/growth/event" -> {
                val kind = data.getString("kind")
                require(actor == "m1" && kind in setOf("play", "chat"))
                if (!award(state, sync, kind)) return original
            }
            path == "/growth/character/unlock" && method in setOf("POST", "PUT") -> {
                require(actor == "m1") { "仅限房主解锁" }
                val growth = handbookGrowth(state, true)
                updateRoster(state, growth)
                val pet = growth.rows("characters").first { it.optString("key") == data.getString("key") }
                require(pet.optBoolean("can_unlock")) { "上一伙伴满级后才能解锁" }
                pet.put("unlocked", true).put("xp", 0)
                updateRoster(state, growth)
                sync.put("characters", true)
            }
            path == "/profile" -> {
                val name = data.getString("name").trim()
                require(name.length in 1..20) { "昵称需要 1 到 20 个字符" }
                state.rows("members").first { it.getString("id") == actor }
                    .put("name", name).put("avatar", data.getString("avatar"))
                sync.put("profile", true)
            }
            path == "/growth/title" || path == "/growth/character/select" -> {
                val key = if (data.isNull("key")) "" else data.getString("key")
                val field = if (path == "/growth/title") "equipped_title" else "active_character"
                if (field == "equipped_title") equip(state, key)
                for (obj in listOf(state, state.getJSONObject("identity"))) {
                    val growth = obj.optJSONObject("growth") ?: JSONObject().also { obj.put("growth", it) }
                    growth.put(field, key)
                }
                if (field == "active_character") {
                    val growth = state.getJSONObject("identity").getJSONObject("growth")
                    require(growth.rows("characters").any { it.optString("key") == key && it.optBoolean("unlocked") })
                    updateRoster(state, growth)
                }
                sync.put(field, true)
            }
            else -> error("此操作需要连接寝室")
        }
        sync.put("dirty", true).put("pendingCount", sync.optInt("pendingCount") + 1)
        persistChange(ctx, state, sync)
        return state
    }

    private fun persistChange(ctx: Context, state: JSONObject, sync: JSONObject) {
        saveState(ctx, state.put("_pending", sync))
        write(ctx, SYNC, sync)
        state.remove("_pending")
        saveState(ctx, state)
    }

    // A first login adopts the unbound seed. Later account changes must not send
    // another member's pending edits or deletion IDs to the new destination.
    fun forAccount(ctx: Context, current: JSONObject): JSONObject {
        val owner = Store.get(ctx, "base") + "/" + Store.get(ctx, "member_id")
        val previous = Store.get(ctx, "offline_owner")
        if (owner == previous) return current
        var selected = current
        if (previous.isNotEmpty()) {
            val archives = read(ctx, "offline_accounts.json") ?: JSONObject()
            archives.put(previous, json("state" to current, "pending" to pending(ctx)))
            write(ctx, "offline_accounts.json", archives)
            val target = archives.optJSONObject(owner)
            selected = target?.getJSONObject("state") ?: defaultState()
            val tracker = target?.getJSONObject("pending") ?: emptySync()
            persistChange(ctx, selected, tracker)
        }
        Store.put(ctx, "offline_owner", owner)
        return selected
    }

    // The initial device owner is m1. Swap both seats so bill participants stay distinct.
    fun bindActor(ctx: Context, state: JSONObject, actor: String, nickname: String) {
        val identity = state.getJSONObject("identity")
        val old = identity.getString("member_id")
        fun swap(value: String) = when (value) { old -> actor; actor -> old; else -> value }
        fun JSONObject.swapField(field: String) { put(field, swap(getString(field))) }
        if (old != actor && state.optString("mode") == "offline") {
            state.rows("members").forEach { it.swapField("id") }
            state.rows("tasks").forEach { it.swapField("owner") }
            state.rows("demands").forEach { it.swapField("member_id") }
            state.rows("bills").forEach { bill ->
                bill.swapField("created_by")
                bill.rows("shares").forEach { it.swapField("member_id") }
                bill.put("settled", JSONArray(bill.strings("settled").map(::swap)))
            }
        }
        identity.put("member_id", actor)
        if (!pending(ctx).optBoolean("profile"))
            state.rows("members").find { it.optString("id") == actor }?.put("name", nickname)
        saveState(ctx, state)
    }

    fun buildSyncPayload(ctx: Context, state: JSONObject, actor: String): JSONObject {
        val sync = pending(ctx)
        val me = state.rows("members").find { it.optString("id") == actor }
        val growth = state.optJSONObject("identity")?.optJSONObject("growth") ?: state.optJSONObject("growth")
        // Null fields are ignored by the merge endpoint. Seed defaults must not replace an account's settings.
        val profileChanged = sync.optBoolean("profile")
        val avatar = me?.optString("avatar").orEmpty()
        val preset = when {
            !profileChanged || avatar.startsWith("custom:") -> JSONObject.NULL
            avatar.isEmpty() || avatar == "initial" -> ""
            else -> "preset:" + avatar.removePrefix("preset:")
        }
        fun field(name: String) = if (sync.optBoolean(name)) growth?.optString(name).orEmpty() else JSONObject.NULL
        val payload = json("profile" to json("name" to (if (profileChanged) me?.optString("name").orEmpty() else JSONObject.NULL),
            "avatar" to preset), "growth" to json("active_character" to field("active_character"),
            "equipped_title" to field("equipped_title")))
        // A null equipped_title explicitly clears the title on the cloud.
        if (!sync.optBoolean("equipped_title")) payload.getJSONObject("growth").remove("equipped_title")
        if (actor == "m1" && sync.optBoolean("room_name"))
            payload.put("room_name", state.optString("room_name").ifBlank { "我们的寝室" })
        if (sync.optBoolean("characters") && actor == "m1")
            payload.getJSONObject("growth").put("characters", characterBalances(growth))
        for (key in listOf("tasks", "bills", "demands")) {
            val ids = sync.strings(key).toSet()
            payload.put(key, JSONArray(state.rows(key).filter { it.optString("id") in ids }))
        }
        for (key in listOf("deleted_task_ids", "deleted_bill_ids")) payload.put(key, sync.array(key))
        return payload
    }

    private val starterXp = mapOf("agreement" to 30, "affairs" to 30, "settings" to 30, "connection" to 20)

    // PC stores starter XP separately from the frog's character balance.
    private fun characterBalances(growth: JSONObject?): JSONArray {
        val available = growth?.optJSONObject("available")
        val bonus = if (available == null) 0 else starterXp.filterKeys { !available.has(it) }.values.sum()
        return JSONArray(growth?.rows("characters").orEmpty().filter { it.optBoolean("unlocked") }.map {
            val key = it.optString("key")
            val xp = it.optInt("xp") - if (key == "milk_frog") bonus else 0
            json("key" to key, "xp" to xp.coerceAtLeast(0), "active" to it.optBoolean("active"))
        })
    }

    fun buildPushPayload(state: JSONObject, actor: String): JSONObject {
        val me = state.rows("members").find { it.optString("id") == actor }
        val identity = state.optJSONObject("identity")
        val growth = identity?.optJSONObject("growth") ?: state.optJSONObject("growth")
        val avatar = me?.optString("avatar").orEmpty()
        val avatarVal: Any = when {
            avatar.startsWith("custom:") -> JSONObject.NULL
            avatar.isEmpty() || avatar == "initial" -> ""
            else -> avatar
        }
        val titleObj = identity?.optJSONObject("equipped_title")
        val equippedKey = titleObj?.optString("key").orEmpty().ifBlank { growth?.optString("equipped_title").orEmpty() }
        return json(
            "mode" to "push",
            "room_name" to state.optString("room_name").ifBlank { "我们的寝室" },
            "tasks" to state.array("tasks"),
            "bills" to state.array("bills"),
            "demands" to state.array("demands"),
            "profile" to json("name" to me?.optString("name").orEmpty(), "avatar" to avatarVal),
            "growth" to json(
                "characters" to characterBalances(growth),
                "active_character" to growth?.optString("active_character").orEmpty().ifBlank { "milk_frog" },
                "equipped_title" to (if (equippedKey.isBlank()) JSONObject.NULL else equippedKey),
                "profile_ready" to true,
                "room_setup_pending" to false
            )
        )
    }

    fun applySyncSnapshot(state: JSONObject, snapshot: JSONObject) {
        if (!snapshot.isNull("room_name"))
            state.put("room_name", snapshot.optString("room_name").ifBlank { "我们的寝室" })
        for (key in listOf("tasks", "bills", "demands", "members", "rules", "growth")) {
            if (!snapshot.isNull(key)) state.put(key, snapshot.get(key))
        }
        normalize(state)
        snapshot.optJSONObject("growth")?.let { bundle ->
            if (bundle.rows("characters").isEmpty()) return@let
            val growth = handbookGrowth(state, true)
            val steps = bundle.strings("starter_steps")
            val available = JSONObject()
            for ((step, xp) in starterXp)
                if (step !in steps) available.put(step, xp)
            growth.put("available", available)
            growth.put("characters", JSONArray(bundle.rows("characters").map {
                val bonus = if (it.optString("key") == "milk_frog") starterXp.filterKeys { it in steps }.values.sum() else 0
                JSONObject(it.toString()).put("unlocked", true).put("xp", it.optInt("xp") + bonus)
            }))
            updateRoster(state, growth)
        }
    }

    fun normalize(state: JSONObject) {
        state.rows("members").forEach {
            val avatar = it.optString("avatar")
            if (avatar.startsWith("preset:")) it.put("avatar", avatar.removePrefix("preset:"))
        }
        val identity = state.optJSONObject("identity") ?: return
        val growth = state.optJSONObject("growth") ?: return
        val local = identity.optJSONObject("growth") ?: JSONObject().also { identity.put("growth", it) }
        if (growth.has("active_character")) local.put("active_character", growth.optString("active_character"))
        if (growth.has("equipped_title")) {
            val key = growth.optString("equipped_title")
            if (key.isBlank() || identity.rows("achievement_items").any { it.optString("key") == key && it.optBoolean("unlocked") }) {
                local.put("equipped_title", key)
                equip(state, key)
            }
        }
    }

    // GET on a legacy host cannot acknowledge writes. Keep the local edits over its fresh data.
    fun overlayPending(ctx: Context, remote: JSONObject, local: JSONObject, actor: String) {
        val sync = pending(ctx)
        for (key in listOf("tasks", "bills", "demands")) {
            val ids = sync.strings(key).toSet()
            remote.put(key, JSONArray(remote.rows(key).filterNot { it.optString("id") in ids } +
                local.rows(key).filter { it.optString("id") in ids }))
        }
        if (sync.optBoolean("profile")) {
            val me = local.rows("members").find { it.optString("id") == actor }
            remote.rows("members").find { it.optString("id") == actor }
                ?.put("name", me?.optString("name"))?.put("avatar", me?.optString("avatar"))
        }
        if (sync.optBoolean("room_name")) remote.put("room_name", local.optString("room_name"))
        if (sync.optBoolean("characters") || sync.optBoolean("active_character") || sync.optBoolean("equipped_title")) {
            remote.put("growth", local.optJSONObject("growth"))
            remote.put("identity", local.getJSONObject("identity"))
        }
    }
}

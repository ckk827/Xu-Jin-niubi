package cn.soulband.app

import android.content.Context
import android.util.AtomicFile
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.time.LocalDate
import java.util.UUID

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

    fun defaultState(): JSONObject {
        val growth = json("active_character" to "milk_frog", "equipped_title" to "",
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
            "growth" -> sync.optBoolean("active_character") || sync.optBoolean("equipped_title")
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
                        task.put("done", action == "complete" || !task.optBoolean("done"))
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
        for (key in listOf("tasks", "bills", "demands")) {
            val ids = sync.strings(key).toSet()
            payload.put(key, JSONArray(state.rows(key).filter { it.optString("id") in ids }))
        }
        for (key in listOf("deleted_task_ids", "deleted_bill_ids")) payload.put(key, sync.array(key))
        return payload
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
        val chars = JSONArray()
        growth?.rows("characters")?.filter { it.optBoolean("unlocked") }?.forEach { ch ->
            chars.put(json("key" to ch.optString("key"), "xp" to ch.optInt("xp", 0), "active" to ch.optBoolean("active")))
        }
        val titleObj = identity?.optJSONObject("equipped_title")
        val equippedKey = titleObj?.optString("key").orEmpty().ifBlank { growth?.optString("equipped_title").orEmpty() }
        return json(
            "mode" to "push",
            "tasks" to state.array("tasks"),
            "bills" to state.array("bills"),
            "demands" to state.array("demands"),
            "profile" to json("name" to me?.optString("name").orEmpty(), "avatar" to avatarVal),
            "growth" to json(
                "characters" to chars,
                "active_character" to growth?.optString("active_character").orEmpty().ifBlank { "milk_frog" },
                "equipped_title" to (if (equippedKey.isBlank()) JSONObject.NULL else equippedKey),
                "profile_ready" to true,
                "room_setup_pending" to false
            )
        )
    }

    fun applySyncSnapshot(state: JSONObject, snapshot: JSONObject) {
        for (key in listOf("tasks", "bills", "demands", "members", "rules", "growth")) {
            if (!snapshot.isNull(key)) state.put(key, snapshot.get(key))
        }
        normalize(state)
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
        if (sync.optBoolean("active_character") || sync.optBoolean("equipped_title")) {
            remote.put("growth", local.optJSONObject("growth"))
            remote.put("identity", local.getJSONObject("identity"))
        }
    }
}

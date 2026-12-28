package cn.soulband.app

import android.app.*
import android.content.Intent
import android.os.*
import android.text.InputFilter
import android.text.InputType
import android.view.*
import android.widget.*
import org.json.*
import java.time.LocalTime
import java.util.Locale
import java.util.concurrent.Executors

private const val ACCOUNT_PANEL = "账号与云端存档"
private const val DORM_PANEL = "寝室联机"

class MainActivity : Activity() {
    internal val ui = MilkTheme(this)
    internal var state = JSONObject()
        private set
    internal val paired get() = Store.get(this, "token").isNotBlank()
    internal val actor get() = state.optJSONObject("identity")?.optString("member_id") ?: Store.get(this, "member_id")
    private val people get() = state.rows("members")
    internal fun member(id: String) = people.find { it.optString("id") == id }
    private fun name(id: String) = member(id)?.optString("name") ?: id
    private val worker = Executors.newFixedThreadPool(3)
    private val handler = Handler(Looper.getMainLooper())
    internal var connected = false
        private set
    private var legacyHost = false
    private var localRevision = 0
    private var pendingChanges = false
    private var nextRetry = 0L
    private val usingLan get() = Store.get(this, "connection_mode") == "lan"
    private val expanded = mutableMapOf<String, Boolean>()
    private var reminderSummary: TextView? = null
    private var inFlight = 0
    private var refreshing = false
    private var refreshPending = false
    private var session = 0
    private var petRoom = PetRoomView(this)
    private var tab = 0
    private lateinit var header: TextView
    private lateinit var unread: TextView
    private lateinit var content: FrameLayout
    private lateinit var nav: LinearLayout
    private lateinit var progress: ProgressBar
    private var inbox = emptyList<JSONObject>()
    private var live: (() -> Unit)? = null
    private var cloudDraft: String? = null
    private var lanDraft: String? = null
    private var codeDraft = ""
    private var userDraft = ""
    private var nickDraft = ""
    private var lanMode = false
    private var httpDraft: Boolean? = null
    private var saveConnection: (() -> Unit)? = null
    private val defaultCloudBase = "https://8.148.77.1:8766"
    private val ticker = object : Runnable {
        override fun run() {
            live?.invoke()
            if (paired && !pairing && !refreshing && inFlight == 0 &&
                SystemClock.elapsedRealtime() >= nextRetry && (!connected || (!legacyHost && pendingChanges))) {
                refresh(automatic = true)
            }
            handler.postDelayed(this, 3000)
        }
    }

    internal fun toast(value: String) = Toast.makeText(this, value, Toast.LENGTH_LONG).show()
    private fun execute(job: () -> JSONObject, failed: (String) -> Unit = ::toast,
                        offline: (() -> Unit)? = null, done: (JSONObject) -> Unit): Boolean {
        submit(job, { error ->
            if (error is java.net.SocketException || error is java.net.SocketTimeoutException ||
                error is java.net.UnknownHostException || error is java.io.EOFException) {
                connected = false
                if (offline != null) offline() else failed("寝室联机暂时不可用，请检查网络")
            } else failed(error.message ?: "连接失败，请检查寝室宿主")
        }, done)
        return true
    }

    internal fun <T> runBackground(job: () -> T, failed: (String) -> Unit, done: (T) -> Unit) {
        submit(job, { failed(it.message ?: "模型请求失败") }, done)
    }

    private fun <T> submit(job: () -> T, failed: (Throwable) -> Unit, done: (T) -> Unit) {
        val startedIn = session
        inFlight++
        progress.visibility = View.VISIBLE
        worker.execute {
            val result = runCatching(job)
            runOnUiThread {
                if (isDestroyed || isFinishing) return@runOnUiThread
                if (--inFlight == 0) progress.visibility = View.INVISIBLE
                if (session != startedIn) return@runOnUiThread
                result.fold(done, failed)
            }
        }
    }

    internal fun request(path: String, data: JSONObject? = null, method: String = if (data == null) "GET" else "POST",
                         failed: (String) -> Unit = ::toast, done: (JSONObject) -> Unit): Boolean {
        if (!paired) {
            toast("请先到「我的」绑定寝室")
            return false
        }
        val base = Store.get(this, "base")
        val token = Store.get(this, "token")
        return execute({ Api.request(base, "/api$path", token, data, method) }, failed, done = done)
    }

    internal fun publishAlarm(id: String, data: JSONObject) {
        request("/covenant-alarms", data) {
            runCatching {
                state = OfflineStore.changeAlarm(this, state, "/covenant-alarms/$id", JSONObject(), "DELETE")
                localRevision++
            }.onFailure { toast("已发布，但本机草稿未移除，请勿重复发布") }
            refresh(afterWrite = true)
        }
    }

    internal fun mutate(path: String, data: JSONObject = JSONObject(), method: String = "POST", saved: () -> Unit = {}): Boolean {
        val alarm = path.startsWith("/covenant-alarms")
        fun local(): Boolean {
            val result = runCatching {
                if (alarm) OfflineStore.changeAlarm(this, state, path, data, method)
                else OfflineStore.mutate(this, state, actor, path, data, method)
            }
            state = result.getOrElse {
                toast(it.message ?: "本地保存失败")
                return false
            }
            localRevision++
            if (!alarm) pendingChanges = true
            saved()
            render(tab, true)
            val notice = if (alarm) "仅保存在本机，未更改寝室广播" else "已保存在本地，联网后将自动同步云端"
            Toast.makeText(this, notice, Toast.LENGTH_SHORT).show()
            return true
        }
        if (alarm && path.contains("/local_")) return local()
        if (alarm && method == "POST") {
            if (!paired || !connected) return local()
            val base = Store.get(this, "base")
            val token = Store.get(this, "token")
            return execute({ Api.request(base, "/api$path", token, data) }, offline = { local() }) {
                saved()
                refresh(afterWrite = true)
            }
        }
        val supported = path.trimStart('/').substringBefore('/') in setOf("tasks", "bills", "demands") ||
            path in setOf("/profile", "/growth/title", "/growth/character/select", "/growth/character/unlock", "/room/name")
        if (!supported) return request(path, data, method) {
            saved()
            refresh(afterWrite = true)
        }
        if (!paired || !connected || (pendingChanges && (!legacyHost || OfflineStore.isPending(this, path)))) return local()
        val base = Store.get(this, "base")
        val token = Store.get(this, "token")
        return execute({ Api.request(base, "/api$path", token, data, method) }, offline = { local() }) {
            if (path == "/room/name") {
                state.put("room_name", it.optString("room_name", data.getString("name")))
                header.text = state.optString("room_name").ifBlank { "我们的寝室" }
                OfflineStore.saveState(this, state)
            }
            saved()
            refresh(afterWrite = true)
        }
    }

    private val images = Executors.newFixedThreadPool(2)
    internal fun fetchAvatar(file: String, show: (android.graphics.Bitmap?) -> Unit) {
        val base = Store.get(this, "base")
        val token = Store.get(this, "token")
        images.execute {
            val result = runCatching { Api.avatar(base, token, file) }.getOrNull()
            runOnUiThread { if (!isDestroyed) show(result) }
        }
    }

    internal val activePet get() = petRoom.active()
    internal fun navigateToQuest(index: Int, openDorm: Boolean = false) =
        render(index, openPanel = if (openDorm) DORM_PANEL else null)
    internal fun refreshModelPanel() {
        if (tab == 4) render(4, true)
    }
    private var lastPlay = -60000L
    private var growthBefore: Pair<String, Int>? = null

    internal fun recordGrowthEvent(kind: String) {
        if (actor != "m1" || pairing) return
        if (kind == "play") {
            val now = SystemClock.elapsedRealtime()
            if (now - lastPlay < 60000L) return
            lastPlay = now
        }
        val data = json("kind" to kind, "event_id" to java.util.UUID.randomUUID().toString(),
            "room" to state.optString("room_id").ifBlank { "mobile" })
        fun local() {
            val next = runCatching { OfflineStore.mutate(this, state, actor, "/growth/event", data, "POST") }
                .getOrElse { return toast(it.message ?: "本地保存失败") }
            if (next === state) return
            state = next
            localRevision++
            pendingChanges = true
            toast("+10 伙伴经验！")
        }
        if (!paired || !connected) return local()
        val base = Store.get(this, "base")
        val token = Store.get(this, "token")
        execute({ Api.request(base, "/api/growth/event", token, data) }, offline = ::local) {
            if (it.optBoolean("changed")) {
                if (growthBefore == null) growthBefore = activePet.key to
                    (state.optJSONObject("identity")?.optJSONObject("growth")?.optInt("xp") ?: 0)
                refresh(afterWrite = true)
            }
        }
    }

    internal fun selectCharacter(key: String) {
        if (actor == "m1" && !pairing) mutate("/growth/character/select", json("key" to key))
    }

    internal fun uploadAvatar() {
        if (!paired) return toast("请先绑定寝室")
        val pick = Intent(Intent.ACTION_GET_CONTENT).apply {
            type = "image/*"
            addCategory(Intent.CATEGORY_OPENABLE)
        }
        @Suppress("DEPRECATION")
        runCatching { startActivityForResult(pick, 61) }.onFailure { toast("无法打开相册") }
    }

    @Deprecated("Platform activity result callback")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != 61 || resultCode != RESULT_OK || !paired) return
        val uri = data?.data?.takeIf { it.scheme == "content" } ?: return toast("无法读取照片")
        val name = member(actor)?.optString("name") ?: Store.get(this, "member_name")
        val base = Store.get(this, "base")
        val token = Store.get(this, "token")
        execute({
            val image = squareAvatar(android.graphics.ImageDecoder.createSource(contentResolver, uri))
            val bytes = java.io.ByteArrayOutputStream()
            check(image.compress(android.graphics.Bitmap.CompressFormat.JPEG, 90, bytes))
            val url = "data:image/jpeg;base64," + android.util.Base64.encodeToString(bytes.toByteArray(), android.util.Base64.NO_WRAP)
            try {
                Api.request(base, "/api/profile", token, json("name" to name, "avatar" to url), "PUT")
            } catch (e: IllegalStateException) {
                // Legacy hosts store the uploaded image themselves and return a custom: reference.
                if (e.message != "头像无效或文件不存在") throw e
                Api.request(base, "/api/profile/avatar", token, json("data_url" to url))
            }
        }) { refresh(afterWrite = true) }
    }

    private fun refresh(afterWrite: Boolean = false, automatic: Boolean = false) {
        if (pairing) return
        if (refreshing) {
            if (afterWrite) refreshPending = true
            return
        }
        if (!paired) {
            render(tab, true)
            return
        }
        refreshing = true
        val wasConnected = connected
        val revision = localRevision
        val base = Store.get(this, "base")
        val token = Store.get(this, "token")
        val payload = if (OfflineStore.isDirty(this)) OfflineStore.buildSyncPayload(this, state, actor) else null
        fun superseded(): Boolean {
            refreshing = false
            nextRetry = SystemClock.elapsedRealtime() + 15000
            if (!refreshPending && localRevision == revision) return false
            refreshPending = false
            refresh(automatic = true)
            return true
        }
        var snapshot: JSONObject? = null
        var legacy = false
        execute({
            if (payload != null) {
                try {
                    val result = Api.request(base, "/api/mobile/sync", token, payload)
                    check(result.optBoolean("ok")) { "未收到同步确认" }
                    snapshot = result.getJSONObject("snapshot")
                } catch (e: Api.HttpError) {
                    if (e.status != 404) { throw e }
                    legacy = true
                }
            }
            Api.request(base, "/api/state", token).also {
                check(it.rows("members").isNotEmpty() && it.has("identity")) { "寝室数据不完整" }
            }
        }, failed = {
            if (!superseded()) {
                connected = false
                snapshot?.let { merged ->
                    OfflineStore.applySyncSnapshot(state, merged)
                    OfflineStore.saveState(this, state)
                    OfflineStore.clearPending(this)
                    pendingChanges = false
                }
                if (wasConnected || !automatic || snapshot != null) render(tab, true)
                if (!automatic) toast(it)
            }
        }) { latest ->
            if (superseded()) return@execute
            connected = true
            legacyHost = legacy
            snapshot?.let { OfflineStore.applySyncSnapshot(state, it) }
            OfflineStore.retainAlarmDrafts(state, latest)
            OfflineStore.retainRewards(state, latest)
            OfflineStore.normalize(latest)
            if (legacy) OfflineStore.overlayPending(this, latest, state, actor)
            OfflineStore.saveState(this, latest)
            if (snapshot != null) {
                OfflineStore.clearPending(this)
                pendingChanges = false
            }
            val before = growthBefore
            growthBefore = null
            state = latest
            if (before != null && activePet.key == before.first) {
                val gained = (state.optJSONObject("identity")?.optJSONObject("growth")?.optInt("xp") ?: 0) - before.second
                if (gained > 0) toast("+$gained 伙伴经验！")
            }
            member(actor)?.let { person -> Store.put(this, "member_name", person.optString("name")) }
            // A growth refresh must not detach the animated canvas or interrupt a chat draft.
            if (tab == 1 && before?.first == activePet.key && wasConnected) {
                header.text = state.optString("room_name").ifBlank { "我们的寝室" }
            } else render(tab, true)
            if (legacy && !automatic) toast("宿主暂不支持合并，待同步修改仍保存在本机")
            loadInbox()
        }
    }

    private fun loadInbox(open: Boolean = false) {
        request("/mobile/inbox", failed = { if (open) toast(it) }) {
            inbox = it.rows("items").asReversed()
            val count = inbox.count { item -> !item.optBoolean("read") }
            unread.text = getString(R.string.unread_count, count)
            unread.visibility = if (count == 0) View.GONE else View.VISIBLE
            if (open) showInbox()
        }
    }

    internal fun modal(title: String, body: View): AlertDialog = AlertDialog.Builder(this)
        .setTitle(title).setView(ScrollView(this).apply { addView(body) }).create().also {
            it.window?.setBackgroundDrawable(ui.shape(CARD))
            it.show()
        }

    private fun showInbox() = with(ui) {
        val box = column().apply { pad(18) }
        lateinit var dialog: AlertDialog
        if (inbox.isEmpty()) box.add(label("暂时没有发给手机的提醒。"))
        inbox.forEach { item ->
            val read = item.optBoolean("read")
            val card = box.card(fill = if (read) BG else CREAM)
            card.add(label(item.optString("time") + if (read) "  ·  已读" else "  ·  未读", 12, MUTED))
            card.add(label(item.optString("message"), 15, INK))
            if (!read) card.add(pill("我已读到") {
                request("/mobile/inbox/${item.optString("id")}/read", JSONObject()) {
                    dialog.dismiss()
                    loadInbox(true)
                }
            })
        }
        box.add(pill("关闭", BRAND) { dialog.dismiss() })
        dialog = modal("留言与提醒", box)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        state = OfflineStore.loadState(this)
        lanMode = usingLan
        if (paired) restoreAccount()
        else pendingChanges = OfflineStore.isDirty(this)
        @Suppress("DEPRECATION")
        window.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE)
        with(ui) {
            val root = column().apply { setBackgroundColor(CARD); safeInsets() }
            val top = row().apply { pad(16, 6) }
            val tint = 0xFFF2F0E6.toInt()
            top.addView(avatar("big", "奶蛙", 38))
            header = label("", 18, BRAND_DARK, true).apply { maxLines = 2 }
            top.addView(header, flex())
            val bell = FrameLayout(ctx)
            bell.addView(pill("🔔", tint) { loadInbox(true) }.apply { pad(0); textSize = 17f; contentDescription = "留言与提醒" }, dp(38), dp(38))
            unread = badge("", DANGER, CARD).apply { visibility = View.GONE; pad(5, 1) }
            bell.addView(unread, FrameLayout.LayoutParams(-2, -2, Gravity.END or Gravity.TOP))
            top.addView(bell, LinearLayout.LayoutParams(dp(38), dp(38)).apply { marginEnd = dp(10) })
            top.addView(pill("↻", tint) { refresh() }.apply { pad(0); textSize = 22f; contentDescription = "刷新" }, dp(38), dp(38))
            root.addView(top, -1, -2)
            val border = FrameLayout(ctx).apply { setBackgroundColor(CARD_STROKE) }
            progress = ProgressBar(ctx, null, android.R.attr.progressBarStyleHorizontal).apply {
                isIndeterminate = true
                indeterminateTintList = android.content.res.ColorStateList.valueOf(BRAND)
                visibility = View.INVISIBLE
            }
            border.addView(progress, -1, -1)
            root.addView(border, -1, dp(2))
            content = FrameLayout(ctx).apply { setBackgroundColor(BG) }
            root.addView(content, LinearLayout.LayoutParams(-1, 0, 1f))
            root.addView(View(ctx).apply { setBackgroundColor(CARD_STROKE) }, -1, dp(1))
            nav = row().apply { pad(8, 6) }
            root.addView(nav, -1, -2)
            setContentView(root)
            if (Build.VERSION.SDK_INT >= 30) {
                if (Build.VERSION.SDK_INT < 35) {
                    @Suppress("DEPRECATION")
                    window.setDecorFitsSystemWindows(false)
                }
                window.decorView.post {
                    val light = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS or WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS
                    window.insetsController?.setSystemBarsAppearance(light, light)
                }
            }
        }
        render(savedInstanceState?.getInt("tab") ?: 0)
        if (paired) refresh(automatic = true)
    }

    private fun render(index: Int, preserve: Boolean = false, openPanel: String? = null): Unit = with(ui) {
        saveConnection?.invoke()
        saveConnection = null
        live = null
        reminderSummary = null
        if (index != tab) expanded.clear()
        if (openPanel != null) expanded[openPanel] = true
        val offset = if (preserve) content.getChildAt(0)?.scrollY ?: 0 else 0
        tab = index
        header.text = state.optString("room_name").ifBlank { "我们的寝室" }
        nav.removeAllViews()
        listOf("⌂\n寝室", "♧\n小屋", "▤\n公约", "☷\n生活", "♙\n我的").forEachIndexed { i, title ->
            val active = i == tab
            nav.addView(label(title, 14, if (active) BRAND else MUTED, active).apply {
                gravity = Gravity.CENTER
                pad(0, 5)
                minHeight = dp(52)
                if (active) background = shape(BRAND_SOFT, 24)
                setOnClickListener { if (i != tab) render(i) }
            }, flex())
        }
        content.removeAllViews()
        val page = column().apply { pad(14) }
        val scroll = ScrollView(ctx).apply { isFillViewport = true; addView(page) }
        content.addView(scroll, -1, -1)
        when {
            tab == 4 -> settings(page, openPanel)
            tab == 1 -> petRoom.show(page)
            people.isEmpty() -> page.card("等待同步寝室信息").add(pill("重新连接") { refresh() })
            tab == 0 -> overview(page)
            tab == 2 -> covenant(page)
            else -> life(page)
        }
        if (offset > 0) scroll.post { scroll.scrollTo(0, offset) }
        Unit
    }

    private val active get() = state.rows("proposals").lastOrNull { it.optString("status") == "active" }
    // Older versions may still be marked draft, but only the newest can be approved.
    private val draft get() = state.rows("proposals").lastOrNull()?.takeIf { it.optString("status") == "draft" }
    private val bills get() = state.rows("bills").filterNot { it.optBoolean("archived") || !it.isNull("cancelled_at") }.asReversed()
    private val today get() = if (connected) state.optJSONObject("clock")?.optString("date").orEmpty()
        .ifBlank { java.time.LocalDate.now().toString() } else java.time.LocalDate.now().toString()
    private fun money(cents: Long) = String.format(Locale.US, "¥%.2f", cents / 100.0)

    internal fun localAnswer(question: String): String {
        val answer = when {
            "值日" in question || "任务" in question -> state.rows("tasks")
                .filter { it.optString("due") == today }.joinToString("\n") {
                    val status = if (it.optBoolean("done")) "已完成" else "待完成"
                    "${name(it.optString("owner"))} · ${it.optString("title")}（$status）"
                }.ifBlank { "今天还没有安排。" }
            "公约" in question -> {
                val clauses = active?.rows("clauses").orEmpty().ifEmpty { state.rows("rules") }
                clauses.joinToString("\n") { it.optString("text").ifBlank { it.optString("title") } }
                    .ifBlank { active?.optString("title") ?: "暂无生效公约。" }
            }
            "账单" in question -> bills.mapNotNull { bill ->
                val unpaid = bill.rows("shares").filterNot { it.optString("member_id") in bill.strings("settled") }
                if (unpaid.isEmpty()) null else bill.optString("title") + " · " +
                    unpaid.joinToString("、") { name(it.optString("member_id")) + money(it.getLong("cents")) }
            }.joinToString("\n").ifBlank { "没有待结清的账单。" }
            else -> "离线时可以查值日、看公约或查账单。"
        }
        return "本机记录 · $answer"
    }

    private fun section(page: LinearLayout, title: String, link: String, index: Int) = with(ui) {
        val box = page.card()
        box.add(row().apply {
            addView(label(title, 18, INK, true), flex())
            addView(pill("$link  ›", CARD) { render(index) })
        })
        box
    }

    private fun overview(page: LinearLayout) = with(ui) {
        val tasks = state.rows("tasks").filter { it.optString("due") == today }
        val greeting = when (LocalTime.now().hour) {
            in 5..11 -> "早上好"
            in 12..17 -> "下午好"
            else -> "晚上好"
        }
        val hero = page.card(fill = BUTTER, border = BUTTER)
        hero.add(row().apply {
            addView(column().apply {
                add(label("$greeting，${name(actor)}", 21, BRAND_DARK, true))
                add(label("今日待办  ${tasks.count { !it.optBoolean("done") }} 项"))
                add(label(active?.optString("title") ?: "暂无生效公约", 14, BRAND))
            }, flex())
            addView(picture("pet_${activePet.key}_idle.png").apply {
                contentDescription = "去小屋"
                setOnClickListener { render(1) }
            }, dp(96), dp(100))
        })
        hero.add(handbookEntry(activePet) { openHandbook() }, full = false)
        val todo = section(page, "今日待办", "生活", 3)
        if (tasks.isEmpty()) todo.add(label("今天还没有安排。"))
        tasks.forEach { taskRow(todo, it, false) }
        val pact = section(page, "生效公约", "公约", 2)
        if (active == null && draft == null) pact.add(label("还没有公约，去提交第一条诉求吧。"))
        listOfNotNull(active, draft).forEach { proposal(pact, it, false) }
        val team = page.card("寝室成员")
        state.rows("members").forEach { person ->
            team.add(row().apply {
                addView(avatar(person.optString("avatar"), person.optString("name")))
                addView(memberLabel(person, person.optString("name")), flex())
            }, 12)
        }
        val ledger = section(page, "公共账本", "生活", 3)
        val bill = bills.firstOrNull()
        if (bill == null) ledger.add(label("没有待结清的账单。"))
        else {
            ledger.add(label("${bill.optString("title")}  ·  ${money(bill.getLong("total_cents"))}", 16, INK, true))
            val share = bill.rows("shares").find { it.optString("member_id") == actor }
            ledger.add(label(if (share == null) "本人未参与" else "我的份额  ${money(share.getLong("cents"))}"))
        }
    }

    private fun covenant(page: LinearLayout) = with(ui) {
        val box = page.card("公开诉求")
        val demands = state.rows("demands").filter { it.optString("visibility", "public") == "public" }
        if (demands.isEmpty()) box.add(label("把希望室友一起遵守的小约定写下来吧。"))
        demands.forEach {
            box.add(label(name(it.optString("member_id")), 13, BRAND, true), 14)
            box.add(label(it.optString("text"), 15), 3)
        }
        box.add(pill("+ 提交诉求", BRAND) {
            val input = field("希望大家一起做到…").apply { setSingleLine(false); minLines = 3 }
            val form = column().apply { pad(18); add(input) }
            val dialog = modal("提交公开诉求", form)
            form.add(pill("公开提交", BRAND) {
                val value = input.text.toString().trim()
                if (value.length < 2) toast("请输入具体诉求")
                else mutate("/demands", json("text" to value)) { dialog.dismiss() }
            })
        }, 14)
        state.rows("proposal_questions").forEach { box.add(label(it.optString("question"), 14, DANGER)) }
        box.add(pill("生成公约草案") { mutate("/proposals/generate") })
        if (draft == null && active == null) page.card("公约").add(label("暂无草案或生效公约。"))
        listOfNotNull(draft, active).forEach { proposal(page.card(), it, true) }
        covenantAlarms(page)
    }

    private fun proposal(box: LinearLayout, p: JSONObject, details: Boolean) = with(ui) {
        val pending = p.optString("status") == "draft"
        val approved = p.strings("approvals")
        val version = p.optInt("version")
        box.add(label("${if (pending) "草案" else "生效中"}  ·  v$version  ${p.optString("title")}", 16, INK, true))
        box.add(badge("${approved.size} / ${people.size} 已确认", if (pending) BUTTER else BRAND_SOFT), full = false)
        val clauses = p.rows("clauses")
        if (details) {
            clauses.forEachIndexed { index, clause ->
                box.add(label("${index + 1}.  ${clause.optString("title")}", 15, BRAND, true), 16)
                box.add(label(clause.optString("text"), 15), 4)
                if (clause.optString("kind") == "quiet") {
                    val scope = clause.optJSONObject("execution_scope") ?: clause
                    val days = scope.strings("weekdays").mapNotNull { it.toIntOrNull()?.let { n -> "一二三四五六日".getOrNull(n) } }
                    val who = scope.strings("member_ids").joinToString("、") { name(it) }.ifBlank { "全体" }
                    val whenText = if (days.isEmpty() || days.size == 7) "每天" else "周" + days.joinToString("、")
                    box.add(label("$whenText  ${clause.optString("start")} – ${clause.optString("end")}  ·  $who", 13, MUTED))
                    listOf("starts_on" to "开始", "ends_on" to "结束").forEach { (key, title) ->
                        if (!clause.isNull(key)) box.add(label("$title  ${clause.optString(key)}"))
                    }
                    clause.strings("exceptions").forEach { box.add(label("例外  $it")) }
                    if (clause.optString("automation") == "manual") box.add(label("仅文字约定"))
                }
            }
            if (!p.isNull("valid_until")) box.add(label("有效至 ${p.optString("valid_until")}"))
            val conflicts = p.strings("conflicts")
            conflicts.forEach { box.add(label(it, 14, DANGER)) }
            if (pending && actor !in approved && conflicts.isEmpty()) {
                box.add(pill("本人确认此版本", BRAND) { mutate("/proposals/${p.getString("id")}/approve") }, 16)
            } else if (pending && actor in approved) box.add(label("你已确认此版本"))
        } else box.add(label(clauses.joinToString(" · ") { it.optString("title") }))
    }

    private fun life(page: LinearLayout) = with(ui) {
        val todo = page.card("公共待办")
        todo.add(pill("+ 新增任务", BRAND) { editTask(null) })
        state.rows("tasks").forEach { taskRow(todo, it, true) }
        val ledger = page.card("公共记账")
        ledger.add(pill("+ 新增账单", BRAND) { newBill() })
        if (bills.isEmpty()) ledger.add(label("暂无待结清账单。"))
        bills.forEach { bill ->
            val box = ledger.card(bill.optString("title"), CREAM, CREAM_BORDER)
            val id = bill.getString("id")
            val settled = bill.strings("settled")
            val shares = bill.rows("shares")
            box.add(label(money(bill.getLong("total_cents")), 21, BRAND, true))
            shares.forEach { share ->
                val who = share.getString("member_id")
                val paid = who in settled
                box.add(row().apply {
                    addView(avatar(member(who)?.optString("avatar").orEmpty(), name(who), 32))
                    addView(memberLabel(member(who), "${name(who)}\n${money(share.getLong("cents"))}"), flex())
                    addView(badge(if (paid) "已结清" else "待结清", if (paid) BRAND_SOFT else BUTTER))
                }, 12)
            }
            if (actor !in settled && shares.any { it.optString("member_id") == actor })
                box.add(pill("确认本人已结清") { mutate("/bills/$id/settle") })
            if (actor == bill.optString("created_by"))
                box.add(pill("撤销账单", DANGER_SOFT) {
                    confirm("撤销账单「${bill.optString("title")}」？") { mutate("/bills/$id/cancel") }
                })
        }
    }

    internal fun confirm(title: String, action: () -> Unit) {
        AlertDialog.Builder(this).setTitle(title).setNegativeButton("取消", null)
            .setPositiveButton("确定") { _, _ -> action() }.show()
    }

    private fun taskRow(box: LinearLayout, task: JSONObject, manage: Boolean) = with(ui) {
        val owner = task.getString("owner")
        val mine = actor == owner
        val done = task.optBoolean("done")
        val title = task.getString("title")
        val id = task.getString("id")
        box.add(row().apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.TOP
            background = shape(CREAM, 14)
            pad(12, 12)
            addView(column().apply {
                gravity = Gravity.CENTER_HORIZONTAL
                addView(avatar(member(owner)?.optString("avatar").orEmpty(), name(owner), 36), dp(36), dp(36))
                add(label(name(owner), 12).apply {
                    gravity = Gravity.CENTER
                    setSingleLine()
                    ellipsize = android.text.TextUtils.TruncateAt.END
                }, 4)
            }, LinearLayout.LayoutParams(dp(64), -2).apply { marginEnd = dp(8) })
            addView(column().apply {
                add(row().apply {
                    gravity = Gravity.CENTER_VERTICAL
                    minimumHeight = dp(36)
                    val check = label(if (done) "✓" else "", 15, CARD, true).apply {
                        gravity = Gravity.CENTER
                        background = shape(if (done) BRAND else CARD, 20, if (mine) BRAND else BRAND_LINE)
                    }
                    addView(FrameLayout(ctx).apply {
                        addView(check, FrameLayout.LayoutParams(dp(24), dp(24), Gravity.CENTER))
                        contentDescription = title + if (done) "，已完成" else "，未完成"
                        if (mine) setOnClickListener { mutate("/tasks/$id/toggle") }
                    }, LinearLayout.LayoutParams(dp(36), dp(36)).apply { marginEnd = dp(6) })
                    addView(label(title, 15, if (done) MUTED else INK, true), flex())
                }, 0)
                if (manage && (mine || actor == task.optString("created_by"))) {
                    add(row().apply {
                        gravity = Gravity.END or Gravity.CENTER_VERTICAL
                        addView(pill("编辑", CARD) { editTask(task) }.apply { pad(12, 5) })
                        addView(pill("删除", DANGER_SOFT) {
                            confirm("删除任务「$title」？") { mutate("/tasks/$id", JSONObject(), "DELETE") }
                        }.apply { pad(12, 5) }, spaced(LinearLayout.LayoutParams(-2, -2)))
                    }, 8)
                }
            }, flex())
        }, 10)
    }

    private fun editTask(task: JSONObject?) = with(ui) {
        val form = column().apply { pad(18) }
        val title = field("任务名称", task?.optString("title").orEmpty())
        form.add(title)
        form.add(label("负责人"))
        val members = people
        val owner = Spinner(ctx).apply {
            adapter = ArrayAdapter(ctx, android.R.layout.simple_spinner_dropdown_item, members.map { it.optString("name") })
            setSelection(members.indexOfFirst { it.optString("id") == (task?.optString("owner") ?: actor) }.coerceAtLeast(0))
        }
        form.addView(owner, -1, dp(52))
        val dialog = modal(if (task == null) "新增任务" else "编辑任务", form)
        form.add(pill("保存", BRAND) {
            val value = title.text.toString().trim()
            if (value.isBlank()) toast("请输入任务名称")
            else {
                val data = json("title" to value, "owner" to members[owner.selectedItemPosition].getString("id"),
                    "due" to (task?.optString("due") ?: today), "standard" to task?.optString("standard").orEmpty())
                if (task == null) mutate("/tasks", data) { dialog.dismiss() }
                else mutate("/tasks/${task.getString("id")}", data, "PUT") { dialog.dismiss() }
            }
        })
    }

    private fun newBill() = with(ui) {
        val form = column().apply { pad(18) }
        val members = people
        val title = field("账单名称")
        val segment = row()
        val fields = column()
        form.add(segment)
        form.add(title)
        form.add(fields)
        fun amount(hint: String) = field(hint).apply {
            inputType = InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_FLAG_DECIMAL
        }
        val total = amount("总金额（元）")
        val checks = members.map { CheckBox(ctx).apply { text = it.optString("name"); isChecked = true } }
        val amounts = members.map { amount("${it.optString("name")} 应付（元）") }
        var manual = false
        fun selectMode(custom: Boolean) {
            manual = custom
            segment.removeAllViews()
            fields.removeAllViews()
            listOf("按人数均分", "手动记账").forEachIndexed { i, text ->
                segment.addView(pill(text, if (manual == (i == 1)) BRAND else BG) { selectMode(i == 1) }, segment.spaced())
            }
            if (manual) {
                fields.add(label("不参与的成员请留空。"))
                amounts.forEach { fields.add(it) }
            } else {
                fields.add(total)
                checks.forEach { fields.add(it, 0) }
            }
        }
        selectMode(false)
        val dialog = modal("新增账单", form)
        form.add(pill("保存账单", BRAND) {
            val body = json("title" to title.text.toString().trim(), "split_mode" to if (manual) "manual" else "equal")
            if (manual) {
                val shares = JSONArray()
                amounts.forEachIndexed { i, input ->
                    if (input.text.isNotBlank()) shares.put(json("member_id" to members[i].getString("id"), "amount" to input.text.toString()))
                }
                body.put("custom_shares", shares)
            } else {
                body.put("amount", total.text.toString())
                body.put("participants", JSONArray(members.filterIndexed { i, _ -> checks[i].isChecked }.map { it.getString("id") }))
            }
            mutate("/bills", body) { dialog.dismiss() }
        })
    }

    private fun settings(page: LinearLayout, openPanel: String?) = with(ui) {
        val me = member(actor)
        val identity = state.optJSONObject("identity")
        profileHero(page, me, identity, connected)
        val items = achievements(identity)
        val count = items.count { it.optBoolean("unlocked") }
        fun panel(title: String, summary: String): LinearLayout {
            val box = page.card()
            box.pad(14, 8)
            val headerRow = row()
            val detail = label(summary, 12, MUTED)
            if (title == "通知与提醒权限") reminderSummary = detail
            val arrow = label("", 17, BRAND)
            val body = column().apply { setPadding(0, 0, 0, dp(8)) }
            fun expand(open: Boolean) {
                expanded[title] = open
                arrow.text = if (open) "  ▾" else "  ▸"
                body.visibility = if (open) View.VISIBLE else View.GONE
            }
            headerRow.minimumHeight = dp(44)
            headerRow.addView(label(title, 16, INK, true), flex())
            headerRow.addView(detail)
            headerRow.addView(arrow)
            box.add(headerRow)
            box.add(body)
            expand(expanded[title] == true)
            if (title == openPanel) box.post { (page.parent as? ScrollView)?.smoothScrollTo(0, box.top) }
            headerRow.setOnClickListener {
                android.transition.TransitionManager.beginDelayedTransition(page,
                    android.transition.AutoTransition().apply { duration = 90 })
                expand(body.visibility != View.VISIBLE)
            }
            return body
        }
        profilePicker(panel("个人资料", "修改资料"), me)
        val cloud = paired && !usingLan
        val lan = paired && usingLan
        val ascii = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD
        fun asciiField(title: String, value: String) = field(title, value).apply {
            inputType = ascii
            imeOptions = android.view.inputmethod.EditorInfo.IME_FLAG_FORCE_ASCII
        }
        val cloudAddress = asciiField("云端服务器地址", cloudDraft ?: Store.get(ctx, "cloud_address").ifBlank {
            if (cloud) Store.get(ctx, "base").ifBlank { defaultCloudBase } else defaultCloudBase
        })
        val account = panel(ACCOUNT_PANEL, if (cloud) "已登录" else "离线模式")
        val pending = OfflineStore.pendingCount(ctx)
        var saveAccount: (() -> Unit)? = null
        if (cloud) {
            account.add(label("当前账号：${Store.get(ctx, "member_name").ifBlank { name(actor) }}", 16, INK, true))
            if (pending > 0) account.add(badge("待同步 $pending 项", BUTTER), full = false)
            account.add(row().apply {
                addView(pill("本地同步到云端", BRAND) {
                    confirm("确认将当前手机本地存档上传覆盖该账号的云端存档？云端原有存档将被本机数据替换。") { pushArchiveToCloud() }
                }, spaced())
                addView(pill("云端覆盖本地存档", BRAND_SOFT) {
                    confirm("确认用该账号的云端存档覆盖当前手机本地存档？本机尚未上传的数据将被替换。") { pullArchiveFromCloud() }
                }, spaced())
            })
            account.add(pill("退出账号（切回离线）", DANGER_SOFT) {
                confirm("退出账号并保留本机数据？") { logout() }
            })
        } else {
            account.add(label("每个账号独立拥有本地与云端双存档，可随时手动确认同步；宠物进度和成就称号跟随账号保存。"))
            val user = asciiField("账号 (1-20 个字符)", userDraft)
            val password = field("密码 (6 位以上)").apply {
                inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
            }
            val nickname = field("昵称 (注册时选填)", nickDraft)
            account.add(user)
            account.add(password, 0)
            account.add(nickname, 0)
            saveAccount = {
                userDraft = user.text.toString()
                nickDraft = nickname.text.toString()
            }
            fun authenticate(register: Boolean) {
                cloudAuth(cloudAddress.text.toString(), user.text.toString(), password.text.toString(),
                    nickname.text.toString(), register)
            }
            account.add(row().apply {
                addView(pill("登录", BRAND) { authenticate(false) }, spaced())
                addView(pill("注册新账号", BRAND_SOFT) { authenticate(true) }, spaced())
            })
        }

        val connect = panel(DORM_PANEL, when {
            cloud -> "云端房间"
            lan -> "局域网已连"
            else -> "未联机"
        })
        val modes = row().apply {
            background = shape(0xFFEEF3EC.toInt(), 13, 0xFFD5E2D8.toInt())
            pad(3)
        }
        connect.add(modes)
        val cloudBody = column()
        val lanBody = column()
        connect.add(cloudBody)
        connect.add(lanBody)
        cloudBody.add(label("跨网互通，默认连接宿伴云端服务器，输入 6 位房间号即可加入寝室。"))
        val rooms = column()
        if (cloud) {
            cloudBody.add(rooms, 0)
        } else {
            val tip = cloudBody.card(fill = BUTTER)
            tip.add(label("请先在「账号与云端存档」登录云端账号，再创建或加入云端寝室。"))
            tip.add(pill("前往「账号与云端存档」登录", BRAND) {
                expanded[DORM_PANEL] = false
                render(4, openPanel = ACCOUNT_PANEL)
            })
        }
        cloudAddress.visibility = View.GONE
        val advanced = pill("高级：云端服务器地址 ▸", BG) {}
        advanced.setOnClickListener {
            val show = cloudAddress.visibility == View.GONE
            cloudAddress.visibility = if (show) View.VISIBLE else View.GONE
            advanced.text = if (show) "高级：云端服务器地址 ▾" else "高级：云端服务器地址 ▸"
        }
        cloudBody.add(advanced, full = false)
        cloudBody.add(cloudAddress)

        lanBody.add(label("同一宿舍 Wi-Fi 下直连电脑宿主，需填写房主局域网地址与 10 位配对码。"))
        val lanAddress = asciiField("局域网地址 https://地址:8766", lanDraft ?: Store.get(ctx, "lan_address").ifBlank {
            if (usingLan) Store.get(ctx, "base") else ""
        })
        val allow = CheckBox(ctx).apply {
            setText(R.string.allow_http_test)
            textSize = 13f
            setTextColor(INK2)
            buttonTintList = android.content.res.ColorStateList.valueOf(BRAND)
            isChecked = httpDraft ?: Store.prefs(ctx).getBoolean("allow_http", false)
        }
        val code = field("电脑显示的 10 位配对码", codeDraft).apply {
            inputType = ascii or InputType.TYPE_TEXT_FLAG_CAP_CHARACTERS
            filters = arrayOf(InputFilter.LengthFilter(10))
            imeOptions = android.view.inputmethod.EditorInfo.IME_FLAG_FORCE_ASCII
        }
        lanBody.add(lanAddress)
        lanBody.add(allow, 0)
        lanBody.add(code, 0)
        lanBody.add(pill("使用配对码绑定这台手机", BRAND) {
            pair(lanAddress.text.toString(), code.text.toString().trim().uppercase(), allow.isChecked)
        })
        if (lan) {
            if (pending > 0) lanBody.add(badge(if (legacyHost) "宿主不支持同步（待同步 $pending 项）" else "待同步 $pending 项", BUTTER))
            lanBody.add(pill("解除局域网绑定", DANGER_SOFT) {
                confirm("解除局域网绑定并保留本机数据？") { logout() }
            })
        }
        saveConnection = {
            saveAccount?.invoke()
            cloudDraft = cloudAddress.text.toString()
            lanDraft = lanAddress.text.toString()
            codeDraft = code.text.toString()
            httpDraft = allow.isChecked
        }
        fun selectMode(selectLan: Boolean) {
            lanMode = selectLan
            cloudBody.visibility = if (selectLan) View.GONE else View.VISIBLE
            lanBody.visibility = if (selectLan) View.VISIBLE else View.GONE
            for (i in 0 until modes.childCount) {
                val active = (i == 1) == selectLan
                (modes.getChildAt(i) as Button).apply {
                    isSelected = active
                    background = shape(if (active) BRAND else android.graphics.Color.TRANSPARENT, 10)
                    setTextColor(if (active) android.graphics.Color.WHITE else BRAND_DARK)
                    setTypeface(null, if (active) android.graphics.Typeface.BOLD else android.graphics.Typeface.NORMAL)
                }
            }
            if (cloud && !selectLan && rooms.childCount == 0) cloudRoomSection(rooms)
        }
        modes.addView(pill("☁️ 云端服务器") { selectMode(false) }, flex())
        modes.addView(pill("📡 局域网联机") { selectMode(true) }, flex())
        selectMode(lanMode)

        val chars = identity?.optJSONObject("growth")?.rows("characters").orEmpty()
        val unlockedPets = chars.count { it.optBoolean("unlocked") }.coerceAtLeast(1)
        val totalPets = if (chars.any { it.optString("key") == "soy_milk" && it.optBoolean("unlocked") }) 6 else 5
        petRoster(panel("奶家伙伴", "已解锁 $unlockedPets / $totalPets"), identity)
        medalGrid(panel("成就与称号", "已解锁 $count / ${items.size}"), items, identity)
        modelConfigSection(panel("模型与 AI 配置", DirectLlm.summary(ctx, state, connected).take(24)))
        val access = panel("通知与提醒权限", "")
        access.add(label("用于接收寝室公约定时广播、值日提醒与室友留言，不采集任何手机使用记录。"))
        val permissions = label("", 14, BRAND, true)
        access.add(permissions)
        access.add(pill("允许提醒通知") { requestReminderAccess() })
        access.add(pill("开启后台提醒接收", BRAND) { startCollector(true) }, 16)
        access.add(pill("停止后台提醒接收", DANGER_SOFT) {
            stopService(Intent(ctx, CollectorService::class.java))
            toast("已请求停止后台提醒接收")
        })
        live = {
            reminderSummary?.text = if (CollectorService.collecting) "运行中" else "未开启"
            val notify = getSystemService(NotificationManager::class.java).areNotificationsEnabled()
            permissions.text = getString(R.string.permission_status, if (notify) "已允许" else "未允许")
        }
        live?.invoke()
        val prefs = panel("通知偏好", if (me != null) "提醒设备" else "待同步")
        if (me != null) preferences(prefs, me) else prefs.add(label("完成寝室联机后可设置偏好。"))
        page.add(label("Soulband  ·  Milk Edition  v0.8.1", 12, MUTED).apply { gravity = Gravity.CENTER }, 18)
    }

    private fun preferences(box: LinearLayout, me: JSONObject) = with(ui) {
        fun choices(title: String, labels: List<String>, selected: Int, action: (Int) -> Unit) {
            box.add(label(title, 15, INK, true), 18)
            labels.indices.chunked(2).forEach { pair ->
                box.add(row().apply {
                    pair.forEach { i ->
                        addView(pill(labels[i], if (i == selected) BRAND else BRAND_SOFT) { action(i) },
                            spaced())
                    }
                })
            }
        }
        val policies = listOf("active", "all", "pc", "phone")
        choices("通知偏好", listOf("优先活动设备", "两端", "仅电脑", "仅手机"), policies.indexOf(me.optString("notify"))) {
            mutate("/notification-preference", json("strategy" to policies[it]), "PUT")
        }
    }

    private fun startCollector(notificationsOnly: Boolean) {
        if (!paired || pairing) return toast("请先完成配对")
        runCatching {
            startForegroundService(Intent(this, CollectorService::class.java).putExtra("notifications_only", notificationsOnly))
        }.onFailure { toast(it.message ?: "无法启动服务") }
    }

    private var pairing = false
    private fun restoreAccount() {
        state = OfflineStore.forAccount(this, state)
        pendingChanges = OfflineStore.isDirty(this)
        OfflineStore.bindActor(this, state, Store.get(this, "member_id"), Store.get(this, "member_name"))
    }

    private fun finishAuth(message: String) {
        pairing = false
        session++
        refreshing = false
        refreshPending = false
        saveConnection = null
        lanMode = usingLan
        cloudDraft = null
        lanDraft = null
        codeDraft = ""
        userDraft = ""
        nickDraft = ""
        httpDraft = null
        connected = false
        expanded.clear()
        legacyHost = false
        restoreAccount()
        growthBefore = null
        lastPlay = -60000L
        petRoom = PetRoomView(this)
        inbox = emptyList()
        unread.visibility = View.GONE
        toast(message)
        render(0)
        refresh()
    }

    private fun pushArchiveToCloud() {
        if (!paired) return toast("请先登录云端账号")
        val payload = OfflineStore.buildPushPayload(state, actor)
        request("/mobile/sync", payload, failed = { toast("上传失败：$it") }) {
            OfflineStore.clearPending(this)
            toast("已将手机本地存档上传覆盖至云端")
            refresh(automatic = true)
        }
    }

    private fun pullArchiveFromCloud() {
        if (!paired) return toast("请先登录云端账号")
        request("/mobile/sync", json("mode" to "pull"), failed = { toast("拉取失败：$it") }) {
            OfflineStore.clearPending(this)
            request("/state", failed = { toast("刷新存档失败：$it") }) { next ->
                connected = true
                state = next
                OfflineStore.saveState(this, next)
                toast("已用云端存档覆盖手机本地存档")
                render(tab)
            }
        }
    }

    private fun logout() {
        if (pairing) return
        stopService(Intent(this, CollectorService::class.java))
        Store.prefs(this).edit().remove("token").remove("member_name").remove("member_id").apply()
        session++
        connected = false
        refreshing = false
        refreshPending = false
        legacyHost = false
        inbox = emptyList()
        unread.visibility = View.GONE
        toast(if (usingLan) "已解除局域网绑定" else "已退出账号")
        render(4)
    }

    private fun cloudAuth(address: String, username: String, password: String, nickname: String, register: Boolean) {
        val u = username.trim()
        if (u.isEmpty()) return toast("请输入账号")
        if (password.length < 6) return toast("密码至少需要 6 位")
        if (pairing) return
        pairing = true
        stopService(Intent(this, CollectorService::class.java))
        val endpoint = if (register) "/api/mobile/register" else "/api/mobile/login"
        val payload = json("username" to u, "password" to password, "installation_id" to Store.installation(this))
        if (register && nickname.isNotBlank()) payload.put("nickname", nickname.trim())
        execute({
            val base = Api.validateBase(address, allowHttp = false)
            val result = Api.request(base, endpoint, body = payload)
            val saved = Store.prefs(this).edit().putString("base", base).putString("token", result.getString("token"))
                .putString("member_name", result.getString("member_name")).putString("member_id", result.getString("member_id"))
                .putString("connection_mode", "cloud").putString("cloud_address", base).putBoolean("allow_http", false)
                .putStringSet("shown", emptySet()).commit()
            check(saved) { "无法保存登录凭据，请重试" }
            result
        }, failed = {
            pairing = false
            toast((if (register) "注册失败：" else "登录失败：") + it)
        }) {
            finishAuth(if (register) "注册成功，欢迎加入寝室！" else "登录成功，欢迎回来！")
        }
    }

    private fun pair(address: String, code: String, allow: Boolean) {
        if (code.length != 10) return toast("请输入电脑显示的 10 位配对码")
        if (pairing) return
        pairing = true
        stopService(Intent(this, CollectorService::class.java))
        execute({
            val base = Api.validateBase(address, allow)
            val result = Api.request(base, "/api/mobile/pair", body = json("code" to code, "installation_id" to Store.installation(this)))
            val saved = Store.prefs(this).edit().putString("base", base).putString("token", result.getString("token"))
                .putString("member_name", result.getString("member_name")).putString("member_id", result.getString("member_id"))
                .putString("connection_mode", "lan").putString("lan_address", base).putBoolean("allow_http", allow)
                .putStringSet("shown", emptySet()).commit()
            check(saved) { "无法保存配对凭据，请重新配对" }
            result
        }, failed = {
            pairing = false
            toast("配对失败：$it")
        }) {
            finishAuth("绑定成功，可在「我的」开启后台提醒接收")
        }
    }

    override fun onSaveInstanceState(outState: Bundle) {
        outState.putInt("tab", tab)
        super.onSaveInstanceState(outState)
    }

    override fun onUserInteraction() {
        super.onUserInteraction()
        Store.prefs(this).edit().putLong("own_touch", System.currentTimeMillis()).apply()
    }
    override fun onResume() {
        super.onResume()
        handler.post(ticker)
        if (paired && !refreshing) refresh(automatic = true)
    }
    override fun onPause() {
        handler.removeCallbacks(ticker)
        super.onPause()
    }
    override fun onDestroy() {
        images.shutdownNow()
        worker.shutdown()
        super.onDestroy()
    }
}

package cn.soulband.app

import android.app.Activity
import android.app.AlertDialog
import android.text.InputType
import android.view.View
import android.widget.*
import org.json.JSONArray
import org.json.JSONObject
import java.time.LocalDate

/** Native editor for the same task settings used by desktop and mobile web. */
class TaskSettingsUi(
    private val activity: Activity,
    private val state: JSONObject,
    private val actor: String,
    private val mutate: (String, JSONObject, String) -> Unit
) {
    private fun entries(key: String): List<JSONObject> {
        val array = state.optJSONArray(key) ?: JSONArray()
        return (0 until array.length()).map { array.getJSONObject(it) }
    }
    private fun ids(array: JSONArray) = (0 until array.length()).map { array.getString(it) }
    private fun dp(n: Int) = (n * activity.resources.displayMetrics.density).toInt()
    private fun name(id: String) = entries("members").firstOrNull { it.getString("id") == id }?.getString("name") ?: id
    private fun text(value: String) = TextView(activity).apply { text = value; setPadding(0, dp(10), 0, dp(6)) }
    private fun box() = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(20), dp(10), dp(20), dp(16)) }
    private fun input(parent: LinearLayout, title: String, value: String): EditText {
        parent.addView(text(title))
        return EditText(activity).apply { setText(value); contentDescription = title; parent.addView(this) }
    }
    private fun select(parent: LinearLayout, title: String, labels: List<String>): Spinner {
        parent.addView(text(title))
        return Spinner(activity).apply {
            contentDescription = title
            adapter = ArrayAdapter(activity, android.R.layout.simple_spinner_dropdown_item, labels)
            parent.addView(this)
        }
    }
    private fun showForm(title: String, body: LinearLayout, save: () -> Boolean) {
        val dialog = AlertDialog.Builder(activity).setTitle(title)
            .setView(ScrollView(activity).apply { addView(body) })
            .setPositiveButton("保存", null).setNegativeButton("取消", null).create()
        dialog.setOnShowListener { dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener { if (save()) dialog.dismiss() } }
        dialog.show()
    }
    private fun error(value: String): Boolean { Toast.makeText(activity, value, Toast.LENGTH_LONG).show(); return false }

    fun manager() {
        val settings = entries("task_settings").filter { it.optString("created_by") == actor }
        AlertDialog.Builder(activity).setTitle("任务设置")
            .setItems((listOf("新建任务设置") + settings.map { it.getString("title") }).toTypedArray()) { _, index ->
                if (index == 0) editSetting(null) else {
                    val setting = settings[index - 1]
                    AlertDialog.Builder(activity).setTitle(setting.getString("title"))
                        .setItems(arrayOf("编辑任务设置", "删除设置，保留已生成任务")) { _, action ->
                            if (action == 0) editSetting(setting) else remove(setting, true)
                        }.setNegativeButton("取消", null).show()
                }
            }.setNegativeButton("取消", null).show()
    }

    private fun editSetting(setting: JSONObject?) {
        val content = box()
        val allMembers = entries("members").map { it.getString("id") }
        val selectedIds = setting?.getJSONArray("members")?.let(::ids) ?: allMembers
        val order = (selectedIds + allMembers.filter { it !in selectedIds }).toMutableList()
        val selected = selectedIds.toMutableSet()
        val sourceTasks = entries("tasks").distinctBy { it.getString("title") }
        val source = if (setting == null) select(content, "指定任务", listOf("填写新任务") + sourceTasks.map { it.getString("title") }) else null
        val title = input(content, "任务名称", setting?.optString("title") ?: "")
        val standard = input(content, "完成标准", setting?.optString("standard") ?: "由相关成员检查完成情况")
        source?.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
            override fun onNothingSelected(parent: AdapterView<*>?) {}
            override fun onItemSelected(parent: AdapterView<*>?, view: View?, position: Int, id: Long) {
                if (position > 0) {
                    title.setText(sourceTasks[position - 1].getString("title"))
                    standard.setText(sourceTasks[position - 1].optString("standard", "由相关成员检查完成情况"))
                }
            }
        }
        val mode = select(content, "排班方式", listOf("按天数一次排班", "每日自动循环"))
        mode.setSelection(if (setting?.optString("mode") == "daily") 1 else 0)
        val start = input(content, "开始日期 YYYY-MM-DD", setting?.optString("start") ?: state.getJSONObject("clock").getString("date"))
        val dayLabel = text("排班天数（1—365）"); content.addView(dayLabel)
        val days = EditText(activity).apply {
            setText((setting?.optInt("days") ?: 7).toString()); inputType = InputType.TYPE_CLASS_NUMBER
            contentDescription = "排班天数"; content.addView(this)
        }
        val enabled = CheckBox(activity).apply { text = "启用每日循环"; isChecked = setting?.optBoolean("enabled") ?: true; content.addView(this) }
        val dailyNote = text("每天北京时间 08:00 仅添加当天任务。宿主当天晚启动时补上当天，不补停机错过的历史日期；演示模式按业务时钟运行。")
        content.addView(dailyNote)
        mode.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
            override fun onNothingSelected(parent: AdapterView<*>?) {}
            override fun onItemSelected(parent: AdapterView<*>?, view: View?, position: Int, id: Long) {
                days.visibility = if (position == 0) View.VISIBLE else View.GONE
                dayLabel.visibility = days.visibility
                enabled.visibility = if (position == 1) View.VISIBLE else View.GONE
                dailyNote.visibility = enabled.visibility
            }
        }
        content.addView(text("值班人员范围及顺序"))
        val people = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL; content.addView(this) }
        fun renderMembers() {
            people.removeAllViews()
            val active = order.filter { it in selected }
            order.forEach { id ->
                val row = LinearLayout(activity).apply { orientation = LinearLayout.HORIZONTAL }
                val index = active.indexOf(id)
                val check = CheckBox(activity).apply {
                    text = name(id) + if (index >= 0) " · 第 ${index + 1} 位" else " · 未参与"
                    isChecked = id in selected
                    setOnCheckedChangeListener { _, checked -> if (checked) selected.add(id) else selected.remove(id); renderMembers() }
                }
                row.addView(check, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
                listOf(-1 to "↑", 1 to "↓").forEach { (direction, label) ->
                    row.addView(Button(activity).apply {
                        stateListAnimator = null
                        elevation = 0f
                        minHeight = 0
                        minWidth = 0
                        text = label; contentDescription = (if (direction < 0) "上移" else "下移") + name(id)
                        isEnabled = index >= 0 && index + direction in active.indices
                        setOnClickListener {
                            val other = active[index + direction]
                            val a = order.indexOf(id); val b = order.indexOf(other)
                            order[a] = other; order[b] = id; renderMembers()
                        }
                    }, LinearLayout.LayoutParams(dp(48), LinearLayout.LayoutParams.WRAP_CONTENT).apply { marginStart = dp(8) })
                }
                people.addView(row)
            }
        }
        renderMembers()
        content.addView(text("修改只影响后续生成，已有任务保留。同一天已经生成或删除的任务不会重复添加，可在任务清单逐项编辑。"))
        showForm("任务设置", content) {
            val peopleIds = order.filter { it in selected }
            val count = if (mode.selectedItemPosition == 1) setting?.optInt("days", 7) ?: 7 else days.text.toString().toIntOrNull()
            val day = start.text.toString().trim()
            val validDate = try { LocalDate.parse(day).toString() == day } catch (_: Exception) { false }
            when {
                title.text.toString().isBlank() -> error("请填写任务名称")
                title.length() > 120 || standard.length() > 500 -> error("任务名称最多 120 字，完成标准最多 500 字")
                !validDate -> error("请填写有效的 YYYY-MM-DD 日期")
                peopleIds.isEmpty() -> error("至少选择一位值班人员")
                count == null || count !in 1..365 -> error("排班天数需为 1—365")
                else -> {
                    val body = JSONObject().put("title", title.text.toString().trim()).put("standard", standard.text.toString().trim())
                        .put("start", day).put("mode", if (mode.selectedItemPosition == 1) "daily" else "batch")
                        .put("days", count).put("members", JSONArray(peopleIds)).put("enabled", mode.selectedItemPosition == 0 || enabled.isChecked)
                        .put("revision", setting?.optInt("revision", 1) ?: 1)
                    mutate("/task-settings" + (setting?.let { "/" + it.getString("id") } ?: ""), body, if (setting == null) "POST" else "PUT")
                    true
                }
            }
        }
    }

    fun editTask(task: JSONObject) {
        val content = box()
        val title = input(content, "任务名称", task.getString("title"))
        val members = entries("members")
        val owner = select(content, "负责人", members.map { it.getString("name") })
        owner.setSelection(members.indexOfFirst { it.getString("id") == task.getString("owner") }.coerceAtLeast(0))
        val originalDue = task.getString("due")
        val due = input(content, "到期日期 YYYY-MM-DD", if (originalDue.matches(Regex("\\d{4}-\\d{2}-\\d{2}"))) originalDue else state.getJSONObject("clock").getString("date"))
        val standard = input(content, "完成标准", task.optString("standard"))
        content.addView(text("只修改这一次，后续排班不变；待审批的关联互换将取消。"))
        showForm("编辑单次任务", content) {
            val validDate = try { LocalDate.parse(due.text.toString()); true } catch (_: Exception) { false }
            when {
                title.text.toString().isBlank() -> error("请填写任务名称")
                !validDate -> error("请填写有效日期")
                else -> {
                    mutate("/tasks/" + task.getString("id"), JSONObject().put("title", title.text.toString().trim())
                        .put("owner", members[owner.selectedItemPosition].getString("id")).put("due", due.text.toString())
                        .put("standard", standard.text.toString()), "PUT")
                    true
                }
            }
        }
    }

    fun remove(record: JSONObject, setting: Boolean = false) {
        AlertDialog.Builder(activity).setTitle(if (setting) "删除任务设置" else "删除公共任务")
            .setMessage("确认删除“${record.getString("title")}”？\n" + if (setting)
                "停止后续生成，已经生成的任务保留。" else "只删除这一次，后续循环排班不变；待审批的关联互换将取消。")
            .setPositiveButton("确认删除") { _, _ -> mutate((if (setting) "/task-settings/" else "/tasks/") + record.getString("id"), JSONObject(), "DELETE") }
            .setNegativeButton("取消", null).show()
    }
}

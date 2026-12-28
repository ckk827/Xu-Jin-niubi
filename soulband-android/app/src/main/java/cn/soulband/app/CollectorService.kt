package cn.soulband.app

import android.app.*
import android.content.*
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import org.json.JSONObject
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

class CollectorService : Service() {
    companion object { @Volatile var collecting = false; private set }
    private val worker = Executors.newSingleThreadScheduledExecutor()
    private var base = ""
    private var token = ""
    @Volatile private var running = false
    override fun onCreate() {
        super.onCreate()
        val manager = getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(NotificationChannel("collection", "后台提醒接收", NotificationManager.IMPORTANCE_LOW))
        manager.createNotificationChannel(NotificationChannel("reminders", "宿舍公约提醒", NotificationManager.IMPORTANCE_DEFAULT))
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == "pause") { stopSelf(); return START_NOT_STICKY }
        val wasRunning = running
        base = Store.get(this, "base")
        token = Store.get(this, "token")
        val open = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val pause = PendingIntent.getService(this, 1, Intent(this, CollectorService::class.java).setAction("pause"), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val notification = Notification.Builder(this, "collection").setSmallIcon(android.R.drawable.ic_dialog_info)
            .setContentTitle("宿伴 · 正在接收留言与提醒")
            .setContentText("点击查看，可随时停止后台接收")
            .setOngoing(true).setContentIntent(open).addAction(Notification.Action.Builder(null, "暂停", pause).build()).build()
        if (Build.VERSION.SDK_INT >= 34) startForeground(1, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
        else startForeground(1, notification)
        if (base.isBlank() || token.isBlank()) { stopSelf(); return START_NOT_STICKY }
        running = true
        collecting = true
        Store.put(this, "running", "true")
        if (!wasRunning) worker.scheduleWithFixedDelay({
            if (running) try {
                deliverReminders()
            } catch (_: Exception) {
                // Retry on the next poll after transient network failures.
            }
        }, 0, 15, TimeUnit.SECONDS)
        return START_NOT_STICKY
    }

    private fun deliverReminders() {
        val data = Api.request(base, "/api/mobile/inbox", token)
        val items = data.getJSONArray("items")
        val seen = Store.prefs(this).getStringSet("shown", emptySet())!!.toMutableSet()
        for (i in 0 until items.length()) {
            if (!running) return
            val item = items.getJSONObject(i)
            val id = item.getString("id")
            // Receipt records client reception, not visibility or user agreement.
            if (!seen.contains("received-$id")) {
                Api.request(base, "/api/reminders/$id/delivered", token, JSONObject().put("device", "phone"))
                seen.add("received-$id")
            }
            if (item.getBoolean("read")) getSystemService(NotificationManager::class.java).cancel("soulband-$id", 2)
            if (!item.getBoolean("read") && !seen.contains(id)) {
                val open = PendingIntent.getActivity(this, id.hashCode(), Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
                val n = Notification.Builder(this, "reminders").setSmallIcon(android.R.drawable.ic_dialog_info)
                    .setContentTitle(if (item.optString("kind") == "peer_message") "宿伴 · 舍友留言" else "宿伴 · 公约提醒").setContentText(item.getString("message"))
                    .setStyle(Notification.BigTextStyle().bigText(item.getString("message")))
                    .setContentIntent(open).setAutoCancel(true).build()
                val manager = getSystemService(NotificationManager::class.java)
                if (manager.areNotificationsEnabled()) {
                    manager.notify("soulband-$id", 2, n)
                    seen.add(id)
                }
            }
        }
        Store.prefs(this).edit().putStringSet("shown", seen.takeLastSafe(100)).apply()
    }

    private fun Set<String>.takeLastSafe(count: Int): Set<String> = toList().takeLast(count).toSet()

    override fun onDestroy() {
        running = false
        collecting = false
        Store.put(this, "running", "false")
        worker.shutdown()
        stopForeground(STOP_FOREGROUND_REMOVE)
        super.onDestroy()
    }
    override fun onBind(intent: Intent?): IBinder? = null
}

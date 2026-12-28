package cn.soulband.app

import android.Manifest
import android.app.Activity
import android.app.NotificationManager
import android.content.Intent
import android.os.Build
import android.provider.Settings

internal fun Activity.requestReminderAccess() {
    val prefs = Store.prefs(this)
    if (Build.VERSION.SDK_INT >= 33 && !getSystemService(NotificationManager::class.java).areNotificationsEnabled()
        && !prefs.getBoolean("notification_requested", false)) {
        prefs.edit().putBoolean("notification_requested", true).apply()
        requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 12)
    } else {
        startActivity(Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, packageName))
    }
}

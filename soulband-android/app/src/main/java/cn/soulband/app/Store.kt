package cn.soulband.app

import android.content.Context
import android.content.pm.ApplicationInfo
import android.security.NetworkSecurityPolicy
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.InetAddress
import java.net.URI
import java.util.UUID

object Store {
    // This module does not generate BuildConfig.DEBUG. Fail closed until a Context is available.
    @Volatile private var app: Context? = null
    fun prefs(c: Context): android.content.SharedPreferences {
        val context = c.applicationContext
        app = context
        return context.getSharedPreferences("soulband", Context.MODE_PRIVATE)
    }

    fun debugHttpEnabled(): Boolean {
        val context = app ?: return false
        return (context.applicationInfo.flags and ApplicationInfo.FLAG_DEBUGGABLE) != 0 &&
            NetworkSecurityPolicy.getInstance().isCleartextTrafficPermitted
    }

    fun savedHttpConsent(base: String): Boolean {
        val settings = prefs(app ?: return false)
        return settings.getBoolean("allow_http", false) && settings.getString("base", "") == base
    }
    fun get(c: Context, key: String) = prefs(c).getString(key, "") ?: ""
    fun put(c: Context, key: String, value: String) { prefs(c).edit().putString(key, value).apply() }
    @Synchronized fun nextSequence(c: Context): Long {
        val p = prefs(c)
        val n = p.getLong("sequence", 0) + 1
        check(p.edit().putLong("sequence", n).commit()) { "无法保存采样序号" }
        return n
    }
    fun installation(c: Context): String {
        if (get(c, "installation").isEmpty()) put(c, "installation", UUID.randomUUID().toString())
        return get(c, "installation")
    }
}

object Api {
    class HttpError(val status: Int, detail: String) : IllegalStateException(detail)
    fun validateBase(value: String, allowHttp: Boolean): String {
        val normalized = value.trim()
            .replace('：', ':')
            .replace('。', '.')
            .replace('／', '/')
            .replace('、', '/')
            .trimEnd('/')
        val uri = URI(normalized)
        require(uri.scheme in listOf("http", "https") && !uri.host.isNullOrEmpty() && uri.userInfo == null && uri.query == null && uri.fragment == null && uri.path.orEmpty() in listOf("", "/")) { "请输入 http(s)://宿主机地址:端口，不要附带路径或凭据" }
        if (uri.scheme == "http") {
            require(Store.debugHttpEnabled()) { "发行版仅支持 HTTPS" }
            require(allowHttp) { "局域网 HTTP 测试需要明确勾选同意" }
            require(InetAddress.getAllByName(uri.host).all { it.isSiteLocalAddress || it.isLoopbackAddress || it.isLinkLocalAddress }) { "HTTP 测试只允许局域网地址；外部服务请使用 HTTPS" }
        }
        return uri.toString().trimEnd('/')
    }
    fun request(base: String, path: String, token: String = "", body: JSONObject? = null, method: String = if (body == null) "GET" else "POST"): JSONObject =
        exchange(base, path, token, body, method) { stream ->
            JSONObject(stream.bufferedReader(Charsets.UTF_8).readText())
        }

    fun avatar(base: String, token: String, file: String): android.graphics.Bitmap {
        require(file.matches(Regex("[a-zA-Z0-9_-]{8,64}[.](png|webp|jpg)")))
        return exchange(base, "/api/avatars/$file", token, null, "GET", "image/*") { input ->
            val bytes = java.io.ByteArrayOutputStream()
            val chunk = ByteArray(8192)
            while (true) {
                val n = input.read(chunk)
                if (n < 0) break
                require(bytes.size() + n <= 512 * 1024)
                bytes.write(chunk, 0, n)
            }
            squareAvatar(android.graphics.ImageDecoder.createSource(java.nio.ByteBuffer.wrap(bytes.toByteArray())))
        }
    }

    private fun <T> exchange(base: String, path: String, token: String, body: JSONObject?, method: String,
                             accept: String = "application/json", read: (java.io.InputStream) -> T): T {
        // Pairing was just checked against the checkbox. Recheck stored consent for later requests.
        val pairing = path in listOf("/api/mobile/pair", "/api/mobile/login", "/api/mobile/register") && token.isEmpty()
        val checkedBase = validateBase(base, pairing || Store.savedHttpConsent(base))
        val connection = URI(checkedBase + path).toURL().openConnection() as HttpURLConnection
        try {
            connection.connectTimeout = 4000
            connection.readTimeout = when {
                path.startsWith("/api/assistant") || path.startsWith("/api/settings/test") ||
                    path.startsWith("/api/proposals/generate") || path.startsWith("/api/negotiations/") -> 90000
                accept == "image/*" -> 6000
                else -> 10000
            }
            connection.instanceFollowRedirects = false
            connection.setRequestProperty("Accept", accept)
            if (token.isNotEmpty()) connection.setRequestProperty("Authorization", "Bearer $token")
            if (body != null) {
                connection.requestMethod = method
                connection.doOutput = true
                connection.setRequestProperty("Content-Type", "application/json; charset=utf-8")
                connection.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
            }
            val code = connection.responseCode
            if (code in 200..299) return connection.inputStream.use(read)
            val text = connection.errorStream?.bufferedReader(Charsets.UTF_8)?.use { it.readText() } ?: ""
            val detail = runCatching { JSONObject(text).optString("detail", "HTTP $code") }.getOrDefault("HTTP $code")
            throw HttpError(code, detail.take(200))
        } finally { connection.disconnect() }
    }
}

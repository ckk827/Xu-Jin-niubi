package cn.soulband.app

import android.content.Context
import android.media.AudioAttributes
import android.media.MediaPlayer
import android.media.SoundPool

internal class RoomSound(private val context: Context) {
    var muted: Boolean = false
        set(value) {
            field = value
            if (value) stopAll()
        }

    private val pool = SoundPool.Builder()
        .setMaxStreams(6)
        .setAudioAttributes(
            AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_GAME)
                .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                .build()
        )
        .build()

    private val lastPlay = mutableMapOf<String, Long>()
    private val loaded = mutableMapOf<String, Int>()
    private val ready = mutableSetOf<Int>()
    private val pending = mutableMapOf<Int, Float>()
    private var music: MediaPlayer? = null
    private var activeStreams = mutableListOf<Int>()

    init {
        pool.setOnLoadCompleteListener { sp, sampleId, status ->
            if (status == 0) {
                ready.add(sampleId)
                val vol = pending.remove(sampleId)
                if (vol != null && !muted) {
                    val sid = sp.play(sampleId, vol, vol, 1, 0, 1f)
                    if (sid != 0) activeStreams.add(sid)
                }
            }
        }
    }

    private fun volumeFor(name: String): Float = when {
        name == "splash_wave" || name == "boss_spin" -> 0.88f
        name.startsWith("step") -> 0.24f
        else -> 0.55f
    }

    fun play(name: String) {
        if (muted || name.isBlank()) return
        val now = android.os.SystemClock.elapsedRealtime()
        if (now - (lastPlay[name] ?: -60L) < 60L) return
        lastPlay[name] = now
        if (name == "dance") {
            playMusic("dance")
            return
        }
        val vol = volumeFor(name)
        val existing = loaded[name]
        if (existing != null) {
            if (existing in ready) {
                val sid = pool.play(existing, vol, vol, 1, 0, 1f)
                if (sid != 0) {
                    if (activeStreams.size > 8) activeStreams.removeAt(0)
                    activeStreams.add(sid)
                }
            } else {
                pending[existing] = vol
            }
            return
        }
        runCatching {
            context.assets.openFd("milk/sounds/$name.wav").use { afd ->
                val id = pool.load(afd, 1)
                loaded[name] = id
                pending[id] = vol
            }
        }
    }

    private fun playMusic(name: String) {
        stopMusic()
        runCatching {
            val mp = MediaPlayer()
            context.assets.openFd("milk/sounds/$name.wav").use { afd ->
                mp.setDataSource(afd.fileDescriptor, afd.startOffset, afd.length)
            }
            mp.setAudioAttributes(
                AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_GAME)
                    .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
                    .build()
            )
            mp.setVolume(0.55f, 0.55f)
            mp.setOnCompletionListener { stopMusic() }
            mp.prepare()
            mp.start()
            music = mp
        }
    }

    fun stopMusic() {
        music?.let { mp ->
            runCatching {
                if (mp.isPlaying) mp.stop()
                mp.release()
            }
        }
        music = null
    }

    fun stopAll() {
        stopMusic()
        activeStreams.forEach { runCatching { pool.stop(it) } }
        activeStreams.clear()
        pending.clear()
    }

    fun release() {
        stopAll()
        runCatching { pool.release() }
        loaded.clear()
        ready.clear()
    }
}

package hu.csoroflix.android

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.KeyEvent
import android.view.View
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.activity.OnBackPressedCallback
import androidx.appcompat.app.AppCompatActivity
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import androidx.media3.common.MediaItem
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.common.VideoSize
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.ui.AspectRatioFrameLayout
import androidx.media3.ui.PlayerView

class NativeVideoActivity : AppCompatActivity() {

    private lateinit var aspectContainer: AspectRatioFrameLayout
    private lateinit var playerView: PlayerView
    private lateinit var topBarOverlay: LinearLayout
    private lateinit var titleText: TextView
    private lateinit var osdText: TextView
    private lateinit var closeBtn: Button

    private var player: ExoPlayer? = null
    private var movieId: String = ""
    private var streamUrl: String = ""
    private var resumeSeconds: Long = 0L
    private var completed: Boolean = false
    private val handler = Handler(Looper.getMainLooper())
    private val hideOsdRunnable = Runnable { osdText.visibility = View.GONE }
    private val sleepStopRunnable = Runnable { finishWithResult() }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_native_video)

        aspectContainer = findViewById(R.id.videoAspectContainer)
        aspectContainer.resizeMode = AspectRatioFrameLayout.RESIZE_MODE_FIT
        playerView = findViewById(R.id.exoPlayerView)
        playerView.resizeMode = AspectRatioFrameLayout.RESIZE_MODE_FIT
        topBarOverlay = findViewById(R.id.topBarOverlay)
        titleText = findViewById(R.id.videoTitleText)
        osdText = findViewById(R.id.osdFeedbackText)
        closeBtn = findViewById(R.id.btnCloseNativeVideo)

        movieId = intent.getStringExtra(EXTRA_MOVIE_ID).orEmpty()
        streamUrl = intent.getStringExtra(EXTRA_STREAM_URL).orEmpty()
        val title = intent.getStringExtra(EXTRA_TITLE).orEmpty().ifBlank { "CSOROFLIX Lejátszó" }
        resumeSeconds = intent.getLongExtra(EXTRA_RESUME_SEC, 0L)
        val sleepMinutes = intent.getIntExtra(EXTRA_SLEEP_MIN, 0)

        titleText.text = title
        closeBtn.setOnClickListener { finishWithResult() }

        playerView.setControllerVisibilityListener(PlayerView.ControllerVisibilityListener { visibility ->
            topBarOverlay.visibility = visibility
        })

        enableImmersiveMode()

        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                finishWithResult()
            }
        })

        if (sleepMinutes > 0) {
            handler.postDelayed(sleepStopRunnable, sleepMinutes * 60_000L)
        }

        initPlayer()
    }

    private fun enableImmersiveMode() {
        WindowCompat.setDecorFitsSystemWindows(window, false)
        val controller = WindowInsetsControllerCompat(window, window.decorView)
        controller.hide(WindowInsetsCompat.Type.systemBars())
        controller.systemBarsBehavior =
            WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
    }

    private fun initPlayer() {
        if (streamUrl.isBlank()) {
            Toast.makeText(this, "Hiányzó videóforrás URL.", Toast.LENGTH_LONG).show()
            finishWithResult()
            return
        }

        val exo = ExoPlayer.Builder(this).build()
        player = exo
        playerView.player = exo

        exo.setMediaItem(MediaItem.fromUri(streamUrl))
        if (resumeSeconds > 10L) {
            exo.seekTo(resumeSeconds * 1000L)
        }
        exo.playWhenReady = true
        exo.addListener(object : Player.Listener {
            override fun onVideoSizeChanged(videoSize: VideoSize) {
                if (videoSize.height > 0 && videoSize.width > 0) {
                    val aspectRatio = (videoSize.width * videoSize.pixelWidthHeightRatio) / videoSize.height.toFloat()
                    if (aspectRatio > 0.1f) {
                        aspectContainer.setAspectRatio(aspectRatio)
                    }
                }
            }

            override fun onPlaybackStateChanged(playbackState: Int) {
                if (playbackState == Player.STATE_ENDED) {
                    completed = true
                    showOsd("Lejátszás véget ért")
                    topBarOverlay.visibility = View.VISIBLE
                    playerView.showController()
                }
            }

            override fun onPlayerError(error: PlaybackException) {
                Toast.makeText(
                    this@NativeVideoActivity,
                    "Lejátszási hiba: ${error.localizedMessage ?: "A forrás nem nyitható meg."}",
                    Toast.LENGTH_LONG
                ).show()
                topBarOverlay.visibility = View.VISIBLE
                closeBtn.requestFocus()
            }
        })
        exo.prepare()
    }

    private fun showOsd(message: String) {
        osdText.text = message
        osdText.visibility = View.VISIBLE
        handler.removeCallbacks(hideOsdRunnable)
        handler.postDelayed(hideOsdRunnable, 1600L)
    }

    private fun seekBy(deltaMs: Long) {
        val exo = player ?: return
        val dur = exo.duration
        var target = (exo.currentPosition + deltaMs).coerceAtLeast(0L)
        if (dur > 0) target = target.coerceAtMost(dur - 500L)
        exo.seekTo(target)
        val sec = (deltaMs / 1000L).toInt()
        showOsd(if (sec >= 0) "+${sec} mp" else "${sec} mp")
    }

    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        if (event.keyCode == KeyEvent.KEYCODE_BACK ||
            event.keyCode == KeyEvent.KEYCODE_ESCAPE ||
            event.keyCode == KeyEvent.KEYCODE_BUTTON_B
        ) {
            if (event.action == KeyEvent.ACTION_DOWN && event.repeatCount == 0) {
                finishWithResult()
            }
            return true
        }
        if (event.action == KeyEvent.ACTION_DOWN) {
            val exo = player
            when (event.keyCode) {
                KeyEvent.KEYCODE_DPAD_LEFT -> {
                    if (!playerView.isControllerFullyVisible && exo != null) {
                        seekBy(-10_000L)
                        return true
                    }
                }
                KeyEvent.KEYCODE_DPAD_RIGHT -> {
                    if (!playerView.isControllerFullyVisible && exo != null) {
                        seekBy(10_000L)
                        return true
                    }
                }
                KeyEvent.KEYCODE_MEDIA_REWIND -> {
                    seekBy(-30_000L)
                    return true
                }
                KeyEvent.KEYCODE_MEDIA_FAST_FORWARD -> {
                    seekBy(30_000L)
                    return true
                }
                KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE -> {
                    if (exo != null) {
                        if (exo.isPlaying) {
                            exo.pause()
                            showOsd("Szünet")
                        } else {
                            exo.play()
                            showOsd("Lejátszás")
                        }
                        return true
                    }
                }
                KeyEvent.KEYCODE_MEDIA_PLAY -> {
                    exo?.play()
                    showOsd("Lejátszás")
                    return true
                }
                KeyEvent.KEYCODE_MEDIA_PAUSE -> {
                    exo?.pause()
                    showOsd("Szünet")
                    return true
                }
                KeyEvent.KEYCODE_MEDIA_STOP -> {
                    finishWithResult()
                    return true
                }
            }
        }
        return super.dispatchKeyEvent(event)
    }

    private fun finishWithResult() {
        val exo = player
        val posSec = ((exo?.currentPosition ?: 0L) / 1000L).coerceAtLeast(0L)
        val durSec = if ((exo?.duration ?: 0L) > 0L) (exo!!.duration / 1000L) else 0L
        val data = Intent().apply {
            putExtra(EXTRA_MOVIE_ID, movieId)
            putExtra(EXTRA_POSITION_SEC, posSec)
            putExtra(EXTRA_DURATION_SEC, durSec)
            putExtra(EXTRA_COMPLETED, completed)
        }
        setResult(Activity.RESULT_OK, data)
        finish()
    }

    override fun onStop() {
        super.onStop()
        player?.pause()
    }

    override fun onDestroy() {
        handler.removeCallbacksAndMessages(null)
        player?.release()
        player = null
        super.onDestroy()
    }

    companion object {
        const val EXTRA_MOVIE_ID = "movie_id"
        const val EXTRA_STREAM_URL = "stream_url"
        const val EXTRA_TITLE = "title"
        const val EXTRA_RESUME_SEC = "resume_sec"
        const val EXTRA_SLEEP_MIN = "sleep_min"
        const val EXTRA_POSITION_SEC = "position_sec"
        const val EXTRA_DURATION_SEC = "duration_sec"
        const val EXTRA_COMPLETED = "completed"
    }
}

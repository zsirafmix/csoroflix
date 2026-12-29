package hu.csoroflix.android

import android.annotation.SuppressLint
import android.app.Activity
import android.app.UiModeManager
import android.content.Context
import android.content.Intent
import android.content.pm.ActivityInfo
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.SystemClock
import android.util.TypedValue
import android.view.InputDevice
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import android.view.WindowManager
import android.webkit.CookieManager
import android.webkit.JavascriptInterface
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.constraintlayout.widget.Guideline
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import androidx.media3.ui.AspectRatioFrameLayout
import androidx.webkit.WebViewAssetLoader
import org.json.JSONObject

class MainActivity : AppCompatActivity() {

    private lateinit var webView: WebView
    private lateinit var fullscreenAspectContainer: AspectRatioFrameLayout
    private lateinit var fullscreenContainer: FrameLayout
    private lateinit var virtualCursorOverlay: VirtualCursorOverlayView
    private var customView: View? = null
    private var customViewCallback: WebChromeClient.CustomViewCallback? = null
    private lateinit var remoteServer: RemoteControlServer
    @Volatile
    private var cachedTvStateJson: String = """{"route":"home","isPlayerOpen":false,"title":""}"""
    @Volatile
    private var isPlayerOverlayActive: Boolean = false
    @Volatile
    private var isIframeInteractive: Boolean = false
    private var isPlayerFullscreenActive: Boolean = false
    private var currentVideoResizeMode: Int = AspectRatioFrameLayout.RESIZE_MODE_FIT

    private val nativePlayerLauncher = registerForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { result ->
        if (result.resultCode == Activity.RESULT_OK && result.data != null) {
            val movieId = result.data?.getStringExtra(NativeVideoActivity.EXTRA_MOVIE_ID).orEmpty()
            val posSec = result.data?.getLongExtra(NativeVideoActivity.EXTRA_POSITION_SEC, 0L) ?: 0L
            val durSec = result.data?.getLongExtra(NativeVideoActivity.EXTRA_DURATION_SEC, 0L) ?: 0L
            val completed = result.data?.getBooleanExtra(NativeVideoActivity.EXTRA_COMPLETED, false) ?: false
            val escapedId = JSONObject.quote(movieId)
            runOnUiThread {
                webView.evaluateJavascript(
                    "if (window.CsoroflixOnNativeVideoResult) { window.CsoroflixOnNativeVideoResult($escapedId, $posSec, $durSec, $completed); }",
                    null
                )
            }
        }
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        webView = findViewById(R.id.csoroflixWebView)
        fullscreenAspectContainer = findViewById(R.id.fullscreenAspectContainer)
        fullscreenContainer = findViewById(R.id.fullscreenVideoContainer)
        fullscreenAspectContainer.resizeMode = AspectRatioFrameLayout.RESIZE_MODE_FIT
        fullscreenAspectContainer.setAspectRatio(16f / 9f)
        virtualCursorOverlay = VirtualCursorOverlayView(this).apply {
            visibility = View.GONE
            isClickable = false
            isFocusable = false
            elevation = 200f
        }
        val cursorLp = androidx.constraintlayout.widget.ConstraintLayout.LayoutParams(
            0,
            0
        ).apply {
            startToStart = androidx.constraintlayout.widget.ConstraintLayout.LayoutParams.PARENT_ID
            endToEnd = androidx.constraintlayout.widget.ConstraintLayout.LayoutParams.PARENT_ID
            topToTop = androidx.constraintlayout.widget.ConstraintLayout.LayoutParams.PARENT_ID
            bottomToBottom = androidx.constraintlayout.widget.ConstraintLayout.LayoutParams.PARENT_ID
        }
        findViewById<ViewGroup>(R.id.rootContainer).addView(virtualCursorOverlay, cursorLp)
        applyTvSafeOverscanMargins()

        enableImmersiveMode()
        AdBlocker.init(this)
        remoteServer = RemoteControlServer(
            context = this,
            onCommand = { cmd -> handleIncomingRemoteCommand(cmd) },
            getTvStateJson = { cachedTvStateJson }
        )
        if (detectIsTvDevice()) {
            remoteServer.startHost()
        }
        configureWebView()

        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                handleBackNavigation()
            }
        })

        webView.loadUrl(buildInitialLoadUrl(intent))
        webView.requestFocus()
        val updater = UpdateManager(this)
        updater.cleanupStaleInstallers()
        updater.checkForUpdatesAsync(interactive = false)
    }

    private fun detectIsTvDevice(): Boolean {
        val uiMode = (getSystemService(UI_MODE_SERVICE) as? UiModeManager)?.currentModeType
        val isTvMode = uiMode == Configuration.UI_MODE_TYPE_TELEVISION
        val hasTouch = packageManager.hasSystemFeature(PackageManager.FEATURE_TOUCHSCREEN)
        val cfg = resources.configuration
        val screenMask = cfg.screenLayout and Configuration.SCREENLAYOUT_SIZE_MASK
        val isLargeDisplay = screenMask >= Configuration.SCREENLAYOUT_SIZE_LARGE && cfg.orientation == Configuration.ORIENTATION_LANDSCAPE
        return isTvMode || !hasTouch || isLargeDisplay
    }

    private fun applyTvSafeOverscanMargins() {
        val isTv = detectIsTvDevice()
        val applySafeInset = isTv && !isPlayerFullscreenActive && !isPlayerOverlayActive
        val startMargin = if (applySafeInset) 0.05f else 0.0f
        val endMargin = if (applySafeInset) 0.95f else 1.0f
        findViewById<Guideline?>(R.id.guideSafeStart)?.setGuidelinePercent(startMargin)
        findViewById<Guideline?>(R.id.guideSafeEnd)?.setGuidelinePercent(endMargin)
        findViewById<Guideline?>(R.id.guideSafeTop)?.setGuidelinePercent(startMargin)
        findViewById<Guideline?>(R.id.guideSafeBottom)?.setGuidelinePercent(endMargin)
    }

    override fun onConfigurationChanged(newConfig: Configuration) {
        super.onConfigurationChanged(newConfig)
        applyTvSafeOverscanMargins()
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        val parsed = RemoteControlServer.parsePairingUri(intent.dataString)
        if (parsed != null) {
            val payload = JSONObject().apply {
                put("host", parsed.first)
                put("port", parsed.second)
                put("code", parsed.third)
            }.toString()
            webView.evaluateJavascript(
                "if (window.CsoroflixOnDeepRemotePair) { window.CsoroflixOnDeepRemotePair($payload); }",
                null
            )
        }
    }

    private fun buildInitialLoadUrl(launchIntent: Intent?): String {
        val baseUrl = CryptoVault.decryptCsrx1(CryptoVault.SEALED_APP_URL)
        val parsed = RemoteControlServer.parsePairingUri(launchIntent?.dataString) ?: return baseUrl
        val sep = if (baseUrl.contains("?")) "&" else "?"
        return "$baseUrl${sep}remote_h=${Uri.encode(parsed.first)}&remote_p=${parsed.second}&remote_c=${Uri.encode(parsed.third)}"
    }

    private fun handleIncomingRemoteCommand(cmd: JSONObject) {
        runOnUiThread {
            if (isFinishing || isDestroyed) return@runOnUiThread
            if (cmd.optString("type") == "nav" && cmd.optString("action") == "back") {
                handleBackNavigation()
                return@runOnUiThread
            }
            val quoted = JSONObject.quote(cmd.toString())
            webView.evaluateJavascript(
                "if (window.CsoroflixOnRemoteCommand) { window.CsoroflixOnRemoteCommand($quoted); }",
                null
            )
        }
    }

    override fun onResume() {
        super.onResume()
        UpdateManager(this).resumePendingInstallIfPermitted()
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus) {
            enableImmersiveMode()
        }
    }

    private fun enableImmersiveMode() {
        WindowCompat.setDecorFitsSystemWindows(window, false)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            val lp = window.attributes
            lp.layoutInDisplayCutoutMode =
                WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES
            window.attributes = lp
        }
        val controller = WindowInsetsControllerCompat(window, window.decorView)
        controller.hide(WindowInsetsCompat.Type.systemBars())
        controller.systemBarsBehavior =
            WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun configureWebView() {
        val assetLoader = WebViewAssetLoader.Builder()
            .addPathHandler("/assets/", WebViewAssetLoader.AssetsPathHandler(this))
            .build()

        val settings = webView.settings
        settings.javaScriptEnabled = true
        settings.domStorageEnabled = true
        settings.databaseEnabled = true
        settings.mediaPlaybackRequiresUserGesture = false
        settings.allowFileAccess = false
        settings.useWideViewPort = true
        settings.loadWithOverviewMode = true
        settings.textZoom = 100
        webView.setInitialScale(0)
        val adBlockEnabled = AdBlocker.isEnabled(this)
        settings.javaScriptCanOpenWindowsAutomatically = !adBlockEnabled
        settings.setSupportMultipleWindows(true)
        settings.mixedContentMode = WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE

        // Accept third-party CMP / GDPR consent cookies inside Videa & Indavideo iframes
        val cm = CookieManager.getInstance()
        cm.setAcceptCookie(true)
        cm.setAcceptThirdPartyCookies(webView, true)

        webView.isFocusable = true
        webView.isFocusableInTouchMode = true
        webView.setBackgroundColor(Color.parseColor("#0A0B0E"))
        webView.addJavascriptInterface(AndroidBridge(), "CsoroflixAndroid")

        webView.webViewClient = object : WebViewClient() {
            override fun shouldInterceptRequest(
                view: WebView,
                request: WebResourceRequest
            ): WebResourceResponse? {
                val localAsset = assetLoader.shouldInterceptRequest(request.url)
                if (localAsset != null) return localAsset
                if (AdBlocker.isEnabled() && AdBlocker.shouldBlockSubresourceHostPath(request.url.host, request.url.path)) {
                    AdBlocker.recordBlocked()
                    return AdBlocker.createEmptyBlockedResponse()
                }
                return null
            }

            override fun shouldOverrideUrlLoading(
                view: WebView,
                request: WebResourceRequest
            ): Boolean {
                val uri = request.url
                val host = uri.host?.lowercase() ?: ""
                if (request.isForMainFrame && (host.contains("paypal.com") || host.contains("discord.com") || host.contains("discord.gg"))) {
                    try {
                        startActivity(Intent(Intent.ACTION_VIEW, uri))
                    } catch (_: Exception) {
                    }
                    return true
                }
                if (AdBlocker.isEnabled()) {
                    if (request.isForMainFrame && AdBlocker.shouldBlockMainFrameNavigation(uri.host, uri.scheme)) {
                        AdBlocker.recordBlocked()
                        return true
                    }
                    if (AdBlocker.isAdOrTrackerHost(uri.host)) {
                        AdBlocker.recordBlocked()
                        return true
                    }
                }
                return false
            }
        }

        webView.webChromeClient = object : WebChromeClient() {
            override fun onCreateWindow(
                view: WebView?,
                isDialog: Boolean,
                isUserGesture: Boolean,
                resultMsg: android.os.Message?
            ): Boolean {
                if (AdBlocker.isEnabled()) {
                    AdBlocker.recordBlocked()
                    return false
                }
                return super.onCreateWindow(view, isDialog, isUserGesture, resultMsg)
            }

            override fun onShowCustomView(view: View?, callback: CustomViewCallback?) {
                if (view == null) return
                if (customView != null) {
                    callback?.onCustomViewHidden()
                    return
                }
                customView = view
                customViewCallback = callback
                isPlayerFullscreenActive = true
                applyTvSafeOverscanMargins()
                fullscreenAspectContainer.resizeMode = currentVideoResizeMode
                fullscreenContainer.addView(
                    view,
                    FrameLayout.LayoutParams(
                        ViewGroup.LayoutParams.MATCH_PARENT,
                        ViewGroup.LayoutParams.MATCH_PARENT
                    )
                )
                fullscreenAspectContainer.visibility = View.VISIBLE
                fullscreenContainer.visibility = View.VISIBLE
                webView.visibility = View.GONE
                if (isIframeInteractive) {
                    virtualCursorOverlay.bringToFront()
                }
                enableImmersiveMode()
            }

            override fun onHideCustomView() {
                customView?.let { fullscreenContainer.removeView(it) }
                customView = null
                customViewCallback = null
                isPlayerFullscreenActive = false
                fullscreenAspectContainer.visibility = View.GONE
                fullscreenContainer.visibility = View.GONE
                webView.visibility = View.VISIBLE
                applyTvSafeOverscanMargins()
                enableImmersiveMode()
            }
        }
    }

    private fun isRemoteBackKey(keyCode: Int): Boolean {
        return keyCode == KeyEvent.KEYCODE_BACK ||
            keyCode == KeyEvent.KEYCODE_ESCAPE ||
            keyCode == KeyEvent.KEYCODE_BUTTON_B ||
            keyCode == KeyEvent.KEYCODE_NAVIGATE_PREVIOUS
    }

    private fun handleBackNavigation() {
        val hadCustomView = customView != null
        if (hadCustomView) {
            try {
                customViewCallback?.onCustomViewHidden()
            } catch (_: Exception) {
            }
        }
        val js = if (hadCustomView) {
            "(function(){ if (window.CsoroflixPlayer && window.CsoroflixPlayer.isOpen && window.CsoroflixPlayer.isOpen()) { window.CsoroflixPlayer.close(); return 'closed_player'; } if (window.CsoroflixAndroidBack) { window.CsoroflixAndroidBack(); return 'ok'; } return 'none'; })()"
        } else {
            "(function(){ if (window.CsoroflixAndroidBack) { window.CsoroflixAndroidBack(); return 'ok'; } return 'none'; })()"
        }
        webView.evaluateJavascript(js) { res ->
            if (res == "\"none\"" || res == "null") {
                finish()
            } else {
                webView.requestFocus()
            }
        }
    }

    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        // Intercept Android TV / Bluetooth remote Back keys BEFORE focused WebView iframes can swallow them
        if (isRemoteBackKey(event.keyCode)) {
            if (event.action == KeyEvent.ACTION_DOWN && event.repeatCount == 0) {
                isIframeInteractive = false
                virtualCursorOverlay.visibility = View.GONE
                handleBackNavigation()
            }
            return true
        }
        if (isPlayerOverlayActive && isIframeInteractive) {
            when (event.keyCode) {
                KeyEvent.KEYCODE_DPAD_LEFT,
                KeyEvent.KEYCODE_DPAD_UP,
                KeyEvent.KEYCODE_DPAD_RIGHT,
                KeyEvent.KEYCODE_DPAD_DOWN -> {
                    if (event.action == KeyEvent.ACTION_DOWN) {
                        val density = resources.displayMetrics.density.coerceAtLeast(1f)
                        val stepPx = kotlin.math.min(48f, 18f + event.repeatCount * 6f) * density
                        val dx = when (event.keyCode) {
                            KeyEvent.KEYCODE_DPAD_LEFT -> -stepPx
                            KeyEvent.KEYCODE_DPAD_RIGHT -> stepPx
                            else -> 0f
                        }
                        val dy = when (event.keyCode) {
                            KeyEvent.KEYCODE_DPAD_UP -> -stepPx
                            KeyEvent.KEYCODE_DPAD_DOWN -> stepPx
                            else -> 0f
                        }
                        virtualCursorOverlay.moveBy(dx, dy)
                        dispatchHoverAtVirtualCursor()
                    }
                    return true
                }
                KeyEvent.KEYCODE_DPAD_CENTER,
                KeyEvent.KEYCODE_ENTER,
                KeyEvent.KEYCODE_NUMPAD_ENTER,
                KeyEvent.KEYCODE_BUTTON_A -> {
                    if (event.action == KeyEvent.ACTION_DOWN && event.repeatCount == 0) {
                        dispatchClickAtVirtualCursor()
                    }
                    return true
                }
            }
        }
        if (isPlayerOverlayActive && !isIframeInteractive) {
            val mappedPlayerKey = when (event.keyCode) {
                KeyEvent.KEYCODE_DPAD_LEFT -> 37
                KeyEvent.KEYCODE_DPAD_UP -> 38
                KeyEvent.KEYCODE_DPAD_RIGHT -> 39
                KeyEvent.KEYCODE_DPAD_DOWN -> 40
                KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER, KeyEvent.KEYCODE_NUMPAD_ENTER -> 13
                else -> 0
            }
            if (mappedPlayerKey != 0) {
                if (event.action == KeyEvent.ACTION_DOWN && (event.repeatCount == 0 || mappedPlayerKey == 37 || mappedPlayerKey == 39)) {
                    webView.evaluateJavascript(
                        "if (window.CsoroflixAndroidPlayerKey) { window.CsoroflixAndroidPlayerKey($mappedPlayerKey); }",
                        null
                    )
                }
                return true
            }
        }
        if (event.action == KeyEvent.ACTION_DOWN) {
            val mappedWebOsKey = when (event.keyCode) {
                KeyEvent.KEYCODE_MEDIA_PLAY -> 415
                KeyEvent.KEYCODE_MEDIA_PAUSE -> 19
                KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE -> 415
                KeyEvent.KEYCODE_MEDIA_STOP -> 413
                KeyEvent.KEYCODE_MEDIA_REWIND -> 412
                KeyEvent.KEYCODE_MEDIA_FAST_FORWARD -> 417
                else -> 0
            }
            if (mappedWebOsKey != 0) {
                webView.evaluateJavascript(
                    "if (window.CsoroflixAndroidMediaKey) { window.CsoroflixAndroidMediaKey($mappedWebOsKey); }",
                    null
                )
                return true
            }
        }
        return super.dispatchKeyEvent(event)
    }

    override fun onPause() {
        CookieManager.getInstance().flush()
        super.onPause()
    }

    override fun onDestroy() {
        CookieManager.getInstance().flush()
        remoteServer.shutdown()
        webView.destroy()
        super.onDestroy()
    }

    inner class AndroidBridge {
        @JavascriptInterface
        fun playNativeVideo(movieId: String, streamUrl: String, title: String, resumeSeconds: Int, sleepMinutes: Int) {
            val intent = Intent(this@MainActivity, NativeVideoActivity::class.java).apply {
                putExtra(NativeVideoActivity.EXTRA_MOVIE_ID, movieId)
                putExtra(NativeVideoActivity.EXTRA_STREAM_URL, streamUrl)
                putExtra(NativeVideoActivity.EXTRA_TITLE, title)
                putExtra(NativeVideoActivity.EXTRA_RESUME_SEC, resumeSeconds.toLong())
                putExtra(NativeVideoActivity.EXTRA_SLEEP_MIN, sleepMinutes)
            }
            runOnUiThread {
                nativePlayerLauncher.launch(intent)
            }
        }

        @JavascriptInterface
        fun enterPlayerFullscreen() {
            runOnUiThread {
                isPlayerFullscreenActive = true
                if (!detectIsTvDevice()) {
                    requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE
                }
                applyTvSafeOverscanMargins()
                enableImmersiveMode()
            }
        }

        @JavascriptInterface
        fun exitPlayerFullscreen() {
            runOnUiThread {
                isPlayerFullscreenActive = false
                requestedOrientation = if (detectIsTvDevice()) {
                    ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE
                } else {
                    ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED
                }
                applyTvSafeOverscanMargins()
                enableImmersiveMode()
            }
        }

        @JavascriptInterface
        fun setPlayerOverlayState(open: Boolean) {
            isPlayerOverlayActive = open
            if (!open) {
                isIframeInteractive = false
                isPlayerFullscreenActive = false
            }
            runOnUiThread {
                if (!open) virtualCursorOverlay.visibility = View.GONE
                applyTvSafeOverscanMargins()
                enableImmersiveMode()
            }
        }

        @JavascriptInterface
        fun setIframeInteractiveMode(interactive: Boolean) {
            if (interactive) {
                isPlayerOverlayActive = true
            }
            isIframeInteractive = interactive
            runOnUiThread {
                if (interactive) {
                    virtualCursorOverlay.resetPosition()
                    virtualCursorOverlay.visibility = View.VISIBLE
                    virtualCursorOverlay.bringToFront()
                    virtualCursorOverlay.invalidate()
                    if (customView == null) {
                        webView.requestFocus()
                    }
                } else {
                    virtualCursorOverlay.visibility = View.GONE
                }
            }
        }

        @JavascriptInterface
        fun setVideoScaleMode(mode: Int) {
            currentVideoResizeMode = when (mode) {
                1 -> AspectRatioFrameLayout.RESIZE_MODE_ZOOM
                2 -> AspectRatioFrameLayout.RESIZE_MODE_FILL
                else -> AspectRatioFrameLayout.RESIZE_MODE_FIT
            }
            runOnUiThread {
                fullscreenAspectContainer.resizeMode = currentVideoResizeMode
            }
        }

        @JavascriptInterface
        fun getDeviceInfoJson(): String {
            val isTv = detectIsTvDevice()
            return JSONObject().apply {
                put("platform", "android")
                put("isTv", isTv)
                put("model", Build.MODEL ?: "Android")
                put("manufacturer", Build.MANUFACTURER ?: "")
                put("sdkInt", Build.VERSION.SDK_INT)
            }.toString()
        }

        @JavascriptInterface
        fun openExternalUrl(url: String) {
            runOnUiThread {
                try {
                    val intent = Intent(Intent.ACTION_VIEW, Uri.parse(url))
                    startActivity(intent)
                } catch (_: Exception) {
                }
            }
        }

        @JavascriptInterface
        fun isAdBlockEnabled(): Boolean {
            return AdBlocker.isEnabled(this@MainActivity)
        }

        @JavascriptInterface
        fun setAdBlockEnabled(enabled: Boolean) {
            AdBlocker.setEnabled(this@MainActivity, enabled)
            runOnUiThread {
                webView.settings.javaScriptCanOpenWindowsAutomatically = !enabled
            }
        }

        @JavascriptInterface
        fun getAdBlockBlockedCount(): Int {
            return AdBlocker.getBlockedCount()
        }

        @JavascriptInterface
        fun getRemoteHostInfoJson(): String {
            return remoteServer.getHostInfoJson()
        }

        @JavascriptInterface
        fun setRemoteHostEnabled(enabled: Boolean): String {
            if (enabled) remoteServer.startHost() else remoteServer.stopHost()
            return remoteServer.getHostInfoJson()
        }

        @JavascriptInterface
        fun regenerateRemoteOtp(): String {
            remoteServer.regenerateOtp()
            return remoteServer.getHostInfoJson()
        }

        @JavascriptInterface
        fun startRemoteDiscovery(): String {
            remoteServer.startDiscovery { listJson ->
                val quoted = JSONObject.quote(listJson)
                runOnUiThread {
                    webView.evaluateJavascript(
                        "if (window.CsoroflixOnRemoteTvList) { window.CsoroflixOnRemoteTvList($quoted); }",
                        null
                    )
                }
            }
            return remoteServer.getDiscoveredTvsJson()
        }

        @JavascriptInterface
        fun stopRemoteDiscovery() {
            remoteServer.stopDiscovery()
        }

        @JavascriptInterface
        fun pairWithRemoteTv(host: String, port: Int, code: String) {
            remoteServer.pairWithRemoteTvAsync(host, port, code) { respJson ->
                val quoted = JSONObject.quote(respJson)
                runOnUiThread {
                    webView.evaluateJavascript(
                        "if (window.CsoroflixOnRemotePaired) { window.CsoroflixOnRemotePaired($quoted); }",
                        null
                    )
                }
            }
        }

        @JavascriptInterface
        fun sendRemoteCommand(host: String, port: Int, token: String, cmdJson: String) {
            remoteServer.sendRemoteCommandAsync(host, port, token, cmdJson) { ackJson ->
                val quoted = JSONObject.quote(ackJson)
                runOnUiThread {
                    webView.evaluateJavascript(
                        "if (window.CsoroflixOnRemoteAck) { window.CsoroflixOnRemoteAck($quoted); }",
                        null
                    )
                }
            }
        }

        @JavascriptInterface
        fun getSavedRemoteTvJson(): String {
            return CryptoVault.loadEncryptedPref(this@MainActivity, "remote_paired_tv") ?: ""
        }

        @JavascriptInterface
        fun saveRemoteTvJson(jsonStr: String) {
            CryptoVault.saveEncryptedPref(this@MainActivity, "remote_paired_tv", jsonStr)
        }

        @JavascriptInterface
        fun updateRemoteTvState(stateJson: String) {
            if (stateJson.isNotBlank()) cachedTvStateJson = stateJson
        }

        @JavascriptInterface
        fun checkForUpdatesNow() {
            UpdateManager(this@MainActivity).checkForUpdatesAsync(interactive = true)
        }

        @JavascriptInterface
        fun exitApp() {
            runOnUiThread { finishAffinity() }
        }
    }

    private fun activeTargetViewForCursor(): View {
        val cv = customView
        if (cv != null && fullscreenAspectContainer.visibility == View.VISIBLE) {
            return cv
        }
        return webView
    }

    private fun computeCursorPointInTarget(target: View): Pair<Float, Float> {
        val overlayLoc = IntArray(2)
        val targetLoc = IntArray(2)
        virtualCursorOverlay.getLocationInWindow(overlayLoc)
        target.getLocationInWindow(targetLoc)
        val tx = (virtualCursorOverlay.cursorX + overlayLoc[0] - targetLoc[0]).coerceIn(2f, (target.width - 2).coerceAtLeast(2).toFloat())
        val ty = (virtualCursorOverlay.cursorY + overlayLoc[1] - targetLoc[1]).coerceIn(2f, (target.height - 2).coerceAtLeast(2).toFloat())
        return Pair(tx, ty)
    }

    private fun dispatchHoverAtVirtualCursor() {
        val target = activeTargetViewForCursor()
        if (target.width <= 0 || target.height <= 0) return
        val (tx, ty) = computeCursorPointInTarget(target)
        val now = SystemClock.uptimeMillis()
        val hover = MotionEvent.obtain(now, now, MotionEvent.ACTION_HOVER_MOVE, tx, ty, 0).apply {
            source = InputDevice.SOURCE_MOUSE
        }
        target.dispatchGenericMotionEvent(hover)
        hover.recycle()
    }

    private fun dispatchClickAtVirtualCursor() {
        val target = activeTargetViewForCursor()
        if (target.width <= 0 || target.height <= 0) return
        virtualCursorOverlay.triggerClickPulse()
        val (tx, ty) = computeCursorPointInTarget(target)
        val downTime = SystemClock.uptimeMillis()
        val downEv = MotionEvent.obtain(downTime, downTime, MotionEvent.ACTION_DOWN, tx, ty, 0).apply {
            source = InputDevice.SOURCE_TOUCHSCREEN
        }
        target.dispatchTouchEvent(downEv)
        downEv.recycle()
        target.postDelayed({
            val upTime = SystemClock.uptimeMillis()
            val upEv = MotionEvent.obtain(downTime, upTime, MotionEvent.ACTION_UP, tx, ty, 0).apply {
                source = InputDevice.SOURCE_TOUCHSCREEN
            }
            target.dispatchTouchEvent(upEv)
            upEv.recycle()
        }, 30L)
    }

    inner class VirtualCursorOverlayView(context: Context) : View(context) {
        var cursorX: Float = -1f
        var cursorY: Float = -1f
        private var clickPulseActive = false

        private val density = context.resources.displayMetrics.density.coerceAtLeast(1f)
        private val ringFillPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            style = Paint.Style.FILL
            color = Color.parseColor("#66FFB800")
        }
        private val ringStrokePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            style = Paint.Style.STROKE
            strokeWidth = 3f * density
            color = Color.parseColor("#FFB800")
        }
        private val outerOutlinePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            style = Paint.Style.STROKE
            strokeWidth = 5f * density
            color = Color.parseColor("#CC0C111B")
        }
        private val centerDotPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            style = Paint.Style.FILL
            color = Color.WHITE
        }
        private val bannerBgPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            style = Paint.Style.FILL
            color = Color.parseColor("#CC0C111B")
        }
        private val bannerStrokePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            style = Paint.Style.STROKE
            strokeWidth = 1.5f * density
            color = Color.parseColor("#FFB800")
        }
        private val bannerTextPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.WHITE
            textSize = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, 13f, context.resources.displayMetrics)
            isFakeBoldText = true
        }

        fun resetPosition() {
            if (width > 0 && height > 0) {
                cursorX = width * 0.44f
                cursorY = height * 0.635f
            } else {
                cursorX = -1f
                cursorY = -1f
            }
            invalidate()
        }

        fun moveBy(dx: Float, dy: Float) {
            ensureInitialized()
            val maxW = (width - 8f * density).coerceAtLeast(8f)
            val maxH = (height - 8f * density).coerceAtLeast(8f)
            cursorX = (cursorX + dx).coerceIn(8f * density, maxW)
            cursorY = (cursorY + dy).coerceIn(8f * density, maxH)
            invalidate()
        }

        fun triggerClickPulse() {
            clickPulseActive = true
            invalidate()
            postDelayed({
                clickPulseActive = false
                invalidate()
            }, 180L)
        }

        private fun ensureInitialized() {
            if (cursorX < 0f || cursorY < 0f) {
                cursorX = if (width > 0) width * 0.44f else 400f
                cursorY = if (height > 0) height * 0.635f else 300f
            }
        }

        override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
            super.onSizeChanged(w, h, oldw, oldh)
            if (w > 0 && h > 0 && (cursorX < 0f || cursorY < 0f)) {
                cursorX = w * 0.44f
                cursorY = h * 0.635f
            }
        }

        private val pointerPath = android.graphics.Path()

        override fun onDraw(canvas: Canvas) {
            super.onDraw(canvas)
            ensureInitialized()
            val radius = (if (clickPulseActive) 22f else 16f) * density
            canvas.drawCircle(cursorX, cursorY, radius, ringFillPaint)
            canvas.drawCircle(cursorX, cursorY, radius, outerOutlinePaint)
            canvas.drawCircle(cursorX, cursorY, radius, ringStrokePaint)

            // Crisp pointer arrow with tip exactly at (cursorX, cursorY)
            pointerPath.reset()
            pointerPath.moveTo(cursorX, cursorY)
            pointerPath.lineTo(cursorX, cursorY + 20f * density)
            pointerPath.lineTo(cursorX + 5.5f * density, cursorY + 15.5f * density)
            pointerPath.lineTo(cursorX + 10.5f * density, cursorY + 23f * density)
            pointerPath.lineTo(cursorX + 13.5f * density, cursorY + 21f * density)
            pointerPath.lineTo(cursorX + 8.5f * density, cursorY + 13.5f * density)
            pointerPath.lineTo(cursorX + 15f * density, cursorY + 13.5f * density)
            pointerPath.close()
            canvas.drawPath(pointerPath, outerOutlinePaint)
            canvas.drawPath(pointerPath, centerDotPaint)

            val hint = "Belső kurzor  •  Nyilak: mozgatás  •  OK: kattintás  •  Vissza: HUD"
            val padH = 14f * density
            val padV = 8f * density
            val tw = bannerTextPaint.measureText(hint)
            val fm = bannerTextPaint.fontMetrics
            val boxW = tw + padH * 2f
            val boxH = (fm.descent - fm.ascent) + padV * 2f
            val left = ((width - boxW) / 2f).coerceAtLeast(16f * density)
            val top = (height * 0.06f).coerceAtLeast(24f * density)
            canvas.drawRoundRect(left, top, left + boxW, top + boxH, 10f * density, 10f * density, bannerBgPaint)
            canvas.drawRoundRect(left, top, left + boxW, top + boxH, 10f * density, 10f * density, bannerStrokePaint)
            canvas.drawText(hint, left + padH, top + padV - fm.ascent, bannerTextPaint)
        }
    }
}

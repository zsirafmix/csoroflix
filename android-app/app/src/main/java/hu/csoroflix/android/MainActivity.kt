package hu.csoroflix.android

import android.annotation.SuppressLint
import android.app.Activity
import android.app.UiModeManager
import android.content.Intent
import android.content.pm.ActivityInfo
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.graphics.Color
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.view.KeyEvent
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
                handleBackNavigation()
            }
            return true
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
                applyTvSafeOverscanMargins()
                enableImmersiveMode()
            }
        }

        @JavascriptInterface
        fun setIframeInteractiveMode(interactive: Boolean) {
            isIframeInteractive = interactive
            if (interactive) {
                runOnUiThread {
                    webView.requestFocus()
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
}

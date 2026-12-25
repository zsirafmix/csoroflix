package hu.csoroflix.android

import android.content.Context
import android.net.Uri
import android.webkit.WebResourceResponse
import java.io.ByteArrayInputStream
import java.util.Locale
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicInteger

/**
 * Standard, client-side WebView content and popup blocker for CSOROFLIX Android.
 *
 * Filters known third-party advertising, tracking, and pop-under hosts on the client side
 * (equivalent to standard browser content-blocking shields) while keeping essential video hosts
 * and GDPR CMP consent dialogs functional. Never spoofs headers, identity, or User-Agent.
 */
object AdBlocker {

    private const val PREF_KEY_ENABLED = "adblock_enabled"
    private val enabledState = AtomicBoolean(true)
    private val initialized = AtomicBoolean(false)
    private val blockedCounter = AtomicInteger(0)

    private val ALLOWED_EXACT_OR_SUFFIX_HOSTS = setOf(
        "appassets.androidplatform.net",
        "zsirafmix.github.io",
        "image.tmdb.org",
        "videa.hu",
        "videakid.hu",
        "indavideo.hu",
        "youtube.com",
        "youtube-nocookie.com",
        "youtu.be",
        "googlevideo.com",
        "ytimg.com",
        "ggpht.com",
        "ok.ru",
        "okcdn.ru",
        "mycdn.me",
        "odnoklassniki.ru",
        "cdn-vk.ru",
        "consensu.org",
        "cookiebot.com",
        "onetrust.com",
        "cookielaw.org"
    )

    private val BLOCKED_AD_DOMAINS = setOf(
        "doubleclick.net",
        "googlesyndication.com",
        "googleadservices.com",
        "adservice.google.com",
        "adservice.google.hu",
        "2mdn.net",
        "moatads.com",
        "amazon-adsystem.com",
        "adnxs.com",
        "criteo.com",
        "criteo.net",
        "outbrain.com",
        "taboola.com",
        "mgid.com",
        "propellerads.com",
        "propellerclick.com",
        "popads.net",
        "popcash.net",
        "adsterra.com",
        "exoclick.com",
        "exosrv.com",
        "juicyads.com",
        "trafficjunky.net",
        "trafficjunky.com",
        "pubmatic.com",
        "rubiconproject.com",
        "openx.net",
        "casalemedia.com",
        "smartadserver.com",
        "bidswitch.net",
        "teads.tv",
        "spotxchange.com",
        "springserve.com",
        "scorecardresearch.com",
        "quantserve.com",
        "hotjar.com",
        "adform.net",
        "adsrvr.org",
        "demdex.net",
        "krxd.net",
        "bluekai.com",
        "sharethrough.com",
        "triplelift.com",
        "yieldmo.com",
        "hilltopads.net",
        "clickadu.com",
        "admaven.com",
        "monetag.com",
        "mc.yandex.ru",
        "mradx.net",
        "ad.mail.ru",
        "rs.mail.ru",
        "top-fwz1.mail.ru",
        "adocean.pl",
        "gemius.pl",
        "adverticum.net",
        "etargetnet.com",
        "strossle.com"
    )

    private val APP_MAIN_FRAME_HOSTS = setOf(
        "appassets.androidplatform.net",
        "zsirafmix.github.io"
    )

    fun init(context: Context): Boolean {
        val raw = CryptoVault.loadEncryptedPref(context, PREF_KEY_ENABLED)
        val enabled = raw?.lowercase(Locale.ROOT) != "false"
        enabledState.set(enabled)
        initialized.set(true)
        return enabled
    }

    fun isEnabled(context: Context? = null): Boolean {
        if (!initialized.get() && context != null) {
            return init(context)
        }
        return enabledState.get()
    }

    fun setEnabled(context: Context, enabled: Boolean) {
        enabledState.set(enabled)
        initialized.set(true)
        CryptoVault.saveEncryptedPref(context, PREF_KEY_ENABLED, if (enabled) "true" else "false")
    }

    fun getBlockedCount(): Int = blockedCounter.get()

    fun recordBlocked(): Int = blockedCounter.incrementAndGet()

    private fun hostMatches(host: String, domain: String): Boolean {
        return host == domain || host.endsWith(".$domain")
    }

    fun isAllowlistedHost(rawHost: String?): Boolean {
        val host = (rawHost ?: "").trim().lowercase(Locale.ROOT)
        if (host.isEmpty()) return false
        return ALLOWED_EXACT_OR_SUFFIX_HOSTS.any { hostMatches(host, it) }
    }

    fun isAdOrTrackerHost(rawHost: String?): Boolean {
        val host = (rawHost ?: "").trim().lowercase(Locale.ROOT)
        if (host.isEmpty()) return false
        if (isAllowlistedHost(host)) return false
        if (BLOCKED_AD_DOMAINS.any { hostMatches(host, it) }) return true
        // Block generic ad-serving subdomains on external third-party hosts
        if (host.startsWith("ads.") || host.startsWith("adserver.") || host.startsWith("pop.") || host.contains(".doubleclick.")) {
            return true
        }
        return false
    }

    fun shouldBlockSubresource(url: String?): Boolean {
        if (!enabledState.get() || url.isNullOrBlank()) return false
        val uri = try {
            Uri.parse(url)
        } catch (_: Exception) {
            return false
        }
        val scheme = (uri.scheme ?: "").lowercase(Locale.ROOT)
        if (scheme != "http" && scheme != "https") return false
        return isAdOrTrackerHost(uri.host)
    }

    fun shouldBlockSubresourceHostPath(host: String?, path: String?): Boolean {
        if (isAdOrTrackerHost(host)) return true
        val h = (host ?: "").trim().lowercase(Locale.ROOT)
        val p = (path ?: "").trim().lowercase(Locale.ROOT)
        if (h.isEmpty() || isAllowlistedHost(h)) return false
        if (p.contains("/pagead/") || p.contains("/doubleclick/") || p.contains("/popunder") || p.endsWith("/vast.xml")) {
            return true
        }
        return false
    }

    fun shouldBlockMainFrameNavigation(host: String?, scheme: String?): Boolean {
        if (!enabledState.get()) return false
        val sc = (scheme ?: "").lowercase(Locale.ROOT)
        if (sc == "about" || sc == "blob") return false
        val h = (host ?: "").trim().lowercase(Locale.ROOT)
        if (h.isEmpty()) return false
        // Prevent embedded third-party iframes from hijacking top-level WebView away from the app shell
        return !APP_MAIN_FRAME_HOSTS.any { hostMatches(h, it) }
    }

    fun createEmptyBlockedResponse(): WebResourceResponse {
        return WebResourceResponse(
            "text/plain",
            "utf-8",
            204,
            "Blocked",
            mapOf("Access-Control-Allow-Origin" to "*"),
            ByteArrayInputStream(ByteArray(0))
        )
    }
}

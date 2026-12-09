package hu.csoroflix.android

import android.app.Activity
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageInstaller
import android.net.Uri
import android.os.Build
import android.provider.Settings
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AlertDialog
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import androidx.core.content.IntentCompat
import androidx.core.content.pm.PackageInfoCompat
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.security.MessageDigest
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Checks the configured Google Drive update folder on startup, downloads newer APK releases
 * (bypassing Drive virus-scan HTML interstitials cleanly), and installs via PackageInstaller Session
 * (with FileProvider fallback) for reliable updates on Samsung One UI and Android TV.
 */
class UpdateManager(private val activity: Activity) {

    data class ReleaseInfo(
        val versionName: String,
        val versionCode: Long,
        val apkFileId: String,
        val changelog: String = "",
        val expectedSha256: String = ""
    )

    private val executor = Executors.newSingleThreadExecutor()

    fun checkForUpdatesAsync(interactive: Boolean) {
        executor.execute {
            try {
                val (curCode, curName) = getInstalledVersion()
                val folderId = CryptoVault.decryptCsrx1(CryptoVault.SEALED_DRIVE_FOLDER_ID)
                val release = fetchLatestFromDriveFolder(folderId)

                if (release == null) {
                    if (interactive) {
                        showToast("A frissítési mappa jelenleg üres vagy offline.")
                    }
                    return@execute
                }

                CryptoVault.saveEncryptedPref(
                    activity,
                    "last_update_check",
                    JSONObject().apply {
                        put("checkedAt", System.currentTimeMillis())
                        put("remoteVersion", release.versionName)
                        put("remoteCode", release.versionCode)
                    }.toString()
                )

                val isNewer = if (release.versionCode > 0 && curCode > 0) {
                    release.versionCode > curCode || compareSemVer(release.versionName, curName) > 0
                } else {
                    compareSemVer(release.versionName, curName) > 0
                }

                if (!isNewer) {
                    if (interactive) {
                        showToast("A CSOROFLIX naprakész (v$curName).")
                    }
                    return@execute
                }

                activity.runOnUiThread {
                    if (activity.isFinishing || activity.isDestroyed) return@runOnUiThread
                    promptAndInstall(release, curName)
                }
            } catch (e: Exception) {
                if (interactive) {
                    showToast("Frissítés-ellenőrzési hiba: ${e.localizedMessage ?: "hálózati hiba"}")
                }
            }
        }
    }

    fun cleanupStaleInstallers(deleteAll: Boolean = false) {
        try {
            val updatesDir = File(activity.cacheDir, "updates")
            if (!updatesDir.exists() || !updatesDir.isDirectory) return
            val (curCode, _) = getInstalledVersion()
            val pendingPath = pendingApkFile?.absolutePath
            updatesDir.listFiles()?.forEach { f ->
                if (!f.name.endsWith(".apk") && !f.name.endsWith(".part")) return@forEach
                if (deleteAll || f.name.endsWith(".part")) {
                    f.delete()
                    return@forEach
                }
                if (pendingPath != null && f.absolutePath == pendingPath) return@forEach
                val pkgInfo = try {
                    @Suppress("DEPRECATION")
                    activity.packageManager.getPackageArchiveInfo(f.absolutePath, 0)
                } catch (_: Exception) {
                    null
                }
                val apkCode = if (pkgInfo != null) PackageInfoCompat.getLongVersionCode(pkgInfo) else -1L
                if (apkCode <= 0L || apkCode <= curCode || pendingApkFile == null) {
                    f.delete()
                }
            }
        } catch (_: Exception) {
        }
    }

    fun resumePendingInstallIfPermitted() {
        val pending = pendingApkFile ?: run {
            cleanupStaleInstallers()
            return
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && !activity.packageManager.canRequestPackageInstalls()) {
            return
        }
        pendingApkFile = null
        if (pending.exists() && pending.length() >= 100_000L) {
            installApkFile(pending)
        } else {
            cleanupStaleInstallers()
        }
    }

    private fun getInstalledVersion(): Pair<Long, String> {
        return try {
            val pInfo = activity.packageManager.getPackageInfo(activity.packageName, 0)
            val code = PackageInfoCompat.getLongVersionCode(pInfo)
            val name = pInfo.versionName ?: "1.0.0"
            Pair(code, name)
        } catch (_: Exception) {
            Pair(1L, "1.0.0")
        }
    }

    private fun fetchLatestFromDriveFolder(folderId: String): ReleaseInfo? {
        val embedUrl = CryptoVault.decryptCsrx1(CryptoVault.SEALED_DRIVE_EMBED_PREFIX) + folderId + "#list"
        val html = httpGetText(embedUrl) ?: run {
            val folderUrl = CryptoVault.decryptCsrx1(CryptoVault.SEALED_DRIVE_FOLDER_PREFIX) + folderId
            httpGetText(folderUrl)
        } ?: return null

        val files = parseDriveFolderEntries(html)
        if (files.isEmpty()) return null

        // 1. Prefer manifest JSON (`csoroflix-update.json`) if present
        val manifestPair = files.firstOrNull { (_, name) ->
            name.equals("csoroflix-update.json", ignoreCase = true)
        }
        if (manifestPair != null) {
            val dlPrefix = CryptoVault.decryptCsrx1(CryptoVault.SEALED_DRIVE_DL_PREFIX)
            val jsonText = httpGetText(dlPrefix + manifestPair.first + "&confirm=t")
                ?: httpGetText(buildConfirmedDriveDownloadUrl(manifestPair.first))
            if (!jsonText.isNullOrBlank()) {
                try {
                    val obj = JSONObject(jsonText)
                    val vName = obj.optString("versionName", "")
                    val vCode = obj.optLong("versionCode", 0L)
                    var apkId = obj.optString("apkFileId", "")
                    if (apkId.isBlank()) {
                        val targetApkName = obj.optString("apkFilename", "")
                        apkId = files.firstOrNull { (_, n) ->
                            targetApkName.isNotBlank() && n.equals(targetApkName, ignoreCase = true)
                        }?.first ?: files.filter { (_, n) ->
                            n.endsWith(".apk", ignoreCase = true)
                        }.maxWithOrNull { a, b ->
                            val va = Regex("""v?(\d+\.\d+(?:\.\d+)?)""", RegexOption.IGNORE_CASE).find(a.second)?.groupValues?.getOrNull(1) ?: "0"
                            val vb = Regex("""v?(\d+\.\d+(?:\.\d+)?)""", RegexOption.IGNORE_CASE).find(b.second)?.groupValues?.getOrNull(1) ?: "0"
                            compareSemVer(va, vb)
                        }?.first.orEmpty()
                    }
                    if (apkId.isNotBlank() && vName.isNotBlank()) {
                        return ReleaseInfo(
                            versionName = vName,
                            versionCode = vCode,
                            apkFileId = apkId,
                            changelog = obj.optString("changelog", ""),
                            expectedSha256 = obj.optString("sha256", "")
                        )
                    }
                } catch (_: Exception) {
                }
            }
        }

        // 2. Fallback: find newest `.apk` by version parsed from filename
        val apkCandidates = files.mapNotNull { (id, name) ->
            if (!name.endsWith(".apk", ignoreCase = true)) return@mapNotNull null
            val vMatch = Regex("""v?(\d+\.\d+(?:\.\d+)?)""", RegexOption.IGNORE_CASE).find(name)
            val verName = vMatch?.groupValues?.getOrNull(1) ?: return@mapNotNull null
            ReleaseInfo(versionName = verName, versionCode = 0L, apkFileId = id)
        }
        return apkCandidates.maxWithOrNull { a, b -> compareSemVer(a.versionName, b.versionName) }
    }

    private fun promptAndInstall(release: ReleaseInfo, currentName: String) {
        val details = buildString {
            append("Új CSOROFLIX verzió érhető el a Google Drive frissítési mappában!\n\n")
            append("Jelenlegi verzió: v").append(currentName).append("\n")
            append("Új verzió: v").append(release.versionName)
            if (release.changelog.isNotBlank()) {
                append("\n\nÚjdonságok:\n").append(release.changelog)
            }
        }
        AlertDialog.Builder(activity)
            .setTitle("Frissítés elérhető (v${release.versionName})")
            .setMessage(details)
            .setPositiveButton("Letöltés és telepítés") { _, _ ->
                downloadAndInstallApk(release)
            }
            .setNeutralButton("Böngészőben") { _, _ ->
                openInBrowser(buildConfirmedDriveDownloadUrl(release.apkFileId))
            }
            .setNegativeButton("Később", null)
            .show()
    }

    private fun downloadAndInstallApk(release: ReleaseInfo) {
        val cancelled = AtomicBoolean(false)
        val statusText = TextView(activity).apply {
            text = "Kapcsolódás a Google Drive-hoz..."
            setPadding(48, 32, 48, 12)
        }
        val progressBar = ProgressBar(activity, null, android.R.attr.progressBarStyleHorizontal).apply {
            isIndeterminate = true
            max = 100
            setPadding(48, 12, 48, 24)
        }
        val container = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            addView(statusText)
            addView(progressBar)
        }
        val progressDialog = AlertDialog.Builder(activity)
            .setTitle("Frissítés letöltése (v${release.versionName})")
            .setView(container)
            .setCancelable(false)
            .setNegativeButton("Mégse") { _, _ ->
                cancelled.set(true)
            }
            .create()
        progressDialog.show()

        executor.execute {
            try {
                val updatesDir = File(activity.cacheDir, "updates").apply { mkdirs() }
                // Remove older cached APKs first to avoid stale files/space issues
                updatesDir.listFiles()?.forEach { oldFile ->
                    if (oldFile.name.endsWith(".apk") || oldFile.name.endsWith(".part")) {
                        oldFile.delete()
                    }
                }
                val apkFile = File(updatesDir, "csoroflix-v${release.versionName}.apk")
                val fallbackUrl = CryptoVault.decryptCsrx1(CryptoVault.SEALED_DRIVE_DL_PREFIX) + release.apkFileId

                val ok = downloadApkFromDrive(
                    fileId = release.apkFileId,
                    fallbackUrl = fallbackUrl,
                    destFile = apkFile,
                    expectedSha256 = release.expectedSha256,
                    isCancelled = { cancelled.get() },
                    onProgress = { downloaded, total ->
                        activity.runOnUiThread {
                            if (!progressDialog.isShowing) return@runOnUiThread
                            if (total > 0L) {
                                val pct = ((downloaded * 100L) / total).toInt().coerceIn(0, 100)
                                progressBar.isIndeterminate = false
                                progressBar.progress = pct
                                val dlMb = String.format("%.1f", downloaded / 1_048_576.0)
                                val totMb = String.format("%.1f", total / 1_048_576.0)
                                statusText.text = "Letöltve: $pct% ($dlMb / $totMb MB)"
                            } else {
                                val dlMb = String.format("%.1f", downloaded / 1_048_576.0)
                                statusText.text = "Letöltve: $dlMb MB..."
                            }
                        }
                    }
                )

                activity.runOnUiThread {
                    if (progressDialog.isShowing) progressDialog.dismiss()
                    if (cancelled.get()) return@runOnUiThread
                    if (activity.isFinishing || activity.isDestroyed) return@runOnUiThread

                    if (!ok || !apkFile.exists()) {
                        showDownloadErrorDialog(release)
                        return@runOnUiThread
                    }
                    installApkFile(apkFile)
                }
            } catch (e: Exception) {
                activity.runOnUiThread {
                    if (progressDialog.isShowing) progressDialog.dismiss()
                    if (!cancelled.get()) {
                        showDownloadErrorDialog(release, e.localizedMessage)
                    }
                }
            }
        }
    }

    private fun showDownloadErrorDialog(release: ReleaseInfo, reason: String? = null) {
        if (activity.isFinishing || activity.isDestroyed) return
        val msg = buildString {
            append("Nem sikerült ellenőrzött APK-ként letölteni a frissítést.")
            if (!reason.isNullOrBlank()) append("\n\nOk: ").append(reason)
            append("\n\nMegnyithatja közvetlenül a böngészőben a Google Drive letöltést is:")
        }
        AlertDialog.Builder(activity)
            .setTitle("Letöltési hiba")
            .setMessage(msg)
            .setPositiveButton("Letöltés böngészőben") { _, _ ->
                openInBrowser(buildConfirmedDriveDownloadUrl(release.apkFileId))
            }
            .setNegativeButton("Bezárás", null)
            .show()
    }

    fun installApkFile(apkFile: File) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && !activity.packageManager.canRequestPackageInstalls()) {
            pendingApkFile = apkFile
            AlertDialog.Builder(activity)
                .setTitle("Telepítési engedély szükséges")
                .setMessage(
                    "Az automatikus frissítés telepítéséhez engedélyezze az 'Ismeretlen alkalmazások telepítése' opciót a CSOROFLIX számára. Amint engedélyezi és visszalép, a telepítés automatikusan elindul."
                )
                .setPositiveButton("Beállítások megnyitása") { _, _ ->
                    val settingsIntent = Intent(
                        Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                        Uri.parse("package:${activity.packageName}")
                    )
                    activity.startActivity(settingsIntent)
                }
                .setNegativeButton("Mégse") { _, _ ->
                    pendingApkFile = null
                }
                .show()
            return
        }

        // Preferred on Samsung One UI & Android 8-15: stream directly into PackageInstaller.Session
        // to avoid FileProvider/cache URI "Előkészítés / Staging app" freezes.
        if (installViaPackageInstallerSession(apkFile)) {
            return
        }
        installViaIntentFallback(apkFile)
    }

    private fun installViaPackageInstallerSession(apkFile: File): Boolean {
        val appCtx = activity.applicationContext
        val installer = appCtx.packageManager.packageInstaller
        var session: PackageInstaller.Session? = null
        return try {
            val params = PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL).apply {
                setAppPackageName(appCtx.packageName)
            }
            val sessionId = installer.createSession(params)
            val action = "${appCtx.packageName}.ACTION_OTA_INSTALL_$sessionId"

            val receiver = object : BroadcastReceiver() {
                override fun onReceive(context: Context?, intent: Intent?) {
                    if (intent == null) return
                    val status = intent.getIntExtra(PackageInstaller.EXTRA_STATUS, -999)
                    when (status) {
                        PackageInstaller.STATUS_PENDING_USER_ACTION -> {
                            val confirmIntent = IntentCompat.getParcelableExtra(
                                intent,
                                Intent.EXTRA_INTENT,
                                Intent::class.java
                            )
                            if (confirmIntent != null) {
                                activity.runOnUiThread {
                                    if (activity.isFinishing || activity.isDestroyed) return@runOnUiThread
                                    try {
                                        activity.startActivity(confirmIntent)
                                    } catch (_: Exception) {
                                        try {
                                            confirmIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                                            activity.startActivity(confirmIntent)
                                        } catch (_: Exception) {
                                            unregisterSafe(this)
                                            installViaIntentFallback(apkFile)
                                        }
                                    }
                                }
                            } else {
                                unregisterSafe(this)
                            }
                        }

                        PackageInstaller.STATUS_SUCCESS -> {
                            unregisterSafe(this)
                            pendingApkFile = null
                            cleanupStaleInstallers(deleteAll = true)
                            showToast("CSOROFLIX frissítés sikeresen telepítve!")
                        }

                        else -> {
                            unregisterSafe(this)
                            val errMsg = intent.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE).orEmpty()
                            if (status != PackageInstaller.STATUS_FAILURE_ABORTED) {
                                activity.runOnUiThread {
                                    if (!activity.isFinishing && !activity.isDestroyed) {
                                        showSamsungInstallFallbackDialog(apkFile, errMsg)
                                    }
                                }
                            }
                        }
                    }
                }

                private fun unregisterSafe(rc: BroadcastReceiver) {
                    try {
                        appCtx.unregisterReceiver(rc)
                    } catch (_: Exception) {
                    }
                }
            }

            ContextCompat.registerReceiver(
                appCtx,
                receiver,
                IntentFilter(action),
                ContextCompat.RECEIVER_NOT_EXPORTED
            )

            session = installer.openSession(sessionId)
            session.openWrite("csoroflix_update.apk", 0, apkFile.length()).use { out ->
                apkFile.inputStream().use { input ->
                    val buf = ByteArray(16384)
                    while (true) {
                        val r = input.read(buf)
                        if (r <= 0) break
                        out.write(buf, 0, r)
                    }
                }
                session.fsync(out)
            }

            val statusIntent = Intent(action).apply {
                setPackage(appCtx.packageName)
            }
            val piFlags = PendingIntent.FLAG_UPDATE_CURRENT or
                (if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) PendingIntent.FLAG_MUTABLE else 0)
            val callback = PendingIntent.getBroadcast(appCtx, sessionId, statusIntent, piFlags)

            session.commit(callback.intentSender)
            session.close()
            session = null
            true
        } catch (_: Exception) {
            try {
                session?.abandon()
            } catch (_: Exception) {
            }
            false
        }
    }

    @Suppress("DEPRECATION")
    private fun installViaIntentFallback(apkFile: File) {
        try {
            val uri = FileProvider.getUriForFile(activity, "${activity.packageName}.fileprovider", apkFile)
            val installIntent = Intent(Intent.ACTION_INSTALL_PACKAGE).apply {
                setDataAndType(uri, "application/vnd.android.package-archive")
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                putExtra(Intent.EXTRA_NOT_UNKNOWN_SOURCE, true)
                putExtra(Intent.EXTRA_RETURN_RESULT, true)
            }
            activity.startActivity(installIntent)
        } catch (_: Exception) {
            try {
                val uri = FileProvider.getUriForFile(activity, "${activity.packageName}.fileprovider", apkFile)
                val viewIntent = Intent(Intent.ACTION_VIEW).apply {
                    setDataAndType(uri, "application/vnd.android.package-archive")
                    addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                }
                activity.startActivity(viewIntent)
            } catch (e2: Exception) {
                showToast("Telepítő indítási hiba: ${e2.localizedMessage ?: "ismeretlen"}")
            }
        }
    }

    private fun showSamsungInstallFallbackDialog(apkFile: File, statusMessage: String) {
        val hint = buildString {
            append("A rendszertelepítő nem tudta befejezni a frissítést.")
            if (statusMessage.isNotBlank()) {
                append("\n\nRendszerüzenet: ").append(statusMessage)
            }
            append("\n\nMegjegyzés Samsung telefonon: ha a Beállítások → Biztonság és adatvédelem → Automatikus blokkoló funkció be van kapcsolva, az blokkolja a külső APK-frissítéseket.")
        }
        AlertDialog.Builder(activity)
            .setTitle("Telepítés folytatása")
            .setMessage(hint)
            .setPositiveButton("Klasszikus telepítő") { _, _ ->
                installViaIntentFallback(apkFile)
            }
            .setNegativeButton("Bezárás", null)
            .show()
    }

    private fun openInBrowser(url: String) {
        try {
            activity.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
        } catch (_: Exception) {
        }
    }

    private fun openFollowingRedirects(urlStr: String, readTimeoutMs: Int = 15000): HttpURLConnection? {
        var current = urlStr
        for (hop in 0 until 6) {
            val conn = (URL(current).openConnection() as HttpURLConnection).apply {
                instanceFollowRedirects = true
                connectTimeout = 12000
                readTimeout = readTimeoutMs
                setRequestProperty("User-Agent", "CsoroflixUpdater/1.0")
            }
            val code = conn.responseCode
            if (code in 300..399) {
                val loc = conn.getHeaderField("Location")
                conn.disconnect()
                if (loc.isNullOrBlank()) return null
                current = URL(URL(current), loc).toString()
                continue
            }
            if (code in 200..299) {
                return conn
            }
            conn.disconnect()
            return null
        }
        return null
    }

    private fun httpGetText(urlStr: String): String? {
        val conn = openFollowingRedirects(urlStr, readTimeoutMs = 12000) ?: return null
        return try {
            conn.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
        } catch (_: Exception) {
            null
        } finally {
            conn.disconnect()
        }
    }

    private fun downloadApkFromDrive(
        fileId: String,
        fallbackUrl: String,
        destFile: File,
        expectedSha256: String,
        isCancelled: () -> Boolean,
        onProgress: (Long, Long) -> Unit
    ): Boolean {
        val candidates = listOf(buildConfirmedDriveDownloadUrl(fileId), fallbackUrl)
        var targetConn: HttpURLConnection? = null

        for (candidateUrl in candidates) {
            val conn = openFollowingRedirects(candidateUrl, readTimeoutMs = 30000) ?: continue
            val cType = (conn.contentType ?: "").lowercase()
            if (cType.contains("text/html")) {
                val html = try {
                    conn.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
                } catch (_: Exception) {
                    ""
                } finally {
                    conn.disconnect()
                }
                val confirmedFormUrl = parseDriveVirusWarningFormUrl(html)
                if (!confirmedFormUrl.isNullOrBlank()) {
                    targetConn = openFollowingRedirects(confirmedFormUrl, readTimeoutMs = 30000)
                    if (targetConn != null) break
                }
                continue
            }
            targetConn = conn
            break
        }

        val finalConn = targetConn ?: return false
        return try {
            val totalLen = finalConn.contentLengthLong
            val tmpFile = File(destFile.parentFile, "${destFile.name}.part")
            val digest = MessageDigest.getInstance("SHA-256")
            var downloaded = 0L
            var lastUiTs = 0L

            finalConn.inputStream.use { input ->
                FileOutputStream(tmpFile).use { out ->
                    val buf = ByteArray(16384)
                    while (true) {
                        if (isCancelled()) {
                            tmpFile.delete()
                            return false
                        }
                        val r = input.read(buf)
                        if (r <= 0) break
                        // Check first chunk isn't unexpectedly an HTML error/warning page
                        if (downloaded == 0L && r >= 5) {
                            val head = String(buf, 0, minOf(r, 15), Charsets.UTF_8).trimStart()
                            if (head.startsWith("<")) {
                                tmpFile.delete()
                                return false
                            }
                        }
                        out.write(buf, 0, r)
                        digest.update(buf, 0, r)
                        downloaded += r
                        val now = System.currentTimeMillis()
                        if (now - lastUiTs > 150L || (totalLen > 0 && downloaded >= totalLen)) {
                            lastUiTs = now
                            onProgress(downloaded, totalLen)
                        }
                    }
                    out.flush()
                }
            }

            if (tmpFile.length() < 100_000L) {
                tmpFile.delete()
                return false
            }
            val magic = ByteArray(2)
            tmpFile.inputStream().use { it.read(magic) }
            if (magic[0] != 'P'.code.toByte() || magic[1] != 'K'.code.toByte()) {
                tmpFile.delete()
                return false
            }
            if (expectedSha256.isNotBlank()) {
                val actualSha = digest.digest().joinToString("") { "%02x".format(it) }
                if (!actualSha.equals(expectedSha256.trim(), ignoreCase = true)) {
                    tmpFile.delete()
                    return false
                }
            }
            if (destFile.exists()) destFile.delete()
            tmpFile.renameTo(destFile)
        } catch (_: Exception) {
            false
        } finally {
            finalConn.disconnect()
        }
    }

    private fun showToast(msg: String) {
        activity.runOnUiThread {
            if (!activity.isFinishing && !activity.isDestroyed) {
                Toast.makeText(activity, msg, Toast.LENGTH_LONG).show()
            }
        }
    }

    companion object {
        @Volatile
        var pendingApkFile: File? = null

        fun buildConfirmedDriveDownloadUrl(fileId: String): String {
            val encId = URLEncoder.encode(fileId.trim(), "UTF-8")
            return "https://drive.usercontent.google.com/download?id=$encId&export=download&confirm=t"
        }

        fun parseDriveVirusWarningFormUrl(html: String): String? {
            if (html.isBlank()) return null
            val formTagMatch = Regex(
                """<form\b([^>]*)>([\s\S]*?)</form>""",
                RegexOption.IGNORE_CASE
            ).findAll(html).firstOrNull { m ->
                val attrs = m.groupValues[1]
                attrs.contains("download-form", ignoreCase = true) || attrs.contains("usercontent.google.com", ignoreCase = true)
            } ?: return null

            val formAttrs = formTagMatch.groupValues[1]
            val innerHtml = formTagMatch.groupValues[2]
            val actionUrl = Regex("""action=["']([^"']+)["']""", RegexOption.IGNORE_CASE)
                .find(formAttrs)?.groupValues?.getOrNull(1)?.trim().orEmpty()
            if (actionUrl.isBlank()) return null

            val params = ArrayList<String>()
            val inputRegex = Regex("""<input\b[^>]*>""", RegexOption.IGNORE_CASE)
            val nameRegex = Regex("""name=["']([^"']+)["']""", RegexOption.IGNORE_CASE)
            val valRegex = Regex("""value=["']([^"']*)["']""", RegexOption.IGNORE_CASE)

            for (m in inputRegex.findAll(innerHtml)) {
                val tag = m.value
                if (tag.contains("""type="submit"""", ignoreCase = true) || tag.contains("""type='submit'""", ignoreCase = true)) {
                    continue
                }
                val name = nameRegex.find(tag)?.groupValues?.getOrNull(1) ?: continue
                val value = valRegex.find(tag)?.groupValues?.getOrNull(1) ?: ""
                params.add("${URLEncoder.encode(name, "UTF-8")}=${URLEncoder.encode(value, "UTF-8")}")
            }
            if (params.isEmpty()) return null
            val sep = if (actionUrl.contains("?")) "&" else "?"
            return actionUrl + sep + params.joinToString("&")
        }

        fun parseDriveFolderEntries(html: String): List<Pair<String, String>> {
            val out = LinkedHashMap<String, String>()
            val flipEntryRegex = Regex(
                """id=["']entry-([A-Za-z0-9_-]{15,})["'][\s\S]{0,1200}?<div\s+class=["']flip-entry-title["'][^>]*>([^<]+)<""",
                RegexOption.IGNORE_CASE
            )
            for (m in flipEntryRegex.findAll(html)) {
                val id = m.groupValues[1].trim()
                val name = m.groupValues[2].trim()
                if (name.isNotBlank()) out[id] = name
            }
            val linkRegex = Regex(
                """href=["']https://drive\.google\.com/file/d/([A-Za-z0-9_-]{15,})[^"']*["'][^>]*>(?:[\s\S]{0,600}?<div[^>]*flip-entry-title[^>]*>)?([^<]+)<""",
                RegexOption.IGNORE_CASE
            )
            for (m in linkRegex.findAll(html)) {
                val id = m.groupValues[1].trim()
                val name = m.groupValues[2].trim()
                if (name.isNotBlank() && !out.containsKey(id)) out[id] = name
            }
            val dataRegex = Regex("""\["([A-Za-z0-9_-]{20,})",\["[^"]*"\],"([^"]+\.(?:apk|json))"[^]]*]""", RegexOption.IGNORE_CASE)
            for (m in dataRegex.findAll(html)) {
                val id = m.groupValues[1].trim()
                val name = m.groupValues[2].trim()
                if (!out.containsKey(id)) out[id] = name
            }
            return out.entries.map { it.key to it.value }
        }

        fun compareSemVer(a: String, b: String): Int {
            val pa = a.trim().removePrefix("v").split(".").map { it.toIntOrNull() ?: 0 }
            val pb = b.trim().removePrefix("v").split(".").map { it.toIntOrNull() ?: 0 }
            val maxLen = maxOf(pa.size, pb.size)
            for (i in 0 until maxLen) {
                val va = pa.getOrElse(i) { 0 }
                val vb = pb.getOrElse(i) { 0 }
                if (va != vb) return va.compareTo(vb)
            }
            return 0
        }
    }
}

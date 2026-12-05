package hu.csoroflix.android

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings
import android.widget.Toast
import androidx.appcompat.app.AlertDialog
import androidx.core.content.FileProvider
import androidx.core.content.pm.PackageInfoCompat
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors

/**
 * Checks the configured Google Drive update folder on startup, downloads newer APK releases,
 * and launches Android's system package installer via FileProvider.
 */
class UpdateManager(private val activity: Activity) {

    data class ReleaseInfo(
        val versionName: String,
        val versionCode: Long,
        val apkFileId: String,
        val changelog: String = ""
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

        // 1. Prefer signed manifest JSON (`csoroflix-update.json`) if present
        val manifestPair = files.firstOrNull { (_, name) ->
            name.equals("csoroflix-update.json", ignoreCase = true)
        }
        if (manifestPair != null) {
            val dlPrefix = CryptoVault.decryptCsrx1(CryptoVault.SEALED_DRIVE_DL_PREFIX)
            val jsonText = httpGetText(dlPrefix + manifestPair.first)
            if (!jsonText.isNullOrBlank()) {
                try {
                    val obj = JSONObject(jsonText)
                    val vName = obj.optString("versionName", "")
                    val vCode = obj.optLong("versionCode", 0L)
                    var apkId = obj.optString("apkFileId", "")
                    if (apkId.isBlank()) {
                        val targetApkName = obj.optString("apkFilename", "")
                        apkId = files.firstOrNull { (_, n) ->
                            n.equals(targetApkName, ignoreCase = true) || n.endsWith(".apk", ignoreCase = true)
                        }?.first.orEmpty()
                    }
                    if (apkId.isNotBlank() && vName.isNotBlank()) {
                        return ReleaseInfo(
                            versionName = vName,
                            versionCode = vCode,
                            apkFileId = apkId,
                            changelog = obj.optString("changelog", "")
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
            .setNegativeButton("Később", null)
            .show()
    }

    private fun downloadAndInstallApk(release: ReleaseInfo) {
        showToast("Frissítés letöltése folyamatban (v${release.versionName})...")
        executor.execute {
            try {
                val updatesDir = File(activity.cacheDir, "updates").apply { mkdirs() }
                val apkFile = File(updatesDir, "csoroflix-v${release.versionName}.apk")
                val dlUrl = CryptoVault.decryptCsrx1(CryptoVault.SEALED_DRIVE_DL_PREFIX) + release.apkFileId

                if (!downloadFile(dlUrl, apkFile)) {
                    showToast("Nem sikerült letölteni a frissítést a Google Drive-ból.")
                    return@execute
                }

                activity.runOnUiThread {
                    if (activity.isFinishing || activity.isDestroyed) return@runOnUiThread
                    launchApkInstaller(apkFile)
                }
            } catch (e: Exception) {
                showToast("Letöltési hiba: ${e.localizedMessage ?: "sikertelen"}")
            }
        }
    }

    private fun launchApkInstaller(apkFile: File) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && !activity.packageManager.canRequestPackageInstalls()) {
            AlertDialog.Builder(activity)
                .setTitle("Telepítési engedély szükséges")
                .setMessage("Az automatikus frissítés telepítéséhez engedélyezze az 'Ismeretlen alkalmazások telepítése' opciót a CSOROFLIX számára, majd indítsa újra a frissítést.")
                .setPositiveButton("Beállítások megnyitása") { _, _ ->
                    val settingsIntent = Intent(
                        Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                        Uri.parse("package:${activity.packageName}")
                    )
                    activity.startActivity(settingsIntent)
                }
                .setNegativeButton("Mégse", null)
                .show()
            return
        }

        val uri = FileProvider.getUriForFile(activity, "${activity.packageName}.fileprovider", apkFile)
        val installIntent = Intent(Intent.ACTION_VIEW).apply {
            setDataAndType(uri, "application/vnd.android.package-archive")
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }
        activity.startActivity(installIntent)
    }

    private fun httpGetText(urlStr: String): String? {
        var conn: HttpURLConnection? = null
        return try {
            conn = (URL(urlStr).openConnection() as HttpURLConnection).apply {
                instanceFollowRedirects = true
                connectTimeout = 10000
                readTimeout = 12000
                setRequestProperty("User-Agent", "CsoroflixUpdater/1.0")
            }
            if (conn.responseCode !in 200..299) return null
            conn.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
        } catch (_: Exception) {
            null
        } finally {
            conn?.disconnect()
        }
    }

    private fun downloadFile(urlStr: String, destFile: File): Boolean {
        var conn: HttpURLConnection? = null
        return try {
            conn = (URL(urlStr).openConnection() as HttpURLConnection).apply {
                instanceFollowRedirects = true
                connectTimeout = 15000
                readTimeout = 30000
                setRequestProperty("User-Agent", "CsoroflixUpdater/1.0")
            }
            if (conn.responseCode !in 200..299) return false
            val tmpFile = File(destFile.parentFile, "${destFile.name}.part")
            conn.inputStream.use { input ->
                FileOutputStream(tmpFile).use { out ->
                    val buf = ByteArray(16384)
                    while (true) {
                        val r = input.read(buf)
                        if (r <= 0) break
                        out.write(buf, 0, r)
                    }
                }
            }
            // Validate APK (ZIP 'PK' magic header & non-trivial size)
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
            if (destFile.exists()) destFile.delete()
            tmpFile.renameTo(destFile)
        } catch (_: Exception) {
            false
        } finally {
            conn?.disconnect()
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
        fun parseDriveFolderEntries(html: String): List<Pair<String, String>> {
            val out = LinkedHashMap<String, String>()
            // Primary Drive embeddedfolderview structure: id="entry-<ID>" ... <div class="flip-entry-title">NAME</div>
            val flipEntryRegex = Regex(
                """id=["']entry-([A-Za-z0-9_-]{15,})["'][\s\S]{0,1200}?<div\s+class=["']flip-entry-title["'][^>]*>([^<]+)<""",
                RegexOption.IGNORE_CASE
            )
            for (m in flipEntryRegex.findAll(html)) {
                val id = m.groupValues[1].trim()
                val name = m.groupValues[2].trim()
                if (name.isNotBlank()) out[id] = name
            }
            // Fallback direct <a href="/file/d/<ID>/...">...TITLE...</a>
            val linkRegex = Regex(
                """href=["']https://drive\.google\.com/file/d/([A-Za-z0-9_-]{15,})[^"']*["'][^>]*>(?:[\s\S]{0,600}?<div[^>]*flip-entry-title[^>]*>)?([^<]+)<""",
                RegexOption.IGNORE_CASE
            )
            for (m in linkRegex.findAll(html)) {
                val id = m.groupValues[1].trim()
                val name = m.groupValues[2].trim()
                if (name.isNotBlank() && !out.containsKey(id)) out[id] = name
            }
            // Fallback Drive data payload pattern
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

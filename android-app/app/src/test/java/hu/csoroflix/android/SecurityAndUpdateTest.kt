package hu.csoroflix.android

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class SecurityAndUpdateTest {

    @Test
    fun semVerComparisonOrdersCorrectly() {
        assertTrue(UpdateManager.compareSemVer("1.0.7", "1.0.6") > 0)
        assertTrue(UpdateManager.compareSemVer("v1.1.0", "1.0.9") > 0)
        assertEquals(0, UpdateManager.compareSemVer("1.0.6", "v1.0.6"))
        assertTrue(UpdateManager.compareSemVer("1.0.5", "1.0.6") < 0)
    }

    @Test
    fun decryptsSealedDriveFolderAndAppUrl() {
        val folderId = CryptoVault.decryptCsrx1(CryptoVault.SEALED_DRIVE_FOLDER_ID)
        assertEquals("1sb6fTBsNjdBmaJqBX0ezabYxKYKdoADA", folderId)

        val appUrl = CryptoVault.decryptCsrx1(CryptoVault.SEALED_APP_URL)
        assertTrue(appUrl.startsWith("https://"))
    }

    @Test
    fun parsesDriveEmbeddedFolderViewEntries() {
        val sampleHtml = """
            <div class="flip-entries">
              <div class="flip-entry" id="entry-1RQW_lMyUyPLgc1CUOdLP5eO0O46ZQXlU" tabindex="0">
                <div class="flip-entry-info">
                  <a href="https://drive.google.com/file/d/1RQW_lMyUyPLgc1CUOdLP5eO0O46ZQXlU/view?usp=drive_web">
                    <div class="flip-entry-visual"><img src="https://example.com/icon.png"/></div>
                    <div class="flip-entry-title">CSOROFLIX-android-v1.0.7.apk</div>
                  </a>
                </div>
              </div>
              <div class="flip-entry" id="entry-1EEYHNYrS3swNMPZJWsOgtsRdK3GPPGHn" tabindex="0">
                <div class="flip-entry-info">
                  <a href="https://drive.google.com/file/d/1EEYHNYrS3swNMPZJWsOgtsRdK3GPPGHn/view?usp=drive_web">
                    <div class="flip-entry-title">csoroflix-update.json</div>
                  </a>
                </div>
              </div>
            </div>
        """.trimIndent()
        val parsed = UpdateManager.parseDriveFolderEntries(sampleHtml)
        assertEquals(2, parsed.size)
        assertEquals("1RQW_lMyUyPLgc1CUOdLP5eO0O46ZQXlU", parsed[0].first)
        assertEquals("CSOROFLIX-android-v1.0.7.apk", parsed[0].second)
        assertEquals("1EEYHNYrS3swNMPZJWsOgtsRdK3GPPGHn", parsed[1].first)
        assertEquals("csoroflix-update.json", parsed[1].second)
    }

    @Test
    fun adBlockerFiltersTrackersAndPopupsWhilePreservingVideoHosts() {
        assertTrue(AdBlocker.isAdOrTrackerHost("googleads.g.doubleclick.net"))
        assertTrue(AdBlocker.isAdOrTrackerHost("pagead2.googlesyndication.com"))
        assertTrue(AdBlocker.isAdOrTrackerHost("hu.hit.gemius.pl"))
        assertTrue(AdBlocker.isAdOrTrackerHost("adocean.pl"))
        assertTrue(AdBlocker.isAdOrTrackerHost("ad.adverticum.net"))
        assertTrue(AdBlocker.isAdOrTrackerHost("cdn.popads.net"))

        assertTrue(!AdBlocker.isAdOrTrackerHost("www.youtube.com"))
        assertTrue(!AdBlocker.isAdOrTrackerHost("www.youtube-nocookie.com"))
        assertTrue(!AdBlocker.isAdOrTrackerHost("rr3---sn-4g5e6nsz.googlevideo.com"))
        assertTrue(!AdBlocker.isAdOrTrackerHost("videa.hu"))
        assertTrue(!AdBlocker.isAdOrTrackerHost("embed.indavideo.hu"))
        assertTrue(!AdBlocker.isAdOrTrackerHost("appassets.androidplatform.net"))
        assertTrue(!AdBlocker.isAdOrTrackerHost("quantcast.mgr.consensu.org"))

        assertTrue(AdBlocker.shouldBlockMainFrameNavigation("spam-casino.example", "https"))
        assertTrue(!AdBlocker.shouldBlockMainFrameNavigation("appassets.androidplatform.net", "https"))
        assertTrue(!AdBlocker.shouldBlockMainFrameNavigation("", "about"))
    }

    @Test
    fun parsesDriveVirusWarningFormUrlCorrectly() {
        val sampleWarningHtml = """
            <html><head><title>Google Drive - Virus scan warning</title></head><body>
            <form id="download-form" action="https://drive.usercontent.google.com/download" method="get">
              <input type="submit" value="Download anyway"/>
              <input type="hidden" name="id" value="1TWHmLTSKcxknejtZGmRnlatVDu3rh8mH">
              <input type="hidden" name="export" value="download">
              <input type="hidden" name="confirm" value="t">
              <input type="hidden" name="uuid" value="c611d242-5be0-431d-be0c-a9cd328359cf">
            </form>
            </body></html>
        """.trimIndent()
        val parsedUrl = UpdateManager.parseDriveVirusWarningFormUrl(sampleWarningHtml)
        assertTrue(parsedUrl != null && parsedUrl.startsWith("https://drive.usercontent.google.com/download?"))
        assertTrue(parsedUrl!!.contains("confirm=t"))
        assertTrue(parsedUrl.contains("uuid=c611d242-5be0-431d-be0c-a9cd328359cf"))
        assertTrue(parsedUrl.contains("id=1TWHmLTSKcxknejtZGmRnlatVDu3rh8mH"))
    }

    @Test
    fun remoteControlOtpAndPairingUriParseCorrectly() {
        repeat(20) {
            val otp = RemoteControlServer.generateOneTimeCode()
            assertEquals(6, otp.length)
            assertTrue(otp.all { it.isDigit() })
            val num = otp.toInt()
            assertTrue(num in 100000..999999)
        }
        val parsed = RemoteControlServer.parsePairingUri("csoroflix://remote?h=192.168.1.45&p=18457&c=482910")
        assertTrue(parsed != null)
        assertEquals("192.168.1.45", parsed!!.first)
        assertEquals(18457, parsed.second)
        assertEquals("482910", parsed.third)

        assertTrue(RemoteControlServer.parsePairingUri("invalid-uri") == null)
        assertTrue(RemoteControlServer.parsePairingUri("csoroflix://remote?h=192.168.1.45&p=99999") == null)
    }
}

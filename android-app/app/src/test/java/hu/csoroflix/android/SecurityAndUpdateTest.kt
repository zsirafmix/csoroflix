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
}

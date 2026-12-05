package hu.csoroflix.android

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.io.ByteArrayOutputStream
import java.nio.charset.StandardCharsets
import java.security.KeyStore
import java.security.MessageDigest
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.Mac
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.IvParameterSpec
import javax.crypto.spec.SecretKeySpec

/**
 * Cryptographic vault for CSOROFLIX Android:
 * 1. Decrypts shipped CSRX1 (AES-256-CTR + HMAC-SHA256) sealed links and config.
 * 2. Encrypts local native app preferences/state via AndroidKeyStore AES-256-GCM.
 */
object CryptoVault {

    private const val TOKEN_PREFIX = "CSRX1:"
    private const val KEYSTORE_ALIAS = "csoroflix_native_vault_v1"
    private const val PREF_NAME = "csoroflix_vault_prefs"

    const val SEALED_DRIVE_FOLDER_ID =
        "CSRX1:FZSleqxCbmA+jQXSETqmXw==:1uRGDytpe+oLnFj1d9ei+nbwr/5g5zSaOm9UOlALt6A=:FHrykHYhD9757nLGuWCyDL8ZRakWL6HU3wgp9jImNCeN"
    const val SEALED_DRIVE_EMBED_PREFIX =
        "CSRX1:00Q4lKzuWKCZ6dhsmWIV/Q==:J2lBHjhDCUcjjEZ3tQjdF5zLbdo9p0Z7zkKxpJJZcow=:poGWu3pUhSQQ2pzPu17MXs5OIQbHDVlecyfElIbAN0b7TvqMZB3JPdotSowlxrM="
    const val SEALED_DRIVE_FOLDER_PREFIX =
        "CSRX1:3NwuvEcuaryfFxFTh6r7Vg==:Xi3AlE8sTx46fW6BSS6wZSRAw7dAv2BNhou0W386Fvk=:JAqbOTnfRCKSgnizbIM2Q7xfS6JT7cSsZSkmIDoSuveNJOso5n0A"
    const val SEALED_DRIVE_DL_PREFIX =
        "CSRX1:nOuiNWigc9/Z/D6olKqxwA==:MAVi8QQavLNRmF1cMbjs76qhEY8YlQwim/UKZQfae6g=:/yJHWMr0WM/5yTds9aodG69QIXZeeomKA6Iq+xDU7/d94N5v+xxfWYhMGyqujH6EL0vID72iAGGc7Lz6LBZ3eGN8USevIaY7ab7P"
    const val SEALED_APP_URL =
        "CSRX1:k0fPFcchgN98wJ48GAVnAQ==:LRI+bq3rRlQwmXFQHLsn99Kg/3u5GaLjB7jiHshR2ns=:TxiwCtwNrMXjmrM9WmSnM7UUNL77YzIKVNokuwEstmgdf4Qd3uTsLf63J3iCRmCHjI7Oz3Y9KYrqVmM="

    private val masterSeed: ByteArray by lazy {
        listOf("CSOROFLIX", "2026", "V1", "VAULT", "HU-STREAM-SHIELD")
            .joinToString("|")
            .toByteArray(StandardCharsets.UTF_8)
    }

    private fun deriveStreamKeys(): Pair<ByteArray, ByteArray> {
        val sha = MessageDigest.getInstance("SHA-256")
        val kEnc = sha.digest("CSOROFLIX_ENC|".toByteArray(StandardCharsets.UTF_8) + masterSeed)
        sha.reset()
        val kMac = sha.digest("CSOROFLIX_MAC|".toByteArray(StandardCharsets.UTF_8) + masterSeed)
        return Pair(kEnc, kMac)
    }

    private const val B64_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"

    private fun b64Encode(data: ByteArray): String {
        val sb = StringBuilder(((data.size + 2) / 3) * 4)
        var i = 0
        while (i < data.size) {
            val a = data[i].toInt() and 0xFF
            val hasB = i + 1 < data.size
            val hasC = i + 2 < data.size
            val b = if (hasB) data[i + 1].toInt() and 0xFF else 0
            val c = if (hasC) data[i + 2].toInt() and 0xFF else 0
            sb.append(B64_CHARS[a ushr 2])
            sb.append(B64_CHARS[((a and 3) shl 4) or (b ushr 4)])
            sb.append(if (hasB) B64_CHARS[((b and 15) shl 2) or (c ushr 6)] else '=')
            sb.append(if (hasC) B64_CHARS[c and 63] else '=')
            i += 3
        }
        return sb.toString()
    }

    private fun b64Decode(b64: String): ByteArray {
        val clean = b64.filter { it in B64_CHARS || it == '=' }
        val out = ByteArrayOutputStream()
        var i = 0
        while (i + 3 < clean.length) {
            val e1 = B64_CHARS.indexOf(clean[i])
            val e2 = B64_CHARS.indexOf(clean[i + 1])
            val c3 = clean[i + 2]
            val c4 = clean[i + 3]
            val e3 = if (c3 == '=') 0 else B64_CHARS.indexOf(c3)
            val e4 = if (c4 == '=') 0 else B64_CHARS.indexOf(c4)
            out.write((e1 shl 2) or (e2 ushr 4))
            if (c3 != '=') out.write(((e2 and 15) shl 4) or (e3 ushr 2))
            if (c4 != '=') out.write(((e3 and 3) shl 6) or e4)
            i += 4
        }
        return out.toByteArray()
    }

    fun decryptCsrx1(token: String): String {
        if (!token.startsWith(TOKEN_PREFIX)) return token
        val parts = token.substring(TOKEN_PREFIX.length).split(":")
        require(parts.size == 3) { "Invalid CSRX1 token format" }
        val iv = b64Decode(parts[0])
        val tag = b64Decode(parts[1])
        val ct = b64Decode(parts[2])
        val (kEnc, kMac) = deriveStreamKeys()

        val mac = Mac.getInstance("HmacSHA256")
        mac.init(SecretKeySpec(kMac, "HmacSHA256"))
        mac.update(iv)
        mac.update(ct)
        val expected = mac.doFinal()
        if (!MessageDigest.isEqual(tag, expected)) {
            throw SecurityException("CSRX1 HMAC verification failed")
        }

        val cipher = Cipher.getInstance("AES/CTR/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, SecretKeySpec(kEnc, "AES"), IvParameterSpec(iv))
        return String(cipher.doFinal(ct), StandardCharsets.UTF_8)
    }

    private fun getOrCreateDeviceKey(): SecretKey? {
        return try {
            val ks = KeyStore.getInstance("AndroidKeyStore")
            ks.load(null)
            (ks.getKey(KEYSTORE_ALIAS, null) as? SecretKey) ?: run {
                val kg = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
                kg.init(
                    KeyGenParameterSpec.Builder(
                        KEYSTORE_ALIAS,
                        KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
                    )
                        .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                        .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                        .setKeySize(256)
                        .build()
                )
                kg.generateKey()
            }
        } catch (_: Exception) {
            null
        }
    }

    fun saveEncryptedPref(context: Context, key: String, value: String) {
        val prefs = context.getSharedPreferences(PREF_NAME, Context.MODE_PRIVATE)
        val deviceKey = getOrCreateDeviceKey()
        if (deviceKey != null) {
            try {
                val cipher = Cipher.getInstance("AES/GCM/NoPadding")
                cipher.init(Cipher.ENCRYPT_MODE, deviceKey)
                val ct = cipher.doFinal(value.toByteArray(StandardCharsets.UTF_8))
                val packed = b64Encode(cipher.iv) + ":" + b64Encode(ct)
                prefs.edit().putString(key, "GCM1:$packed").apply()
                return
            } catch (_: Exception) {
            }
        }
        prefs.edit().putString(key, value).apply()
    }

    fun loadEncryptedPref(context: Context, key: String): String? {
        val prefs = context.getSharedPreferences(PREF_NAME, Context.MODE_PRIVATE)
        val raw = prefs.getString(key, null) ?: return null
        if (!raw.startsWith("GCM1:")) return raw
        val deviceKey = getOrCreateDeviceKey() ?: return null
        return try {
            val parts = raw.substring(5).split(":")
            if (parts.size != 2) return null
            val iv = b64Decode(parts[0])
            val ct = b64Decode(parts[1])
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.DECRYPT_MODE, deviceKey, GCMParameterSpec(128, iv))
            String(cipher.doFinal(ct), StandardCharsets.UTF_8)
        } catch (_: Exception) {
            null
        }
    }
}

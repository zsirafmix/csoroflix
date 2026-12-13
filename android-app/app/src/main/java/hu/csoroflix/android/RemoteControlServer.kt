package hu.csoroflix.android

import android.content.Context
import android.net.nsd.NsdManager
import android.net.nsd.NsdServiceInfo
import android.net.wifi.WifiManager
import android.os.Build
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.BufferedWriter
import java.io.InputStreamReader
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.Inet4Address
import java.net.NetworkInterface
import java.net.ServerSocket
import java.net.Socket
import java.net.URI
import java.net.URL
import java.net.URLDecoder
import java.nio.charset.StandardCharsets
import java.security.SecureRandom
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean

/**
 * CSOROFLIX Remote LAN server (for Android TV receivers) and NSD Wi-Fi discovery + HTTP client
 * (for phones), secured with a 6-digit one-time pairing code and random session bearer tokens.
 */
class RemoteControlServer(
    private val context: Context,
    private val onCommand: (JSONObject) -> Unit,
    private val getTvStateJson: () -> String
) {

    data class DiscoveredTv(
        val name: String,
        val host: String,
        val port: Int
    )

    private val running = AtomicBoolean(false)
    private val nsdRegistered = AtomicBoolean(false)
    private val discovering = AtomicBoolean(false)
    private val serverExecutor = Executors.newCachedThreadPool()
    private val clientExecutor = Executors.newSingleThreadExecutor()
    private val secureRand = SecureRandom()

    private var serverSocket: ServerSocket? = null
    private var localPort: Int = 0
    private var currentOtp: String = generateOneTimeCode(secureRand)
    private val activeTokens = ConcurrentHashMap<String, Long>()

    private var nsdManager: NsdManager? = null
    private var registrationListener: NsdManager.RegistrationListener? = null
    private var discoveryListener: NsdManager.DiscoveryListener? = null
    private var multicastLock: WifiManager.MulticastLock? = null
    private val discoveredMap = ConcurrentHashMap<String, DiscoveredTv>()
    private val resolveQueue = Executors.newSingleThreadExecutor()

    fun startHost(): Boolean {
        if (running.get()) return true
        return try {
            val sock = try {
                ServerSocket(DEFAULT_PORT)
            } catch (_: Exception) {
                ServerSocket(0)
            }
            serverSocket = sock
            localPort = sock.localPort
            running.set(true)

            serverExecutor.execute { acceptLoop(sock) }
            registerNsdService(localPort)
            true
        } catch (_: Exception) {
            running.set(false)
            false
        }
    }

    fun stopHost() {
        running.set(false)
        unregisterNsdService()
        try {
            serverSocket?.close()
        } catch (_: Exception) {
        }
        serverSocket = null
        localPort = 0
    }

    fun isHostRunning(): Boolean = running.get()

    fun regenerateOtp(): String {
        currentOtp = generateOneTimeCode(secureRand)
        return currentOtp
    }

    fun getHostInfoJson(): String {
        val ip = findLanIpv4Address().orEmpty()
        val uri = if (ip.isNotBlank() && localPort > 0) {
            "csoroflix://remote?h=$ip&p=$localPort&c=$currentOtp"
        } else {
            ""
        }
        return JSONObject().apply {
            put("enabled", running.get())
            put("host", ip)
            put("port", localPort)
            put("otp", currentOtp)
            put("pairUri", uri)
            put("model", Build.MODEL ?: "Android TV")
        }.toString()
    }

    private fun acceptLoop(sock: ServerSocket) {
        while (running.get() && !sock.isClosed) {
            try {
                val client = sock.accept()
                serverExecutor.execute { handleClientSocket(client) }
            } catch (_: Exception) {
                if (!running.get()) break
            }
        }
    }

    private fun handleClientSocket(socket: Socket) {
        socket.use { sock ->
            try {
                sock.soTimeout = 5000
                val reader = BufferedReader(InputStreamReader(sock.getInputStream(), StandardCharsets.UTF_8))
                val reqLine = reader.readLine() ?: return
                val parts = reqLine.split(" ")
                if (parts.size < 2) return
                val method = parts[0].uppercase()
                val rawPath = parts[1].substringBefore("?")

                val headers = HashMap<String, String>()
                var contentLength = 0
                while (true) {
                    val line = reader.readLine() ?: break
                    if (line.isEmpty()) break
                    val idx = line.indexOf(':')
                    if (idx > 0) {
                        val k = line.substring(0, idx).trim().lowercase()
                        val v = line.substring(idx + 1).trim()
                        headers[k] = v
                        if (k == "content-length") {
                            contentLength = v.toIntOrNull()?.coerceIn(0, 16384) ?: 0
                        }
                    }
                }

                var bodyText = ""
                if (contentLength > 0) {
                    val buf = CharArray(contentLength)
                    var readTotal = 0
                    while (readTotal < contentLength) {
                        val n = reader.read(buf, readTotal, contentLength - readTotal)
                        if (n <= 0) break
                        readTotal += n
                    }
                    bodyText = String(buf, 0, readTotal)
                }

                val (statusCode, jsonResp) = routeRequest(method, rawPath, headers, bodyText)
                val out = BufferedWriter(OutputStreamWriter(sock.getOutputStream(), StandardCharsets.UTF_8))
                val bytes = jsonResp.toByteArray(StandardCharsets.UTF_8)
                val statusLabel = when (statusCode) {
                    204 -> "204 No Content"
                    200 -> "200 OK"
                    401 -> "401 Unauthorized"
                    400 -> "400 Bad Request"
                    else -> "404 Not Found"
                }
                out.write("HTTP/1.1 $statusLabel\r\n")
                out.write("Access-Control-Allow-Origin: *\r\n")
                out.write("Access-Control-Allow-Methods: GET, POST, OPTIONS\r\n")
                out.write("Access-Control-Allow-Headers: Content-Type, X-Csoroflix-Token\r\n")
                out.write("Content-Type: application/json; charset=utf-8\r\n")
                out.write("Content-Length: ${bytes.size}\r\n")
                out.write("Connection: close\r\n\r\n")
                out.flush()
                if (bytes.isNotEmpty()) {
                    sock.getOutputStream().write(bytes)
                    sock.getOutputStream().flush()
                }
            } catch (_: Exception) {
            }
        }
    }

    private fun routeRequest(
        method: String,
        path: String,
        headers: Map<String, String>,
        bodyText: String
    ): Pair<Int, String> {
        if (method == "OPTIONS") {
            return 204 to ""
        }
        if (method == "GET" && path == "/api/ping") {
            return 200 to JSONObject().apply {
                put("ok", true)
                put("app", "CSOROFLIX")
                put("model", Build.MODEL ?: "Android TV")
            }.toString()
        }

        if (method == "POST" && path == "/api/pair") {
            val req = try {
                JSONObject(bodyText)
            } catch (_: Exception) {
                return 400 to """{"ok":false,"error":"invalid_json"}"""
            }
            val code = req.optString("code", "").trim()
            if (code != currentOtp) {
                return 401 to """{"ok":false,"error":"Hibás egyszer használatos kód"}"""
            }
            val tokenBytes = ByteArray(24)
            secureRand.nextBytes(tokenBytes)
            val token = tokenBytes.joinToString("") { "%02x".format(it) }
            activeTokens[token] = System.currentTimeMillis()
            // Rotate one-time code immediately after successful pairing
            currentOtp = generateOneTimeCode(secureRand)

            return 200 to JSONObject().apply {
                put("ok", true)
                put("token", token)
                put("tvName", Build.MODEL ?: "CSOROFLIX TV")
            }.toString()
        }

        val authToken = headers["x-csoroflix-token"].orEmpty().trim()
        if (authToken.isBlank() || !activeTokens.containsKey(authToken)) {
            return 401 to """{"ok":false,"error":"Nincs párosítva"}"""
        }

        if (method == "GET" && path == "/api/state") {
            return 200 to getTvStateJson()
        }

        if (method == "POST" && path == "/api/command") {
            val cmd = try {
                JSONObject(bodyText)
            } catch (_: Exception) {
                return 400 to """{"ok":false,"error":"invalid_command"}"""
            }
            onCommand(cmd)
            return 200 to JSONObject().apply {
                put("ok", true)
                put("state", runCatching { JSONObject(getTvStateJson()) }.getOrNull() ?: JSONObject())
            }.toString()
        }

        return 404 to """{"ok":false,"error":"not_found"}"""
    }

    private fun registerNsdService(port: Int) {
        try {
            val mgr = context.getSystemService(Context.NSD_SERVICE) as? NsdManager ?: return
            nsdManager = mgr
            unregisterNsdService()
            val info = NsdServiceInfo().apply {
                serviceName = "CSOROFLIX-${(Build.MODEL ?: "TV").replace(" ", "_")}"
                serviceType = SERVICE_TYPE
                setPort(port)
            }
            val listener = object : NsdManager.RegistrationListener {
                override fun onServiceRegistered(serviceInfo: NsdServiceInfo) {
                    nsdRegistered.set(true)
                }

                override fun onRegistrationFailed(serviceInfo: NsdServiceInfo, errorCode: Int) {
                    nsdRegistered.set(false)
                }

                override fun onServiceUnregistered(serviceInfo: NsdServiceInfo) {
                    nsdRegistered.set(false)
                }

                override fun onUnregistrationFailed(serviceInfo: NsdServiceInfo, errorCode: Int) {}
            }
            registrationListener = listener
            mgr.registerService(info, NsdManager.PROTOCOL_DNS_SD, listener)
        } catch (_: Exception) {
        }
    }

    private fun unregisterNsdService() {
        try {
            val reg = registrationListener
            if (nsdRegistered.getAndSet(false) && reg != null) {
                nsdManager?.unregisterService(reg)
            }
        } catch (_: Exception) {
        }
        registrationListener = null
    }

    fun startDiscovery(onListChanged: (String) -> Unit) {
        stopDiscovery()
        discoveredMap.clear()
        val mgr = context.getSystemService(Context.NSD_SERVICE) as? NsdManager ?: return
        nsdManager = mgr
        try {
            val wifi = context.applicationContext.getSystemService(Context.WIFI_SERVICE) as? WifiManager
            multicastLock = wifi?.createMulticastLock("csoroflix_remote_mdns")?.apply {
                setReferenceCounted(false)
                acquire()
            }
        } catch (_: Exception) {
        }

        val listener = object : NsdManager.DiscoveryListener {
            override fun onDiscoveryStarted(regType: String) {
                discovering.set(true)
            }

            override fun onServiceFound(service: NsdServiceInfo) {
                if (!service.serviceType.contains("csoroflix-remote")) return
                resolveQueue.execute {
                    try {
                        @Suppress("DEPRECATION")
                        mgr.resolveService(service, object : NsdManager.ResolveListener {
                            override fun onResolveFailed(serviceInfo: NsdServiceInfo, errorCode: Int) {}

                            override fun onServiceResolved(resolved: NsdServiceInfo) {
                                @Suppress("DEPRECATION")
                                val hostAddr = resolved.host?.hostAddress.orEmpty()
                                if (hostAddr.isNotBlank() && resolved.port > 0) {
                                    val key = "$hostAddr:${resolved.port}"
                                    discoveredMap[key] = DiscoveredTv(
                                        name = resolved.serviceName.removePrefix("CSOROFLIX-").replace("_", " "),
                                        host = hostAddr,
                                        port = resolved.port
                                    )
                                    onListChanged(getDiscoveredTvsJson())
                                }
                            }
                        })
                    } catch (_: Exception) {
                    }
                }
            }

            override fun onServiceLost(service: NsdServiceInfo) {}
            override fun onDiscoveryStopped(serviceType: String) {
                discovering.set(false)
            }

            override fun onStartDiscoveryFailed(serviceType: String, errorCode: Int) {
                discovering.set(false)
            }

            override fun onStopDiscoveryFailed(serviceType: String, errorCode: Int) {
                discovering.set(false)
            }
        }
        discoveryListener = listener
        try {
            mgr.discoverServices(SERVICE_TYPE, NsdManager.PROTOCOL_DNS_SD, listener)
        } catch (_: Exception) {
        }
    }

    fun stopDiscovery() {
        val lst = discoveryListener
        discoveryListener = null
        if (discovering.getAndSet(false) && lst != null) {
            try {
                nsdManager?.stopServiceDiscovery(lst)
            } catch (_: Exception) {
            }
        }
        try {
            if (multicastLock?.isHeld == true) multicastLock?.release()
        } catch (_: Exception) {
        }
        multicastLock = null
    }

    fun getDiscoveredTvsJson(): String {
        val arr = JSONArray()
        for (tv in discoveredMap.values) {
            arr.put(JSONObject().apply {
                put("name", tv.name)
                put("host", tv.host)
                put("port", tv.port)
            })
        }
        return arr.toString()
    }

    fun pairWithRemoteTvAsync(host: String, port: Int, code: String, callback: (String) -> Unit) {
        clientExecutor.execute {
            val body = JSONObject().apply {
                put("code", code.trim())
                put("device", Build.MODEL ?: "CSOROFLIX Telefon")
            }.toString()
            val resp = postLocalJson("http://$host:$port/api/pair", body, token = null)
            callback(resp)
        }
    }

    fun sendRemoteCommandAsync(host: String, port: Int, token: String, cmdJson: String, callback: (String) -> Unit) {
        clientExecutor.execute {
            val resp = postLocalJson("http://$host:$port/api/command", cmdJson, token = token)
            callback(resp)
        }
    }

    private fun postLocalJson(urlStr: String, body: String, token: String?): String {
        var conn: HttpURLConnection? = null
        return try {
            conn = (URL(urlStr).openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = 4000
                readTimeout = 4500
                doOutput = true
                setRequestProperty("Content-Type", "application/json; charset=utf-8")
                if (!token.isNullOrBlank()) {
                    setRequestProperty("X-Csoroflix-Token", token)
                }
            }
            conn.outputStream.use { it.write(body.toByteArray(StandardCharsets.UTF_8)) }
            val code = conn.responseCode
            val stream = if (code in 200..299) conn.inputStream else conn.errorStream
            stream?.bufferedReader(StandardCharsets.UTF_8)?.use { it.readText() }
                ?: """{"ok":false,"error":"HTTP $code"}"""
        } catch (e: Exception) {
            JSONObject().apply {
                put("ok", false)
                put("error", e.localizedMessage ?: "Nem sikerült csatlakozni a TV-hez")
            }.toString()
        } finally {
            conn?.disconnect()
        }
    }

    fun findLanIpv4Address(): String? {
        return try {
            val ifaces = NetworkInterface.getNetworkInterfaces() ?: return null
            var fallback: String? = null
            for (iface in ifaces) {
                if (!iface.isUp || iface.isLoopback) continue
                for (addr in iface.inetAddresses) {
                    if (addr is Inet4Address && !addr.isLoopbackAddress) {
                        val ip = addr.hostAddress ?: continue
                        if (ip.startsWith("192.168.") || ip.startsWith("10.")) return ip
                        fallback = ip
                    }
                }
            }
            fallback
        } catch (_: Exception) {
            null
        }
    }

    fun shutdown() {
        stopDiscovery()
        stopHost()
    }

    companion object {
        const val DEFAULT_PORT = 18457
        const val SERVICE_TYPE = "_csoroflix-remote._tcp."

        fun generateOneTimeCode(rand: SecureRandom = SecureRandom()): String {
            return (100000 + rand.nextInt(900000)).toString()
        }

        fun parsePairingUri(rawUri: String?): Triple<String, Int, String>? {
            if (rawUri.isNullOrBlank()) return null
            val uri = try {
                URI(rawUri.trim())
            } catch (_: Exception) {
                return null
            }
            val rawQuery = uri.rawQuery ?: return null
            val params = HashMap<String, String>()
            for (pair in rawQuery.split("&")) {
                val idx = pair.indexOf('=')
                if (idx <= 0) continue
                val k = URLDecoder.decode(pair.substring(0, idx), "UTF-8")
                val v = URLDecoder.decode(pair.substring(idx + 1), "UTF-8")
                params[k] = v
            }
            val host = params["h"] ?: params["host"] ?: return null
            val port = (params["p"] ?: params["port"])?.toIntOrNull() ?: return null
            val code = params["c"] ?: params["code"] ?: ""
            if (host.isBlank() || port !in 1..65535) return null
            return Triple(host.trim(), port, code.trim())
        }
    }
}

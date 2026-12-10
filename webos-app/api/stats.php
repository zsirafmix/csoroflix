<?php
declare(strict_types=1);

/**
 * CSOROFLIX Anonymous Usage & User Analytics Endpoint (Zero-dependency PHP 7.4+)
 * Collects anonymous device/client session counts, platform shares, play/search counters,
 * and reads live remote-relay room counts without storing PII or IP addresses.
 */

header('Content-Type: application/json; charset=utf-8');
header('Access-Control-Allow-Origin: *');
header('Access-Control-Allow-Methods: GET, POST, OPTIONS');
header('Access-Control-Allow-Headers: Content-Type');
header('Cache-Control: no-cache, must-revalidate');

if (($_SERVER['REQUEST_METHOD'] ?? 'GET') === 'OPTIONS') {
    http_response_code(204);
    exit;
}

$now = time();
$today = gmdate('Y-m-d', $now);

function resolveStorePath(): string {
    $primary = __DIR__ . '/.csoroflix_stats.json';
    if (is_file($primary) && is_writable($primary)) {
        return $primary;
    }
    if (!is_file($primary) && is_writable(__DIR__)) {
        return $primary;
    }
    return rtrim(sys_get_temp_dir(), '/\\') . '/csoroflix_stats.json';
}

function defaultStats(): array {
    return [
        'total_sessions' => 0,
        'total_plays' => 0,
        'total_searches' => 0,
        'clients' => [],
        'ips' => [],
        'platforms' => [],
        'versions' => [],
        'screens' => [],
        'daily' => [],
        'top_movies' => [],
        'top_searches' => [],
    ];
}

function getClientIp(): string {
    $candidates = [];
    if (!empty($_SERVER['HTTP_CF_CONNECTING_IP'])) {
        $candidates[] = (string)$_SERVER['HTTP_CF_CONNECTING_IP'];
    }
    if (!empty($_SERVER['HTTP_X_REAL_IP'])) {
        $candidates[] = (string)$_SERVER['HTTP_X_REAL_IP'];
    }
    if (!empty($_SERVER['HTTP_X_FORWARDED_FOR'])) {
        foreach (explode(',', (string)$_SERVER['HTTP_X_FORWARDED_FOR']) as $part) {
            $candidates[] = trim($part);
        }
    }
    if (!empty($_SERVER['REMOTE_ADDR'])) {
        $candidates[] = (string)$_SERVER['REMOTE_ADDR'];
    }
    foreach ($candidates as $cand) {
        if ($cand !== '' && filter_var($cand, FILTER_VALIDATE_IP)) {
            return $cand;
        }
    }
    return '0.0.0.0';
}

function ipSubnetInfo(string $ip): array {
    if (filter_var($ip, FILTER_VALIDATE_IP, FILTER_FLAG_IPV6)) {
        $packed = @inet_pton($ip);
        $hex = $packed !== false ? bin2hex($packed) : '';
        $groups = [];
        for ($i = 0; $i < 4; $i++) {
            $groups[] = substr($hex, $i * 4, 4) ?: '0';
        }
        return ['version' => 'IPv6', 'subnet' => implode(':', $groups) . '::/64'];
    }
    $parts = explode('.', $ip);
    if (count($parts) === 4) {
        return ['version' => 'IPv4', 'subnet' => $parts[0] . '.' . $parts[1] . '.' . $parts[2] . '.0/24'];
    }
    return ['version' => 'IPv4', 'subnet' => $ip];
}

function respond(array $data, int $code = 200): void {
    http_response_code($code);
    echo json_encode($data, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

function sanitizeLabel(string $s, int $maxLen = 64): string {
    $clean = trim(preg_replace('/[\x00-\x1F\x7F]+/u', ' ', $s) ?? '');
    if (function_exists('mb_substr')) {
        return mb_substr($clean, 0, $maxLen, 'UTF-8');
    }
    return substr($clean, 0, $maxLen);
}

function isPublicRoutableIp(string $ip): bool {
    return filter_var($ip, FILTER_VALIDATE_IP, FILTER_FLAG_NO_PRIV_RANGE | FILTER_FLAG_NO_RES_RANGE) !== false;
}

function parseUserAgentDetails(string $ua): array {
    $os = 'Ismeretlen';
    $browser = 'Ismeretlen';
    $model = '';

    if (stripos($ua, 'Android') !== false) {
        if (stripos($ua, 'Android TV') !== false || stripos($ua, 'BRAVIA') !== false || stripos($ua, 'MiBOX') !== false || stripos($ua, 'SHIELD') !== false || stripos($ua, 'AFT') !== false) {
            $os = 'Android TV';
        } elseif (preg_match('/Android\s+([0-9._]+)/i', $ua, $m)) {
            $os = 'Android ' . $m[1];
        } else {
            $os = 'Android';
        }
        if (preg_match('/Android[^;)]*;\s*(?:[^;)]*;\s*)?([^;)]+?)\s*(?:Build\/|\))/i', $ua, $mm)) {
            $candModel = sanitizeLabel($mm[1], 40);
            if ($candModel !== '' && stripos($candModel, 'wv') === false && strtoupper($candModel) !== 'K') {
                $model = $candModel;
            }
        }
    } elseif (stripos($ua, 'Web0S') !== false || stripos($ua, 'webOS') !== false) {
        $os = 'LG webOS';
    } elseif (stripos($ua, 'Tizen') !== false) {
        $os = 'Samsung Tizen';
    } elseif (stripos($ua, 'iPhone') !== false) {
        $os = 'iOS';
        $model = 'iPhone';
    } elseif (stripos($ua, 'iPad') !== false) {
        $os = 'iPadOS';
        $model = 'iPad';
    } elseif (stripos($ua, 'Windows NT 10.0') !== false) {
        $os = 'Windows 10/11';
    } elseif (stripos($ua, 'Windows') !== false) {
        $os = 'Windows';
    } elseif (stripos($ua, 'Mac OS X') !== false) {
        $os = 'macOS';
    } elseif (stripos($ua, 'CrOS') !== false) {
        $os = 'ChromeOS';
    } elseif (stripos($ua, 'Linux') !== false) {
        $os = 'Linux';
    }

    if (stripos($ua, 'CsoroflixAndroid') !== false || stripos($ua, '; wv)') !== false) {
        $browser = 'Android WebView';
    } elseif (preg_match('/Edg(?:A|iOS)?\/([0-9.]+)/i', $ua, $m)) {
        $browser = 'Edge ' . explode('.', $m[1])[0];
    } elseif (preg_match('/OPR\/([0-9.]+)/i', $ua, $m)) {
        $browser = 'Opera ' . explode('.', $m[1])[0];
    } elseif (preg_match('/Firefox\/([0-9.]+)/i', $ua, $m)) {
        $browser = 'Firefox ' . explode('.', $m[1])[0];
    } elseif (preg_match('/SamsungBrowser\/([0-9.]+)/i', $ua, $m)) {
        $browser = 'Samsung Browser ' . explode('.', $m[1])[0];
    } elseif (preg_match('/Chrome\/([0-9.]+)/i', $ua, $m)) {
        $browser = 'Chrome ' . explode('.', $m[1])[0];
    } elseif (preg_match('/Version\/([0-9.]+).*Safari/i', $ua, $m)) {
        $browser = 'Safari ' . explode('.', $m[1])[0];
    } elseif (stripos($ua, 'Safari') !== false) {
        $browser = 'Safari';
    }

    return [
        'os' => $os,
        'browser' => $browser,
        'device_model' => $model,
    ];
}

function parseAcceptLanguageHeader(): string {
    $raw = (string)($_SERVER['HTTP_ACCEPT_LANGUAGE'] ?? '');
    if ($raw === '') {
        return '';
    }
    $first = explode(',', $raw)[0] ?? '';
    $first = explode(';', $first)[0] ?? '';
    return sanitizeLabel(trim($first), 16);
}

function lookupGeoIp(string $ip, int $now): ?array {
    if (!isPublicRoutableIp($ip)) {
        return [
            'country' => 'Helyi hálózat',
            'country_code' => 'LAN',
            'region' => '',
            'city' => 'Privát IP',
            'zip' => '',
            'lat' => null,
            'lon' => null,
            'timezone' => '',
            'isp' => 'Helyi / LAN',
            'org' => '',
            'as' => '',
            'mobile' => false,
            'proxy' => false,
            'hosting' => false,
            'fetched_at' => $now,
        ];
    }

    $url = 'http://ip-api.com/json/' . rawurlencode($ip)
        . '?fields=status,country,countryCode,regionName,city,zip,lat,lon,timezone,isp,org,as,mobile,proxy,hosting&lang=hu';
    $rawJson = '';

    if (function_exists('curl_init')) {
        $ch = @curl_init($url);
        if ($ch) {
            @curl_setopt_array($ch, [
                CURLOPT_RETURNTRANSFER => true,
                CURLOPT_CONNECTTIMEOUT_MS => 1200,
                CURLOPT_TIMEOUT_MS => 1600,
                CURLOPT_FOLLOWLOCATION => false,
                CURLOPT_USERAGENT => 'CSOROFLIX-Stats/1.0',
            ]);
            $res = @curl_exec($ch);
            if (is_string($res)) {
                $rawJson = $res;
            }
            @curl_close($ch);
        }
    }
    if ($rawJson === '' && ini_get('allow_url_fopen')) {
        $ctx = stream_context_create([
            'http' => [
                'method' => 'GET',
                'timeout' => 1.5,
                'ignore_errors' => true,
                'header' => "User-Agent: CSOROFLIX-Stats/1.0\r\n",
            ],
        ]);
        $res = @file_get_contents($url, false, $ctx);
        if (is_string($res)) {
            $rawJson = $res;
        }
    }

    $geo = json_decode($rawJson ?: '{}', true);
    if (!is_array($geo) || ($geo['status'] ?? '') !== 'success') {
        $cfCountry = sanitizeLabel((string)($_SERVER['HTTP_CF_IPCOUNTRY'] ?? ''), 8);
        if ($cfCountry !== '' && $cfCountry !== 'XX') {
            return [
                'country' => $cfCountry,
                'country_code' => $cfCountry,
                'region' => '',
                'city' => '',
                'zip' => '',
                'lat' => null,
                'lon' => null,
                'timezone' => '',
                'isp' => '',
                'org' => '',
                'as' => '',
                'mobile' => false,
                'proxy' => false,
                'hosting' => false,
                'fetched_at' => $now,
            ];
        }
        return null;
    }

    return [
        'country' => sanitizeLabel((string)($geo['country'] ?? ''), 48),
        'country_code' => sanitizeLabel((string)($geo['countryCode'] ?? ''), 8),
        'region' => sanitizeLabel((string)($geo['regionName'] ?? ''), 48),
        'city' => sanitizeLabel((string)($geo['city'] ?? ''), 48),
        'zip' => sanitizeLabel((string)($geo['zip'] ?? ''), 16),
        'lat' => isset($geo['lat']) && is_numeric($geo['lat']) ? round((float)$geo['lat'], 4) : null,
        'lon' => isset($geo['lon']) && is_numeric($geo['lon']) ? round((float)$geo['lon'], 4) : null,
        'timezone' => sanitizeLabel((string)($geo['timezone'] ?? ''), 40),
        'isp' => sanitizeLabel((string)($geo['isp'] ?? ''), 64),
        'org' => sanitizeLabel((string)($geo['org'] ?? ''), 64),
        'as' => sanitizeLabel((string)($geo['as'] ?? ''), 64),
        'mobile' => !empty($geo['mobile']),
        'proxy' => !empty($geo['proxy']),
        'hosting' => !empty($geo['hosting']),
        'fetched_at' => $now,
    ];
}

function appendUniqueRecent(array $list, string $val, int $max = 5): array {
    if ($val === '') {
        return $list;
    }
    $out = [$val];
    foreach ($list as $item) {
        $s = (string)$item;
        if ($s !== '' && $s !== $val) {
            $out[] = $s;
        }
        if (count($out) >= $max) {
            break;
        }
    }
    return $out;
}

$storePath = resolveStorePath();
$fh = @fopen($storePath, 'c+');
if (!$fh) {
    respond(['ok' => false, 'error' => 'Analytics storage unavailable'], 500);
}

flock($fh, LOCK_EX);
$raw = stream_get_contents($fh);
$data = json_decode($raw ?: '{}', true);
if (!is_array($data)) {
    $data = defaultStats();
} else {
    $data = array_merge(defaultStats(), $data);
}

$action = (string)($_GET['action'] ?? 'summary');

if ($action === 'track') {
    $bodyRaw = file_get_contents('php://input');
    $input = json_decode($bodyRaw ?: '{}', true);
    if (!is_array($input)) {
        $input = [];
    }

    $cid = preg_replace('/[^a-zA-Z0-9_-]/', '', (string)($input['clientId'] ?? 'anon'));
    if ($cid === '') {
        $cid = 'anon_' . substr(md5((string)$now), 0, 10);
    }
    $cid = substr($cid, 0, 48);

    $evType = sanitizeLabel((string)($input['type'] ?? 'heartbeat'), 24);
    $platform = sanitizeLabel((string)($input['platform'] ?? 'Web'), 32);
    $version = sanitizeLabel((string)($input['version'] ?? 'ismeretlen'), 20);
    $screen = sanitizeLabel((string)($input['screen'] ?? ''), 24);
    $clientIp = getClientIp();
    $netInfo = ipSubnetInfo($clientIp);
    $uaInfo = parseUserAgentDetails((string)($_SERVER['HTTP_USER_AGENT'] ?? ''));
    $acceptLang = parseAcceptLanguageHeader();

    if (!isset($data['clients'][$cid]) || !is_array($data['clients'][$cid])) {
        $data['clients'][$cid] = [
            'first_seen' => $now,
            'last_seen' => $now,
            'sessions' => 0,
            'plays' => 0,
            'platform' => $platform,
            'version' => $version,
            'last_ip' => $clientIp,
        ];
    }
    $client =& $data['clients'][$cid];
    $client['last_seen'] = $now;
    $client['platform'] = $platform;
    $client['version'] = $version;
    $client['last_ip'] = $clientIp;
    if ($screen !== '') {
        $client['screen'] = $screen;
    }

    if (!isset($data['ips'][$clientIp]) || !is_array($data['ips'][$clientIp])) {
        $data['ips'][$clientIp] = [
            'first_seen' => $now,
            'last_seen' => $now,
            'subnet' => $netInfo['subnet'],
            'ip_version' => $netInfo['version'],
            'sessions' => 0,
            'plays' => 0,
            'searches' => 0,
            'platform' => $platform,
            'version' => $version,
            'screen' => $screen,
            'os' => $uaInfo['os'],
            'browser' => $uaInfo['browser'],
            'device_model' => $uaInfo['device_model'],
            'accept_lang' => $acceptLang,
            'recent_movies' => [],
            'recent_searches' => [],
            'clients' => [],
        ];
    }
    $ipRec =& $data['ips'][$clientIp];
    $ipRec['last_seen'] = $now;
    $ipRec['subnet'] = $netInfo['subnet'];
    $ipRec['ip_version'] = $netInfo['version'];
    $ipRec['platform'] = $platform;
    $ipRec['version'] = $version;
    if ($screen !== '') {
        $ipRec['screen'] = $screen;
    }
    if ($uaInfo['os'] !== 'Ismeretlen' || empty($ipRec['os'])) {
        $ipRec['os'] = $uaInfo['os'];
    }
    if ($uaInfo['browser'] !== 'Ismeretlen' || empty($ipRec['browser'])) {
        $ipRec['browser'] = $uaInfo['browser'];
    }
    if ($uaInfo['device_model'] !== '') {
        $ipRec['device_model'] = $uaInfo['device_model'];
    }
    if ($acceptLang !== '') {
        $ipRec['accept_lang'] = $acceptLang;
    }
    if (!is_array($ipRec['clients'] ?? null)) {
        $ipRec['clients'] = [];
    }
    $ipRec['clients'][$cid] = true;

    $geoAge = $now - (int)($ipRec['geo']['fetched_at'] ?? 0);
    if (($evType === 'session' || empty($ipRec['geo'])) && (empty($ipRec['geo']) || $geoAge > 7 * 86400)) {
        $geoRes = lookupGeoIp($clientIp, $now);
        if (is_array($geoRes)) {
            $ipRec['geo'] = $geoRes;
        }
    }

    if (!isset($data['daily'][$today]) || !is_array($data['daily'][$today])) {
        $data['daily'][$today] = ['clients' => [], 'sessions' => 0, 'plays' => 0, 'searches' => 0];
    }
    $data['daily'][$today]['clients'][$cid] = true;

    if ($evType === 'session') {
        $data['total_sessions'] = (int)$data['total_sessions'] + 1;
        $client['sessions'] = (int)($client['sessions'] ?? 0) + 1;
        $ipRec['sessions'] = (int)($ipRec['sessions'] ?? 0) + 1;
        $data['daily'][$today]['sessions'] = (int)$data['daily'][$today]['sessions'] + 1;
        $data['platforms'][$platform] = (int)($data['platforms'][$platform] ?? 0) + 1;
        $data['versions'][$version] = (int)($data['versions'][$version] ?? 0) + 1;
        if ($screen !== '') {
            $data['screens'][$screen] = (int)($data['screens'][$screen] ?? 0) + 1;
        }
    } elseif ($evType === 'play') {
        $data['total_plays'] = (int)$data['total_plays'] + 1;
        $client['plays'] = (int)($client['plays'] ?? 0) + 1;
        $ipRec['plays'] = (int)($ipRec['plays'] ?? 0) + 1;
        $data['daily'][$today]['plays'] = (int)$data['daily'][$today]['plays'] + 1;
        $mid = sanitizeLabel((string)($input['movieId'] ?? ''), 96);
        $mtitle = sanitizeLabel((string)($input['movieTitle'] ?? ''), 96);
        if ($mid !== '' && $mtitle !== '') {
            if (!isset($data['top_movies'][$mid])) {
                $data['top_movies'][$mid] = ['id' => $mid, 'title' => $mtitle, 'plays' => 0, 'last_played' => $now];
            }
            $data['top_movies'][$mid]['title'] = $mtitle;
            $data['top_movies'][$mid]['plays'] = (int)$data['top_movies'][$mid]['plays'] + 1;
            $data['top_movies'][$mid]['last_played'] = $now;
            $ipRec['recent_movies'] = appendUniqueRecent(is_array($ipRec['recent_movies'] ?? null) ? $ipRec['recent_movies'] : [], $mtitle, 5);
        }
    } elseif ($evType === 'search') {
        $q = sanitizeLabel((string)($input['query'] ?? ''), 48);
        if ($q !== '' && $q !== '19019') {
            $qKey = function_exists('mb_strtolower') ? mb_strtolower($q, 'UTF-8') : strtolower($q);
            $data['total_searches'] = (int)$data['total_searches'] + 1;
            $ipRec['searches'] = (int)($ipRec['searches'] ?? 0) + 1;
            $data['daily'][$today]['searches'] = (int)$data['daily'][$today]['searches'] + 1;
            $data['top_searches'][$qKey] = (int)($data['top_searches'][$qKey] ?? 0) + 1;
            $ipRec['recent_searches'] = appendUniqueRecent(is_array($ipRec['recent_searches'] ?? null) ? $ipRec['recent_searches'] : [], $q, 5);
        }
    }

    if (count($data['ips']) > 2500) {
        uasort($data['ips'], static function ($a, $b) {
            return ($b['last_seen'] ?? 0) <=> ($a['last_seen'] ?? 0);
        });
        $data['ips'] = array_slice($data['ips'], 0, 2000, true);
    }

    // Prune daily entries older than 30 days & cap maps cleanly
    $cutoffDay = gmdate('Y-m-d', $now - 30 * 86400);
    foreach (array_keys($data['daily']) as $dayKey) {
        if ($dayKey < $cutoffDay) {
            unset($data['daily'][$dayKey]);
        }
    }
    if (count($data['top_searches']) > 120) {
        arsort($data['top_searches']);
        $data['top_searches'] = array_slice($data['top_searches'], 0, 80, true);
    }
    if (count($data['top_movies']) > 150) {
        uasort($data['top_movies'], static function ($a, $b) {
            return ($b['plays'] ?? 0) <=> ($a['plays'] ?? 0);
        });
        $data['top_movies'] = array_slice($data['top_movies'], 0, 100, true);
    }
    if (count($data['clients']) > 5000) {
        uasort($data['clients'], static function ($a, $b) {
            return ($b['last_seen'] ?? 0) <=> ($a['last_seen'] ?? 0);
        });
        $data['clients'] = array_slice($data['clients'], 0, 4000, true);
    }

    ftruncate($fh, 0);
    rewind($fh);
    fwrite($fh, json_encode($data, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES));
    @chmod($storePath, 0600);
    flock($fh, LOCK_UN);
    fclose($fh);
    respond(['ok' => true, 'tracked' => $evType, 'ts' => $now]);
}

// Summary calculation
$onlineNow = 0;
$active24h = 0;
$active7d = 0;
$active30d = 0;
$clientPlatforms = [];
$clientVersions = [];

foreach ($data['clients'] as $c) {
    if (!is_array($c)) {
        continue;
    }
    $ls = (int)($c['last_seen'] ?? 0);
    $diff = $now - $ls;
    if ($diff <= 300) {
        $onlineNow++;
    }
    if ($diff <= 86400) {
        $active24h++;
    }
    if ($diff <= 7 * 86400) {
        $active7d++;
    }
    if ($diff <= 30 * 86400) {
        $active30d++;
    }
    $plat = (string)($c['platform'] ?? 'Web');
    $clientPlatforms[$plat] = (int)($clientPlatforms[$plat] ?? 0) + 1;
    $ver = (string)($c['version'] ?? 'ismeretlen');
    $clientVersions[$ver] = (int)($clientVersions[$ver] ?? 0) + 1;
}

arsort($clientPlatforms);
arsort($clientVersions);

$topMovies = array_values($data['top_movies']);
usort($topMovies, static function ($a, $b) {
    return ($b['plays'] ?? 0) <=> ($a['plays'] ?? 0);
});
$topMovies = array_slice($topMovies, 0, 12);

$topSearchesMap = $data['top_searches'];
arsort($topSearchesMap);
$topSearches = [];
foreach (array_slice($topSearchesMap, 0, 12, true) as $qStr => $qCnt) {
    $topSearches[] = ['query' => (string)$qStr, 'count' => (int)$qCnt];
}

$dailySeries = [];
for ($i = 13; $i >= 0; $i--) {
    $dKey = gmdate('Y-m-d', $now - $i * 86400);
    $dRow = $data['daily'][$dKey] ?? null;
    $dailySeries[] = [
        'date' => $dKey,
        'unique_users' => is_array($dRow['clients'] ?? null) ? count($dRow['clients']) : 0,
        'sessions' => (int)($dRow['sessions'] ?? 0),
        'plays' => (int)($dRow['plays'] ?? 0),
        'searches' => (int)($dRow['searches'] ?? 0),
    ];
}

$activeIps24h = 0;
$activeIps5m = 0;
$ipv4Count = 0;
$ipv6Count = 0;
$mobileIps = 0;
$proxyIps = 0;
$hostingIps = 0;
$countriesMap = [];
$citiesMap = [];
$ispsMap = [];
$osMap = [];
$browsersMap = [];
$subnetMap = [];
$ipRows = [];
$geoBackfillCount = 0;
$geoDirty = false;

foreach ($data['ips'] as $ipAddr => &$ipInfo) {
    if (!is_array($ipInfo)) {
        continue;
    }
    if (empty($ipInfo['geo']) && $geoBackfillCount < 3 && isPublicRoutableIp((string)$ipAddr)) {
        $geoBackfillCount++;
        $geoRes = lookupGeoIp((string)$ipAddr, $now);
        if (is_array($geoRes)) {
            $ipInfo['geo'] = $geoRes;
            $geoDirty = true;
        }
    }
    $ls = (int)($ipInfo['last_seen'] ?? 0);
    $fs = (int)($ipInfo['first_seen'] ?? $ls);
    $diff = $now - $ls;
    if ($diff <= 300) {
        $activeIps5m++;
    }
    if ($diff <= 86400) {
        $activeIps24h++;
    }
    $ipVer = (string)($ipInfo['ip_version'] ?? (strpos((string)$ipAddr, ':') !== false ? 'IPv6' : 'IPv4'));
    if ($ipVer === 'IPv6') {
        $ipv6Count++;
    } else {
        $ipv4Count++;
    }
    $snet = (string)($ipInfo['subnet'] ?? ipSubnetInfo((string)$ipAddr)['subnet']);
    if (!isset($subnetMap[$snet])) {
        $subnetMap[$snet] = ['subnet' => $snet, 'unique_ips' => 0, 'hits' => 0];
    }
    $subnetMap[$snet]['unique_ips']++;
    $hits = (int)($ipInfo['sessions'] ?? 0) + (int)($ipInfo['plays'] ?? 0) + (int)($ipInfo['searches'] ?? 0);
    $subnetMap[$snet]['hits'] += max(1, $hits);

    $geo = is_array($ipInfo['geo'] ?? null) ? $ipInfo['geo'] : [];
    $country = (string)($geo['country'] ?? '');
    $countryCode = (string)($geo['country_code'] ?? '');
    $region = (string)($geo['region'] ?? '');
    $city = (string)($geo['city'] ?? '');
    $isp = (string)($geo['isp'] ?? '');
    $isMob = !empty($geo['mobile']);
    $isProxy = !empty($geo['proxy']);
    $isHosting = !empty($geo['hosting']);
    if ($isMob) {
        $mobileIps++;
    }
    if ($isProxy) {
        $proxyIps++;
    }
    if ($isHosting) {
        $hostingIps++;
    }
    if ($country !== '') {
        $countriesMap[$country] = (int)($countriesMap[$country] ?? 0) + 1;
    }
    if ($city !== '') {
        $cityLbl = $countryCode !== '' ? ($city . ' (' . $countryCode . ')') : $city;
        $citiesMap[$cityLbl] = (int)($citiesMap[$cityLbl] ?? 0) + 1;
    }
    if ($isp !== '') {
        $ispsMap[$isp] = (int)($ispsMap[$isp] ?? 0) + 1;
    }
    $osVal = (string)($ipInfo['os'] ?? '');
    if ($osVal !== '' && $osVal !== 'Ismeretlen') {
        $osMap[$osVal] = (int)($osMap[$osVal] ?? 0) + 1;
    }
    $brVal = (string)($ipInfo['browser'] ?? '');
    if ($brVal !== '' && $brVal !== 'Ismeretlen') {
        $browsersMap[$brVal] = (int)($browsersMap[$brVal] ?? 0) + 1;
    }

    $ipRows[] = [
        'ip' => (string)$ipAddr,
        'subnet' => $snet,
        'ip_version' => $ipVer,
        'sessions' => (int)($ipInfo['sessions'] ?? 0),
        'plays' => (int)($ipInfo['plays'] ?? 0),
        'searches' => (int)($ipInfo['searches'] ?? 0),
        'unique_devices' => is_array($ipInfo['clients'] ?? null) ? count($ipInfo['clients']) : 1,
        'platform' => (string)($ipInfo['platform'] ?? 'Web'),
        'version' => (string)($ipInfo['version'] ?? '1.0.18'),
        'screen' => (string)($ipInfo['screen'] ?? ''),
        'os' => $osVal,
        'browser' => $brVal,
        'device_model' => (string)($ipInfo['device_model'] ?? ''),
        'accept_lang' => (string)($ipInfo['accept_lang'] ?? ''),
        'country' => $country,
        'country_code' => $countryCode,
        'region' => $region,
        'city' => $city,
        'zip' => (string)($geo['zip'] ?? ''),
        'lat' => $geo['lat'] ?? null,
        'lon' => $geo['lon'] ?? null,
        'timezone' => (string)($geo['timezone'] ?? ''),
        'isp' => $isp,
        'org' => (string)($geo['org'] ?? ''),
        'as' => (string)($geo['as'] ?? ''),
        'mobile' => $isMob,
        'proxy' => $isProxy,
        'hosting' => $isHosting,
        'recent_movies' => array_values(is_array($ipInfo['recent_movies'] ?? null) ? $ipInfo['recent_movies'] : []),
        'recent_searches' => array_values(is_array($ipInfo['recent_searches'] ?? null) ? $ipInfo['recent_searches'] : []),
        'first_seen' => $fs,
        'first_seen_iso' => gmdate('Y-m-d\TH:i:s\Z', $fs),
        'last_seen' => $ls,
        'last_seen_iso' => gmdate('Y-m-d\TH:i:s\Z', $ls),
        '_score' => $hits * 1000 + $ls,
    ];
}
unset($ipInfo);

if ($geoDirty) {
    ftruncate($fh, 0);
    rewind($fh);
    fwrite($fh, json_encode($data, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES));
}

arsort($countriesMap);
arsort($citiesMap);
arsort($ispsMap);
arsort($osMap);
arsort($browsersMap);

$topSubnets = array_values($subnetMap);
usort($topSubnets, static function ($a, $b) {
    return ($b['hits'] ?? 0) <=> ($a['hits'] ?? 0);
});
$topSubnets = array_slice($topSubnets, 0, 10);

$topIps = $ipRows;
usort($topIps, static function ($a, $b) {
    return ($b['_score'] ?? 0) <=> ($a['_score'] ?? 0);
});
$topIps = array_map(static function ($r) {
    unset($r['_score']);
    return $r;
}, array_slice($topIps, 0, 15));

$recentIps = $ipRows;
usort($recentIps, static function ($a, $b) {
    return ($b['last_seen'] ?? 0) <=> ($a['last_seen'] ?? 0);
});
$recentIps = array_map(static function ($r) {
    unset($r['_score']);
    return $r;
}, array_slice($recentIps, 0, 15));

$ipAnalysis = [
    'unique_ips' => count($ipRows),
    'active_ips_24h' => $activeIps24h,
    'active_ips_5m' => $activeIps5m,
    'ipv4_count' => $ipv4Count,
    'ipv6_count' => $ipv6Count,
    'mobile_ips' => $mobileIps,
    'proxy_ips' => $proxyIps,
    'hosting_ips' => $hostingIps,
    'unique_subnets' => count($subnetMap),
    'countries' => array_slice($countriesMap, 0, 15, true),
    'cities' => array_slice($citiesMap, 0, 15, true),
    'isps' => array_slice($ispsMap, 0, 15, true),
    'operating_systems' => array_slice($osMap, 0, 12, true),
    'browsers' => array_slice($browsersMap, 0, 12, true),
    'top_subnets' => $topSubnets,
    'top_ips' => $topIps,
    'recent_ips' => $recentIps,
];

$relayDir = rtrim(sys_get_temp_dir(), '/\\') . '/csoroflix_relay';
$activeRooms = 0;
if (is_dir($relayDir)) {
    foreach (glob($relayDir . '/room_*.json') ?: [] as $rf) {
        if ($now - (@filemtime($rf) ?: 0) <= 7200) {
            $activeRooms++;
        }
    }
}

flock($fh, LOCK_UN);
fclose($fh);

respond([
    'ok' => true,
    'ts' => $now,
    'online_now' => $onlineNow,
    'active_24h' => $active24h,
    'active_7d' => $active7d,
    'active_30d' => $active30d,
    'total_unique_clients' => count($data['clients']),
    'total_sessions' => (int)$data['total_sessions'],
    'total_plays' => (int)$data['total_plays'],
    'total_searches' => (int)$data['total_searches'],
    'active_remote_rooms' => $activeRooms,
    'platforms' => $clientPlatforms,
    'versions' => $clientVersions,
    'top_movies' => $topMovies,
    'top_searches' => $topSearches,
    'daily' => $dailySeries,
    'ip_analysis' => $ipAnalysis,
]);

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
    if (!is_array($ipRec['clients'] ?? null)) {
        $ipRec['clients'] = [];
    }
    $ipRec['clients'][$cid] = true;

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
        }
    } elseif ($evType === 'search') {
        $q = sanitizeLabel((string)($input['query'] ?? ''), 48);
        if ($q !== '' && $q !== '19019') {
            $qKey = function_exists('mb_strtolower') ? mb_strtolower($q, 'UTF-8') : strtolower($q);
            $data['total_searches'] = (int)$data['total_searches'] + 1;
            $ipRec['searches'] = (int)($ipRec['searches'] ?? 0) + 1;
            $data['daily'][$today]['searches'] = (int)$data['daily'][$today]['searches'] + 1;
            $data['top_searches'][$qKey] = (int)($data['top_searches'][$qKey] ?? 0) + 1;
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
$subnetMap = [];
$ipRows = [];
foreach ($data['ips'] as $ipAddr => $ipInfo) {
    if (!is_array($ipInfo)) {
        continue;
    }
    $ls = (int)($ipInfo['last_seen'] ?? 0);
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

    $ipRows[] = [
        'ip' => (string)$ipAddr,
        'subnet' => $snet,
        'ip_version' => $ipVer,
        'sessions' => (int)($ipInfo['sessions'] ?? 0),
        'plays' => (int)($ipInfo['plays'] ?? 0),
        'searches' => (int)($ipInfo['searches'] ?? 0),
        'unique_devices' => is_array($ipInfo['clients'] ?? null) ? count($ipInfo['clients']) : 1,
        'platform' => (string)($ipInfo['platform'] ?? 'Web'),
        'version' => (string)($ipInfo['version'] ?? '1.0.16'),
        'screen' => (string)($ipInfo['screen'] ?? ''),
        'last_seen' => $ls,
        'last_seen_iso' => gmdate('Y-m-d\TH:i:s\Z', $ls),
        '_score' => $hits * 1000 + $ls,
    ];
}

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
    'unique_subnets' => count($subnetMap),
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

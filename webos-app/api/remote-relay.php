<?php
declare(strict_types=1);

/**
 * CSOROFLIX Web Remote Relay (Zero-dependency PHP 7.4+ endpoint)
 * Enables HTTPS browser-to-TV and iPhone-to-TV remote control via 6-digit pairing rooms.
 */

header('Content-Type: application/json; charset=utf-8');
header('Access-Control-Allow-Origin: *');
header('Access-Control-Allow-Methods: GET, POST, OPTIONS');
header('Access-Control-Allow-Headers: Content-Type');

if (($_SERVER['REQUEST_METHOD'] ?? 'GET') === 'OPTIONS') {
    http_response_code(204);
    exit;
}

$storeDir = rtrim(sys_get_temp_dir(), '/\\') . '/csoroflix_relay';
if (!is_dir($storeDir)) {
    @mkdir($storeDir, 0700, true);
}

// Garbage collect rooms older than 2 hours
$now = time();
foreach (glob($storeDir . '/room_*.json') ?: [] as $fp) {
    if ($now - (@filemtime($fp) ?: $now) > 7200) {
        @unlink($fp);
    }
}

function readJsonInput(): array {
    $raw = file_get_contents('php://input');
    if (!$raw) {
        return [];
    }
    $decoded = json_decode($raw, true);
    return is_array($decoded) ? $decoded : [];
}

function respond(array $data, int $code = 200): void {
    http_response_code($code);
    echo json_encode($data, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

function roomPath(string $storeDir, string $room): ?string {
    if (!preg_match('/^\d{6}$/', $room)) {
        return null;
    }
    return $storeDir . '/room_' . $room . '.json';
}

$action = (string)($_GET['action'] ?? '');
$input = readJsonInput();
$room = (string)($_GET['room'] ?? ($input['room'] ?? ''));

if ($action === 'ping') {
    respond(['ok' => true, 'relay' => 'csoroflix-php-relay', 'ts' => $now]);
}

if ($action === 'create') {
    if (!$room) {
        $room = (string)random_int(100000, 999999);
    }
    $path = roomPath($storeDir, $room);
    if (!$path) {
        respond(['ok' => false, 'error' => 'Invalid room code'], 400);
    }
    $secret = bin2hex(random_bytes(16));
    $state = [
        'room' => $room,
        'secret' => $secret,
        'created_at' => $now,
        'tv_name' => substr((string)($input['tvName'] ?? 'CSOROFLIX Web TV'), 0, 64),
        'state' => $input['state'] ?? ['isPlayerOpen' => false, 'route' => 'home', 'title' => ''],
        'queue' => []
    ];
    file_put_contents($path, json_encode($state), LOCK_EX);
    respond(['ok' => true, 'room' => $room, 'secret' => $secret]);
}

$path = roomPath($storeDir, $room);
if (!$path || !is_file($path)) {
    respond(['ok' => false, 'error' => 'A megadott 6 jegyű TV szobakód nem található vagy lejárt.'], 404);
}

$fh = fopen($path, 'c+');
if (!$fh) {
    respond(['ok' => false, 'error' => 'Storage error'], 500);
}
flock($fh, LOCK_EX);
$rawData = stream_get_contents($fh);
$data = json_decode($rawData ?: '{}', true);
if (!is_array($data)) {
    $data = ['room' => $room, 'secret' => '', 'state' => [], 'queue' => []];
}

if ($action === 'pair') {
    respond([
        'ok' => true,
        'room' => $room,
        'tvName' => $data['tv_name'] ?? 'CSOROFLIX TV',
        'state' => $data['state'] ?? []
    ]);
}

if ($action === 'send') {
    $cmd = $input['command'] ?? null;
    if (!is_array($cmd) || empty($cmd['type'])) {
        flock($fh, LOCK_UN);
        fclose($fh);
        respond(['ok' => false, 'error' => 'Invalid command'], 400);
    }
    $queue = is_array($data['queue'] ?? null) ? $data['queue'] : [];
    $queue[] = ['ts' => $now, 'cmd' => $cmd];
    if (count($queue) > 25) {
        $queue = array_slice($queue, -25);
    }
    $data['queue'] = $queue;
    ftruncate($fh, 0);
    rewind($fh);
    fwrite($fh, json_encode($data));
    flock($fh, LOCK_UN);
    fclose($fh);
    respond(['ok' => true, 'state' => $data['state'] ?? []]);
}

if ($action === 'poll') {
    $secret = (string)($_GET['secret'] ?? ($input['secret'] ?? ''));
    if (!hash_equals((string)($data['secret'] ?? ''), $secret)) {
        flock($fh, LOCK_UN);
        fclose($fh);
        respond(['ok' => false, 'error' => 'Unauthorized'], 403);
    }
    $cmds = array_map(static function ($item) {
        return $item['cmd'] ?? null;
    }, is_array($data['queue'] ?? null) ? $data['queue'] : []);
    $cmds = array_values(array_filter($cmds));
    $data['queue'] = [];
    if (isset($input['state']) && is_array($input['state'])) {
        $data['state'] = $input['state'];
    }
    ftruncate($fh, 0);
    rewind($fh);
    fwrite($fh, json_encode($data));
    flock($fh, LOCK_UN);
    fclose($fh);
    respond(['ok' => true, 'commands' => $cmds]);
}

flock($fh, LOCK_UN);
fclose($fh);
respond(['ok' => false, 'error' => 'Unknown action'], 400);

<?php

declare(strict_types=1);

const DATA_DIR = __DIR__ . '/data';
const STORAGE_DIR = __DIR__ . '/storage';
const MAX_TEXT = 20000;
const STATUSES = ['pending', 'in_progress', 'ok', 'reject', 'needs_second_listener'];

function json_out(mixed $data, int $code = 200): never
{
    http_response_code($code);
    header('Content-Type: application/json; charset=utf-8');
    header('Cache-Control: no-store');
    echo json_encode($data, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

function fail(string $message, int $code = 400): never
{
    json_out(['ok' => false, 'error' => $message], $code);
}

function json_body(): array
{
    $raw = file_get_contents('php://input');
    $data = json_decode($raw ?: '[]', true);
    if (!is_array($data)) {
        fail('invalid JSON body');
    }
    return $data;
}

function segment_id(string $id): string
{
    if (!preg_match('/^[a-z0-9][a-z0-9-]{0,80}$/', $id)) {
        fail('invalid segment id', 422);
    }
    return $id;
}

function reviewer_name(string $name): string
{
    $name = trim(preg_replace('/\s+/u', ' ', $name) ?? '');
    if ($name === '' || mb_strlen($name) > 60) {
        fail('reviewer name is required (1-60 chars)', 422);
    }
    return $name;
}

function index_data(): array
{
    $path = DATA_DIR . '/index.json';
    if (!is_file($path)) {
        fail('dataset index is missing on the server', 500);
    }
    $index = json_decode((string) file_get_contents($path), true);
    if (!is_array($index)) {
        fail('dataset index is corrupted', 500);
    }
    return $index;
}

function index_segments(): array
{
    $segments = [];
    foreach (index_data()['segments'] as $segment) {
        $segments[$segment['id']] = $segment;
    }
    return $segments;
}

function segment_meta(string $id): array
{
    $segments = index_segments();
    if (!isset($segments[$id])) {
        fail('unknown segment', 404);
    }
    return $segments[$id];
}

function revisions_path(string $id): string
{
    return STORAGE_DIR . '/annotations/' . $id . '.jsonl';
}

function ensure_storage(): void
{
    foreach ([STORAGE_DIR, STORAGE_DIR . '/annotations'] as $dir) {
        if (!is_dir($dir) && !mkdir($dir, 0775, true) && !is_dir($dir)) {
            fail('cannot create storage directory', 500);
        }
    }
}

/** @return list<array> */
function load_revisions(string $id): array
{
    $path = revisions_path($id);
    if (!is_file($path)) {
        return [];
    }
    $rows = [];
    foreach (file($path, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) ?: [] as $line) {
        $row = json_decode($line, true);
        if (is_array($row)) {
            $rows[] = $row;
        }
    }
    return $rows;
}

function append_revision(string $id, array $revision): void
{
    ensure_storage();
    $path = revisions_path($id);
    $fh = fopen($path, 'ab');
    if ($fh === false) {
        fail('cannot open storage', 500);
    }
    flock($fh, LOCK_EX);
    fwrite($fh, json_encode($revision, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES) . "\n");
    fflush($fh);
    flock($fh, LOCK_UN);
    fclose($fh);
}

function latest_by_reviewer(array $revisions, string $reviewer): ?array
{
    $latest = null;
    foreach ($revisions as $rev) {
        if (($rev['reviewer'] ?? '') === $reviewer) {
            $latest = $rev;
        }
    }
    return $latest;
}

function segment_status_map(): array
{
    $map = [];
    foreach (index_segments() as $id => $_) {
        $map[$id] = ['ok' => 0, 'reject' => 0, 'needs_second_listener' => 0,
                     'in_progress' => 0, 'annotated_by' => []];
        foreach (load_revisions($id) as $rev) {
            $status = $rev['status'] ?? 'in_progress';
            if (isset($map[$id][$status])) {
                $map[$id][$status]++;
            }
            $who = $rev['reviewer'] ?? '?';
            $map[$id]['annotated_by'][$who] = true;
        }
        $map[$id]['annotated_by'] = array_keys($map[$id]['annotated_by']);
    }
    return $map;
}

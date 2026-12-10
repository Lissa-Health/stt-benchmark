<?php

declare(strict_types=1);

require __DIR__ . '/lib.php';

$action = $_GET['action'] ?? 'index';
$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';

switch ($action) {
    case 'health':
        json_out(['ok' => true, 'time' => date(DATE_ATOM)]);

    case 'index':
        $index = index_data();
        $status = segment_status_map();
        $segments = [];
        foreach ($index['segments'] as $segment) {
            $id = $segment['id'];
            $segments[] = $segment + ['progress' => $status[$id] ?? null];
        }
        $reviewers = [];
        foreach ($status as $row) {
            foreach ($row['annotated_by'] as $who) {
                $reviewers[$who] = true;
            }
        }
        json_out(['ok' => true, 'generated_at' => $index['generated_at'] ?? null,
                  'segments' => $segments, 'reviewers' => array_keys($reviewers)]);

    case 'get':
        $id = segment_id((string) ($_GET['id'] ?? ''));
        $meta = segment_meta($id);
        $reviewer = trim((string) ($_GET['reviewer'] ?? ''));
        $dir = DATA_DIR . '/segments/' . $id;
        $draft = is_file($dir . '/draft.txt') ? (string) file_get_contents($dir . '/draft.txt') : '';
        $revisions = load_revisions($id);
        $mine = $reviewer !== '' ? latest_by_reviewer($revisions, $reviewer) : null;
        $others = [];
        foreach ($revisions as $rev) {
            if (($rev['reviewer'] ?? '') !== $reviewer) {
                $others[$rev['reviewer']] = $rev;
            }
        }
        json_out(['ok' => true, 'segment' => $meta, 'draft' => $draft,
                  'annotation' => $mine, 'other_annotations' => array_values($others),
                  'history' => array_map(static fn (array $r): array => [
                      'reviewer' => $r['reviewer'] ?? '?', 'ts' => $r['ts'] ?? null,
                      'status' => $r['status'] ?? null,
                  ], $revisions)]);

    case 'save':
        if ($method !== 'POST') {
            fail('POST required', 405);
        }
        $body = json_body();
        $id = segment_id((string) ($body['id'] ?? ''));
        segment_meta($id);
        $reviewer = reviewer_name((string) ($body['reviewer'] ?? ''));
        $refText = (string) ($body['ref_text'] ?? '');
        if (mb_strlen($refText) > MAX_TEXT) {
            fail('ref_text is too long', 422);
        }
        $status = (string) ($body['status'] ?? 'in_progress');
        if (!in_array($status, STATUSES, true)) {
            fail('invalid status', 422);
        }
        $revision = [
            'ts' => date(DATE_ATOM),
            'reviewer' => $reviewer,
            'ref_text' => $refText,
            'speaker' => mb_substr(trim((string) ($body['speaker'] ?? '')), 0, 120),
            'status' => $status,
            'notes' => mb_substr(trim((string) ($body['notes'] ?? '')), 0, 4000),
        ];
        append_revision($id, $revision);
        json_out(['ok' => true, 'saved' => $revision]);

    case 'export':
        $format = (string) ($_GET['format'] ?? 'jsonl');
        $rows = [];
        foreach (array_keys(index_segments()) as $id) {
            foreach (load_revisions($id) as $rev) {
                $rows[] = ['segment_id' => $id] + $rev;
            }
        }
        header('Content-Type: application/x-ndjson; charset=utf-8');
        header('Content-Disposition: attachment; filename="annotations-' . date('Ymd-His') . '.jsonl"');
        foreach ($rows as $row) {
            echo json_encode($row, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES), "\n";
        }
        exit;

    default:
        fail('unknown action', 404);
}

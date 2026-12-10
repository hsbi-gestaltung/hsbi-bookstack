<?php

/**
 * Speicher für Checklisten-Haken (Tabelle hsbi_checklist_ticks).
 * Reine Funktionen auf Basis der Laravel-Fassaden; registriert keine Hooks oder Routen.
 */

use Illuminate\Database\QueryException;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

const HSBI_CHK_TABLE = 'hsbi_checklist_ticks';

function hsbi_chk_ensure_table(): void
{
    if (Schema::hasTable(HSBI_CHK_TABLE)) {
        return;
    }
    Schema::create(HSBI_CHK_TABLE, function ($table) {
        $table->increments('id');
        $table->unsignedInteger('page_id')->index();
        $table->string('item_key', 80);
        $table->unsignedInteger('user_id');
        $table->dateTime('ticked_at'); // UTC
        $table->unique(['page_id', 'item_key']);
    });
}

function hsbi_chk_row_to_tick(object $row): array
{
    return [
        'user_id' => (int) $row->user_id,
        'name' => $row->name !== null ? (string) $row->name : null,
        'at' => new DateTimeImmutable($row->ticked_at, new DateTimeZone('UTC')),
    ];
}

function hsbi_chk_ticks(int $pageId): array
{
    if (!Schema::hasTable(HSBI_CHK_TABLE)) {
        return [];
    }
    $rows = DB::table(HSBI_CHK_TABLE . ' as t')
        ->leftJoin('users as u', 'u.id', '=', 't.user_id')
        ->where('t.page_id', $pageId)
        ->get(['t.item_key', 't.user_id', 't.ticked_at', 'u.name']);

    $ticks = [];
    foreach ($rows as $row) {
        $ticks[$row->item_key] = hsbi_chk_row_to_tick($row);
    }
    return $ticks;
}

function hsbi_chk_get(int $pageId, string $key): ?array
{
    if (!Schema::hasTable(HSBI_CHK_TABLE)) {
        return null;
    }
    $row = DB::table(HSBI_CHK_TABLE . ' as t')
        ->leftJoin('users as u', 'u.id', '=', 't.user_id')
        ->where('t.page_id', $pageId)
        ->where('t.item_key', $key)
        ->first(['t.item_key', 't.user_id', 't.ticked_at', 'u.name']);

    return $row ? hsbi_chk_row_to_tick($row) : null;
}

function hsbi_chk_add(int $pageId, string $key, int $userId): bool
{
    try {
        DB::table(HSBI_CHK_TABLE)->insert([
            'page_id' => $pageId,
            'item_key' => $key,
            'user_id' => $userId,
            'ticked_at' => now('UTC')->format('Y-m-d H:i:s'),
        ]);
    } catch (QueryException $e) {
        if ((string) $e->getCode() === '23000') {
            return false;
        }
        throw $e;
    }
    return true;
}

function hsbi_chk_remove(int $pageId, string $key): bool
{
    return DB::table(HSBI_CHK_TABLE)
        ->where('page_id', $pageId)
        ->where('item_key', $key)
        ->delete() > 0;
}

/**
 * Remove all ticks of a page (permanent deletion only). Returns the number of removed ticks.
 */
function hsbi_chk_remove_page(int $pageId): int
{
    if (!Schema::hasTable(HSBI_CHK_TABLE)) {
        return 0;
    }
    return DB::table(HSBI_CHK_TABLE)->where('page_id', $pageId)->delete();
}

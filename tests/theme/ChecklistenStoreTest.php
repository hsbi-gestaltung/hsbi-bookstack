<?php

use BookStack\Users\Models\User;
use Illuminate\Support\Facades\DB;

$lib = dirname(__DIR__, 2) . '/lib/checklisten_store.php';
if (is_file($lib)) {
    require_once $lib;
}

const PAGE = 2000000001;

function admin_id(): int
{
    return (int) User::query()->orderBy('id')->first()->id;
}

function admin_name(): string
{
    return (string) User::query()->orderBy('id')->first()->name;
}

function chk_clean(): void
{
    if (\Illuminate\Support\Facades\Schema::hasTable('hsbi_checklist_ticks')) {
        DB::table('hsbi_checklist_ticks')->where('page_id', PAGE)->delete();
    }
}

function chk_run(callable $fn): void
{
    hsbi_chk_ensure_table();
    chk_clean();
    try {
        $fn();
    } finally {
        chk_clean();
    }
}

function test_add_then_read() {
    chk_run(function () {
        hsbi_assert_true(hsbi_chk_add(PAGE, 'k-0', admin_id()));
        $t = hsbi_chk_ticks(PAGE);
        hsbi_assert_same(admin_id(), $t['k-0']['user_id']);
        hsbi_assert_same(admin_name(), $t['k-0']['name']);
        hsbi_assert_true($t['k-0']['at'] instanceof DateTimeImmutable);
        hsbi_assert_same('UTC', $t['k-0']['at']->getTimezone()->getName());
        $g = hsbi_chk_get(PAGE, 'k-0');
        hsbi_assert_same($t['k-0']['user_id'], $g['user_id']);
        hsbi_assert_same($t['k-0']['name'], $g['name']);
        hsbi_assert_same($t['k-0']['at']->format('c'), $g['at']->format('c'));
    });
}
function test_add_duplicate_returns_false() {
    chk_run(function () {
        hsbi_chk_add(PAGE, 'k-0', admin_id());
        hsbi_assert_same(false, hsbi_chk_add(PAGE, 'k-0', admin_id()));
    });
}
function test_remove() {
    chk_run(function () {
        hsbi_chk_add(PAGE, 'k-0', admin_id());
        hsbi_assert_true(hsbi_chk_remove(PAGE, 'k-0'));
        hsbi_assert_same(false, hsbi_chk_remove(PAGE, 'k-0'));
        hsbi_assert_same(null, hsbi_chk_get(PAGE, 'k-0'));
    });
}
function test_deleted_user_has_null_name() {
    chk_run(function () {
        hsbi_chk_add(PAGE, 'k-1', 2000000002);
        hsbi_assert_same(null, hsbi_chk_ticks(PAGE)['k-1']['name']);
    });
}

function test_remove_page_removes_only_that_page() {
    chk_run(function () {
        hsbi_chk_add(PAGE, 'k-0', admin_id());
        hsbi_chk_add(PAGE, 'k-1', admin_id());
        hsbi_chk_add(PAGE + 1, 'k-0', admin_id());
        try {
            hsbi_assert_same(2, hsbi_chk_remove_page(PAGE));
            hsbi_assert_same([], hsbi_chk_ticks(PAGE));
            hsbi_assert_same(1, count(hsbi_chk_ticks(PAGE + 1)));
            hsbi_assert_same(0, hsbi_chk_remove_page(PAGE));
        } finally {
            DB::table('hsbi_checklist_ticks')->where('page_id', PAGE + 1)->delete();
        }
    });
}

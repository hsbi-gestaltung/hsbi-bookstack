<?php

$lib = dirname(__DIR__, 2) . '/lib/checklisten_html.php';
if (is_file($lib)) {
    require_once $lib;
}

const WYSIWYG = '<ul><li class="task-list-item"><input type="checkbox" disabled="disabled" checked="checked">Beamer aufbauen</li><li class="task-list-item"><input type="checkbox" disabled="disabled">Flyer auslegen</li></ul>';
const MARKDOWN = '<ul><li class="task-list-item"><p><input disabled="" type="checkbox"> Beamer aufbauen</p></li></ul>';

function test_keys_are_stable_and_text_based() {
    $k = hsbi_chk_keys(WYSIWYG);
    hsbi_assert_same([sha1('beamer aufbauen') . '-0', sha1('flyer auslegen') . '-0'], $k);
    hsbi_assert_same([sha1('beamer aufbauen') . '-0'], hsbi_chk_keys(MARKDOWN)); // beide Editoren gleich
}
function test_duplicate_text_gets_distinct_keys() {
    $html = '<ul><li class="task-list-item"><input type="checkbox">Raum aufschließen</li><li class="task-list-item"><input type="checkbox">Raum  aufschließen </li></ul>';
    hsbi_assert_same([sha1('raum aufschließen') . '-0', sha1('raum aufschließen') . '-1'], hsbi_chk_keys($html));
}
function test_nested_items_keyed_by_path() {
    $html = '<ul><li class="task-list-item"><input type="checkbox">Aufbau<ul><li class="task-list-item"><input type="checkbox">Stühle</li></ul></li></ul>';
    hsbi_assert_same([sha1('aufbau') . '-0', sha1("aufbau\nstühle") . '-0'], hsbi_chk_keys($html));
}
function test_same_text_under_different_parents() {
    $kabel = '<ul><li class="task-list-item"><input type="checkbox">Kabel prüfen</li></ul>';
    $beamer = '<li class="task-list-item"><input type="checkbox">Beamer' . $kabel . '</li>';
    $mikro = '<li class="task-list-item"><input type="checkbox">Mikrofon' . $kabel . '</li>';
    $kBeamer = sha1("beamer\nkabel prüfen") . '-0';
    $kMikro = sha1("mikrofon\nkabel prüfen") . '-0';
    hsbi_assert_same([sha1('beamer') . '-0', $kBeamer, sha1('mikrofon') . '-0', $kMikro], hsbi_chk_keys('<ul>' . $beamer . $mikro . '</ul>'));

    // Tick on "Kabel prüfen" under Beamer; Beamer is deleted: the tick must not move to Mikrofon.
    $at = new DateTimeImmutable('2027-03-14 07:12:00', new DateTimeZone('UTC'));
    $out = hsbi_chk_apply('<ul>' . $mikro . '</ul>', [$kBeamer => ['user_id' => 7, 'name' => 'Jo WHK', 'at' => $at]]);
    hsbi_assert_true(!str_contains($out, 'checked'));
    hsbi_assert_true(!str_contains($out, 'hsbi-chk-meta'));
    hsbi_assert_true(str_contains($out, 'data-hsbi-chk-key="' . $kMikro . '"'));
}
function test_non_task_li_loses_chk_attributes() {
    $html = '<ul><li data-hsbi-chk-key="' . sha1('x') . '-0" data-hsbi-chk-user="3">Normal</li></ul>' . WYSIWYG;
    $out = hsbi_chk_apply($html, []);
    hsbi_assert_true(str_contains($out, '<li>Normal</li>'));
    hsbi_assert_same(2, substr_count($out, 'data-hsbi-chk-key'));
    hsbi_assert_true(!str_contains($out, 'data-hsbi-chk-user'));
}
function test_formatting_does_not_change_key() {
    $a = '<ul><li class="task-list-item"><input type="checkbox"><strong>Café</strong> &amp; <a href="/x">Flur</a></li></ul>';
    hsbi_assert_same([sha1('café & flur') . '-0'], hsbi_chk_keys($a));
}
function test_plain_list_untouched() {
    $html = '<ul><li>Normal</li></ul>' . WYSIWYG;
    hsbi_assert_true(str_contains(hsbi_chk_apply($html, []), '<ul><li>Normal</li></ul>'));
}
function test_stored_checked_is_cleared_without_tick() {
    $out = hsbi_chk_apply(WYSIWYG, []);
    hsbi_assert_true(!str_contains($out, 'checked'));
    hsbi_assert_true(str_contains($out, 'data-hsbi-chk-key="' . sha1('beamer aufbauen') . '-0"'));
}
function test_tick_sets_checked_and_meta() {
    $at = new DateTimeImmutable('2027-03-14 07:12:00', new DateTimeZone('UTC')); // 08:12 Berlin
    $out = hsbi_chk_apply(WYSIWYG, [sha1('flyer auslegen') . '-0' => ['user_id' => 7, 'name' => 'Jo WHK', 'at' => $at]]);
    hsbi_assert_true(str_contains($out, 'data-hsbi-chk-user="7"'));
    hsbi_assert_true(str_contains($out, '<span class="hsbi-chk-meta">✓ Jo WHK, 14.03.2027, 08:12</span>'));
    hsbi_assert_same(1, substr_count($out, 'checked'));
}
function test_missing_user_shows_former_account() {
    hsbi_assert_same('✓ ehemaliges Konto, 14.03.2027, 08:12',
        hsbi_chk_format_meta(null, new DateTimeImmutable('2027-03-14 07:12:00', new DateTimeZone('UTC'))));
}
function test_meta_goes_before_nested_list() {
    $html = '<ul><li class="task-list-item"><input type="checkbox">Aufbau<ul><li class="task-list-item"><input type="checkbox">Stühle</li></ul></li></ul>';
    $at = new DateTimeImmutable('2027-03-14 07:12:00', new DateTimeZone('UTC'));
    $out = hsbi_chk_apply($html, [sha1('aufbau') . '-0' => ['user_id' => 1, 'name' => 'A', 'at' => $at]]);
    hsbi_assert_true(strpos($out, 'hsbi-chk-meta') < strpos($out, 'Stühle'));
}
function test_meta_text_is_escaped() {
    $at = new DateTimeImmutable('2027-03-14 07:12:00', new DateTimeZone('UTC'));
    $out = hsbi_chk_apply(WYSIWYG, [sha1('flyer auslegen') . '-0' => ['user_id' => 1, 'name' => '<b>X</b>', 'at' => $at]]);
    hsbi_assert_true(!str_contains($out, '<b>X</b>'));
    hsbi_assert_true(str_contains($out, '&lt;b&gt;X&lt;/b&gt;'));
}
function test_keys_ignore_meta_span() {
    $at = new DateTimeImmutable('2027-03-14 07:12:00', new DateTimeZone('UTC'));
    $ticks = [sha1('flyer auslegen') . '-0' => ['user_id' => 7, 'name' => 'Jo WHK', 'at' => $at]];
    $out = hsbi_chk_apply(WYSIWYG, $ticks);
    hsbi_assert_true(str_contains($out, 'hsbi-chk-meta'));
    hsbi_assert_same(hsbi_chk_keys(WYSIWYG), hsbi_chk_keys($out));
}
function test_double_apply_is_stable() {
    $at = new DateTimeImmutable('2027-03-14 07:12:00', new DateTimeZone('UTC'));
    $ticks = [sha1('flyer auslegen') . '-0' => ['user_id' => 7, 'name' => 'Jo WHK', 'at' => $at]];
    $once = hsbi_chk_apply(WYSIWYG, $ticks);
    $twice = hsbi_chk_apply($once, $ticks);
    hsbi_assert_same(1, substr_count($twice, 'class="hsbi-chk-meta"'));
    hsbi_assert_same(1, substr_count($twice, 'Flyer auslegen <span class="hsbi-chk-meta">'));
    hsbi_assert_same(0, substr_count($twice, '  <span'));
    hsbi_assert_same($once, $twice);
    hsbi_assert_same(hsbi_chk_keys(WYSIWYG), hsbi_chk_keys($twice));
}
function test_excluded_hash_gets_no_key_tick_or_meta() {
    $at = new DateTimeImmutable('2027-03-14 07:12:00', new DateTimeZone('UTC'));
    $beamer = sha1('beamer aufbauen');
    $flyer = sha1('flyer auslegen');
    $ticks = [
        $beamer . '-0' => ['user_id' => 7, 'name' => 'Jo WHK', 'at' => $at],
        $flyer . '-0' => ['user_id' => 7, 'name' => 'Jo WHK', 'at' => $at],
    ];
    // Applied twice: stale key/meta/checked from an earlier render must be removed as well.
    $out = hsbi_chk_apply(hsbi_chk_apply(WYSIWYG, $ticks), $ticks, [$beamer]);
    hsbi_assert_true(!str_contains($out, $beamer), 'excluded key must not appear');
    hsbi_assert_same(1, substr_count($out, 'hsbi-chk-meta'));
    hsbi_assert_same(1, substr_count($out, 'checked'));
    hsbi_assert_same(1, substr_count($out, 'data-hsbi-chk-user'));
    hsbi_assert_true(str_contains($out, 'data-hsbi-chk-key="' . $flyer . '-0"'));
    hsbi_assert_true(str_contains($out, 'Flyer auslegen <span class="hsbi-chk-meta">'));
}
function test_excluded_hashes_from_include_mismatch() {
    $x = '<li class="task-list-item"><input type="checkbox" disabled> X</li>';
    $y = '<li class="task-list-item"><input type="checkbox" disabled> Y</li>';
    $stored = '<p>{{@5#bkmrk-a}}</p><ul>' . $x . $y . '</ul>';
    // Include before the native list brings another "X".
    $rendered = '<ul>' . $x . '</ul><ul>' . $x . $y . '</ul>';
    hsbi_assert_same([sha1('x')], hsbi_chk_excluded_hashes($stored, $rendered));
    hsbi_assert_same([], hsbi_chk_excluded_hashes('<ul>' . $x . $y . '</ul>', '<ul>' . $x . $y . '</ul>'));
    // Included item with a text that does not exist natively is excluded too.
    hsbi_assert_same([sha1('y')], hsbi_chk_excluded_hashes('<ul>' . $x . '</ul>', '<ul>' . $x . $y . '</ul>'));
}

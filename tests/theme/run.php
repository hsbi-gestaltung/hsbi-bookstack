<?php

/**
 * Minimal test runner for the HSBI theme (runs inside the BookStack container).
 *
 * Usage: php run.php [--app] <TestFile>...
 * Runs every test_* function defined by the given files. With --app the BookStack
 * application is bootstrapped as well (needed for database/model tests).
 */

require '/app/www/vendor/autoload.php';

$args = array_slice($argv, 1);
$withApp = false;
$files = [];
foreach ($args as $arg) {
    if ($arg === '--app') {
        $withApp = true;
    } else {
        $files[] = $arg;
    }
}

if ($withApp) {
    // The installed theme must not load its checklist libs: the tests require the copies under test,
    // which would otherwise be declared twice. .env does not override an existing variable.
    putenv('HSBI_CHECKLISTEN=false');
    $_ENV['HSBI_CHECKLISTEN'] = $_SERVER['HSBI_CHECKLISTEN'] = 'false';
    $app = require '/app/www/bootstrap/app.php';
    $app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();
}

function hsbi_assert_same($expected, $actual, string $msg = ''): void
{
    if ($expected !== $actual) {
        throw new RuntimeException(trim($msg . ' expected ' . var_export($expected, true) . ', got ' . var_export($actual, true)));
    }
}

function hsbi_assert_true(bool $condition, string $msg = ''): void
{
    if (!$condition) {
        throw new RuntimeException($msg !== '' ? $msg : 'assertion failed');
    }
}

$failed = 0;
$total = 0;
foreach ($files as $file) {
    $before = get_defined_functions()['user'];
    require $file;
    $new = array_diff(get_defined_functions()['user'], $before);
    foreach ($new as $fn) {
        if (!str_starts_with($fn, 'test_')) {
            continue;
        }
        $total++;
        try {
            $fn();
            echo "PASS $fn\n";
        } catch (Throwable $e) {
            $failed++;
            echo "FAIL $fn: " . $e->getMessage() . "\n";
        }
    }
}

echo "\n" . ($total - $failed) . "/$total passed\n";
exit($failed > 0 ? 1 : 0);

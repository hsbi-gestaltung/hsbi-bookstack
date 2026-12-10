<?php

/**
 * HSBI FB1 theme – checklists: hooks and routes.
 *
 * Loaded from functions.php only when HSBI_CHECKLISTEN=true.
 * - PAGE_CONTENT_POST_RENDER renders stored ticks into the page HTML (view and exports). Task items
 *   from {{@include}} are never keyed; same-path native items are left without key too (fail closed).
 *   Not applied to revisions, the API page read (PageApiController) or ZIP exports (raw content for
 *   re-import), nor without page-view permission.
 * - POST/DELETE /checkliste/{pageId}/haken set and remove a tick (JSON, CSRF via web auth routes).
 * - Page::forceDeleted removes a page's ticks on PERMANENT deletion only (recycle-bin destroy/empty,
 *   auto-clear, cascade from chapter/book). Page delete is soft, so a restore keeps the ticks.
 * - hsbi/checklisten.blade.php makes the boxes clickable on the normal page view.
 *
 * Every permission check runs server-side on every request:
 * - Tick: page visible to the user, not opted out, not the guest account, role permission
 *   comment-create-all, key exists in the stored page HTML.
 * - Untick: page visible, not opted out, not the guest account, tick exists, and the tick is
 *   the user's own or the user may update the page.
 */

require_once __DIR__ . '/checklisten_html.php';
require_once __DIR__ . '/checklisten_store.php';

use BookStack\Entities\Controllers\PageApiController;
use BookStack\Entities\Controllers\PageController;
use BookStack\Entities\Controllers\PageRevisionController;
use BookStack\Entities\Models\Page;
use BookStack\Entities\Queries\PageQueries;
use BookStack\Exports\Controllers\BookExportApiController;
use BookStack\Exports\Controllers\BookExportController;
use BookStack\Exports\Controllers\ChapterExportApiController;
use BookStack\Exports\Controllers\ChapterExportController;
use BookStack\Exports\Controllers\PageExportApiController;
use BookStack\Exports\Controllers\PageExportController;
use BookStack\Facades\Theme;
use BookStack\Permissions\Permission;
use BookStack\Theming\ThemeEvents;
use BookStack\Theming\ThemeViews;
use Illuminate\Http\JsonResponse;
use Illuminate\Routing\Router;

/**
 * Opt-out per page with the tag "Checkliste" = "aus".
 */
function hsbi_chk_enabled_for_page(Page $page): bool
{
    $optOut = $page->tags->first(function ($tag) {
        return mb_strtolower(trim($tag->name)) === 'checkliste' && mb_strtolower(trim($tag->value)) === 'aus';
    });

    return $optOut === null;
}

/**
 * Clickable boxes only on the regular page view (PageController@show), like the gallery.
 */
function hsbi_chk_enabled_for_request(Page $page): bool
{
    $route = request()->route();
    if (!$route || $route->getControllerClass() !== PageController::class || $route->getActionMethod() !== 'show') {
        return false;
    }

    return hsbi_chk_enabled_for_page($page);
}

/**
 * Guests share one account, so they can neither tick nor own a tick.
 */
function hsbi_chk_user_can_tick(): bool
{
    return !user()->isGuest() && userCan(Permission::CommentCreateAll);
}

function hsbi_chk_json(array $data, int $status): JsonResponse
{
    return response()->json($data, $status);
}

/**
 * Visible, not opted-out page or null (both answered with 404).
 */
function hsbi_chk_find_page(int $pageId): ?Page
{
    $page = app(PageQueries::class)->findVisibleById($pageId);
    if ($page === null || !hsbi_chk_enabled_for_page($page)) {
        return null;
    }

    return $page;
}

/**
 * Item key from the request, or null if missing or not a string in the key format.
 */
function hsbi_chk_request_key(): ?string
{
    $key = request()->input('key');
    if (!is_string($key) || !preg_match('/^[0-9a-f]{40}-[0-9]{1,6}$/', $key)) {
        return null;
    }

    return $key;
}

Theme::listen(ThemeEvents::PAGE_CONTENT_POST_RENDER, function (string $html, Page $page) {
    // Cheap exit for pages without task lists (no DB query, HTML untouched).
    if (!str_contains($html, 'task-list-item') || !$page->id) {
        return null;
    }

    $request = request();
    // Saving a page renders it via toPlainText() for the search text; ticks must not end up there.
    if (!in_array($request->method(), ['GET', 'HEAD'], true)) {
        return null;
    }

    // Revisions show the content of that time, without today's ticks. The API page read returns
    // content, not the view. ZIP exports carry content for re-import: no ticks or attributes there.
    $route = $request->route();
    if ($route) {
        $controller = $route->getControllerClass();
        $method = $route->getActionMethod();
        if ($controller === PageRevisionController::class || $controller === PageApiController::class) {
            return null;
        }
        $zipControllers = [
            PageExportController::class, ChapterExportController::class, BookExportController::class,
            PageExportApiController::class, ChapterExportApiController::class, BookExportApiController::class,
        ];
        if (in_array($controller, $zipControllers, true) && in_array($method, ['zip', 'exportZip'], true)) {
            return null;
        }
    }

    // Some paths (e.g. a page set as custom homepage) render without the visibility scope.
    if (!userCan(Permission::PageView, $page)) {
        return null;
    }

    if (!hsbi_chk_enabled_for_page($page)) {
        return null;
    }

    // Keys are valid only where rendered and stored HTML agree. The stored HTML is the original
    // DB value: exports render twice on the same model, so $page->html may already be rendered.
    // Path hashes whose item count differs (e.g. same text pulled in via {{@include}}) get no key
    // and no tick, so a tick never shows on, or is set via, the wrong item.
    $stored = $page->getRawOriginal('html');
    if (!is_string($stored)) {
        $stored = (string) $page->getAttribute('html');
    }

    return hsbi_chk_apply($html, hsbi_chk_ticks((int) $page->id), hsbi_chk_excluded_hashes($stored, $html));
});

Theme::listen(ThemeEvents::APP_BOOT, function () {
    // Fires for every permanent page removal (TrashCan::destroyPage), not for the soft delete.
    Page::forceDeleted(function (Page $page) {
        hsbi_chk_remove_page((int) $page->id);
    });
});

Theme::listen(ThemeEvents::THEME_REGISTER_VIEWS, function (ThemeViews $themeViews) {
    $themeViews->renderAfter('pages.parts.page-display', 'hsbi.checklisten');
});

Theme::listen(ThemeEvents::ROUTES_REGISTER_WEB_AUTH, function (Router $router) {
    // Tick an item
    $router->post('/checkliste/{pageId}/haken', function (int $pageId) {
        $page = hsbi_chk_find_page($pageId);
        if ($page === null) {
            return hsbi_chk_json(['message' => 'Seite nicht gefunden.'], 404);
        }
        if (!hsbi_chk_user_can_tick()) {
            return hsbi_chk_json(['message' => 'Keine Berechtigung zum Abhaken.'], 403);
        }

        // Valid keys come from the stored HTML (no render() here, avoids hook recursion). Included items
        // whose path also exists natively get no key in the view (see render hook), so they are not clickable.
        $key = hsbi_chk_request_key();
        if ($key === null || !in_array($key, hsbi_chk_keys($page->html ?? ''), true)) {
            return hsbi_chk_json(['message' => 'Diesen Punkt gibt es auf der Seite nicht.'], 422);
        }

        hsbi_chk_ensure_table();
        $added = hsbi_chk_add((int) $page->id, $key, (int) user()->id);
        $tick = hsbi_chk_get((int) $page->id, $key);

        if (!$added) {
            return hsbi_chk_json([
                'key'     => $key,
                'user_id' => $tick ? $tick['user_id'] : null,
                'meta'    => $tick ? hsbi_chk_format_meta($tick['name'], $tick['at']) : null,
                'message' => 'Schon abgehakt',
            ], 409);
        }

        if ($tick === null) {
            // Removed again in between by someone else.
            return hsbi_chk_json(['message' => 'Speichern nicht möglich. Bitte Seite neu laden.'], 409);
        }

        return hsbi_chk_json([
            'key'     => $key,
            'user_id' => $tick['user_id'],
            'meta'    => hsbi_chk_format_meta($tick['name'], $tick['at']),
        ], 200);
    })->where('pageId', '[0-9]+');

    // Remove a tick
    $router->delete('/checkliste/{pageId}/haken', function (int $pageId) {
        $page = hsbi_chk_find_page($pageId);
        if ($page === null) {
            return hsbi_chk_json(['message' => 'Seite nicht gefunden.'], 404);
        }
        if (user()->isGuest()) {
            return hsbi_chk_json(['message' => 'Keine Berechtigung zum Entfernen.'], 403);
        }

        $key = hsbi_chk_request_key();
        $tick = $key !== null ? hsbi_chk_get((int) $page->id, $key) : null;
        if ($tick === null) {
            return hsbi_chk_json(['message' => 'Kein Haken vorhanden.'], 404);
        }

        $own = $tick['user_id'] === (int) user()->id;
        if (!$own && !userCan(Permission::PageUpdate, $page)) {
            return hsbi_chk_json(['message' => 'Keine Berechtigung zum Entfernen.'], 403);
        }

        hsbi_chk_remove((int) $page->id, $key);

        return hsbi_chk_json(['key' => $key], 200);
    })->where('pageId', '[0-9]+');
});

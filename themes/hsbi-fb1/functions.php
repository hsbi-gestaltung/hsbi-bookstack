<?php

/**
 * HSBI FB1 theme – custom logic.
 *
 * QR-Etikett (ersetzt qr.php / qr_pdf.php aus QuickHelp):
 * - Sidebar block on every page (visible to users who may edit the page) with a QR preview
 *   and links to the printable label and the QR code as SVG.
 * - The QR code always encodes the permanent page link /link/{id}, so labels keep working
 *   after a page is renamed or moved.
 * - Label: 62 x 62 mm for Brother QL-820NWB with DK-22205 (62 mm continuous roll).
 *
 * Galerie (ersetzt quickhelp/index.php aus QuickHelp):
 * - Below the page text, video and PDF file attachments of the page are shown as tiles.
 * - Only on the normal page view (not in revisions, exports or the custom homepage).
 * - Videos open in an in-page player; PDFs open in a new tab. Without JS every tile is
 *   a plain link to the file.
 * - Opt-out per page with the tag "Galerie" = "aus".
 *
 * Checklisten (lib/checklisten.php, only with HSBI_CHECKLISTEN=true in .env):
 * - Task list items can be ticked by people who see the page and have the role permission
 *   "Kommentare erstellen"; ticks are stored in table hsbi_checklist_ticks, not in the page.
 * - Name and time of each tick are rendered into the page HTML (view and PDF/HTML/text exports).
 * - Ticks can be removed by the person who set them and by people who may edit the page.
 * - Opt-out per page with the tag "Checkliste" = "aus".
 */

use BaconQrCode\Common\ErrorCorrectionLevel;
use BaconQrCode\Encoder\Encoder;
use BaconQrCode\Renderer\Color\Rgb;
use BaconQrCode\Renderer\Image\SvgImageBackEnd;
use BaconQrCode\Renderer\ImageRenderer;
use BaconQrCode\Renderer\RendererStyle\Fill;
use BaconQrCode\Renderer\RendererStyle\RendererStyle;
use BaconQrCode\Writer;
use BookStack\Entities\Controllers\PageController;
use BookStack\Entities\Models\Page;
use BookStack\Entities\Queries\PageQueries;
use BookStack\Facades\Theme;
use BookStack\Permissions\Permission;
use BookStack\Theming\ThemeEvents;
use BookStack\Theming\ThemeViews;
use BookStack\Uploads\Attachment;
use BookStack\View\BaseViewBlock;
use BookStack\View\ViewBlockManager;
use Illuminate\Routing\Router;

/**
 * Build the QR code SVG for a page's permanent link.
 * Black on white, error correction H (~30 %), like the former qrencode -l H setup.
 */
function hsbi_qr_svg(Page $page, int $size = 400, int $margin = 0): string
{
    $fill = Fill::uniformColor(new Rgb(255, 255, 255), new Rgb(0, 0, 0));
    $writer = new Writer(new ImageRenderer(
        new RendererStyle($size, $margin, null, null, $fill),
        new SvgImageBackEnd()
    ));

    $svg = $writer->writeString(hsbi_qr_target($page), Encoder::DEFAULT_BYTE_MODE_ENCODING, ErrorCorrectionLevel::H());

    // Drop the XML prolog so the SVG can be inlined in HTML.
    return preg_replace('/^<\?xml[^>]*\?>\s*/', '', $svg);
}

function hsbi_qr_target(Page $page): string
{
    return url('/link/' . $page->id);
}

class HsbiPagesShowQrLabel extends BaseViewBlock
{
    public static function getId(): string
    {
        return 'hsbi_pages-show-qr-label';
    }

    public static function getLabel(): string
    {
        return 'QR-Etikett';
    }

    public function getView(array $viewData): string
    {
        return 'hsbi.qr-block';
    }

    public function getViewData(array $viewData): array
    {
        /** @var Page $page */
        $page = $viewData['page'];

        return [
            'page'    => $page,
            'canEdit' => userCan(Permission::PageUpdate, $page),
        ];
    }
}

Theme::listen(ThemeEvents::VIEW_BLOCKS_REGISTER, function (ViewBlockManager $manager) {
    $manager->register('pages-show', 'right', HsbiPagesShowQrLabel::class);
});

Theme::listen(ThemeEvents::ROUTES_REGISTER_WEB_AUTH, function (Router $router) {
    $findPage = function (int $pageId): Page {
        $page = app(PageQueries::class)->findVisibleByIdOrFail($pageId);
        if (!userCan(Permission::PageUpdate, $page)) {
            abort(403);
        }
        return $page;
    };

    // Printable 62 x 62 mm label
    $router->get('/qr-etikett/{pageId}', function (int $pageId) use ($findPage) {
        $page = $findPage($pageId);

        return view('hsbi.qr-label', [
            'page'   => $page,
            'qrSvg'  => hsbi_qr_svg($page),
            'target' => hsbi_qr_target($page),
        ]);
    })->where('pageId', '[0-9]+');

    // QR code as SVG download
    $router->get('/qr-etikett/{pageId}/svg', function (int $pageId) use ($findPage) {
        $page = $findPage($pageId);
        $filename = 'qr-' . ($page->slug ?: $page->id) . '.svg';

        return response(hsbi_qr_svg($page, 1000, 4), 200, [
            'Content-Type'        => 'image/svg+xml',
            'Content-Disposition' => 'attachment; filename="' . $filename . '"',
        ]);
    })->where('pageId', '[0-9]+');
});


/* ------------------------------------------------------------------
 * Galerie
 * ------------------------------------------------------------------ */

const HSBI_GALLERY_VIDEO_EXT = ['mp4', 'm4v', 'webm', 'mov'];
const HSBI_GALLERY_PDF_EXT = ['pdf'];

/**
 * Only render the gallery on the regular page view (PageController@show).
 * page-display is also used for revisions, exports and a custom homepage.
 */
function hsbi_gallery_enabled_for_request(Page $page): bool
{
    $route = request()->route();
    if (!$route || !($route->getController() instanceof PageController) || $route->getActionMethod() !== 'show') {
        return false;
    }

    $optOut = $page->tags->first(function ($tag) {
        return mb_strtolower(trim($tag->name)) === 'galerie' && mb_strtolower(trim($tag->value)) === 'aus';
    });

    return $optOut === null;
}

/**
 * Display title for an attachment: drop a trailing file extension and the
 * ".web" suffix of transcoded QuickHelp files ("Fräse.web.mp4" -> "Fräse").
 */
function hsbi_gallery_title(Attachment $attachment): string
{
    $title = $attachment->name;
    $ext = strtolower($attachment->extension ?? '');
    if ($ext !== '' && str_ends_with(strtolower($title), '.' . $ext)) {
        $title = substr($title, 0, -strlen($ext) - 1);
    }
    $title = preg_replace('/\.web$/i', '', $title);

    return trim($title) !== '' ? $title : $attachment->name;
}

/**
 * Split a page's file attachments into gallery videos and PDFs, keeping the
 * attachment order editors set in BookStack.
 * @return array{videos: list<array{title: string, url: string, download: string, ext: string, web: bool}>, pdfs: list<array{title: string, url: string, download: string, ext: string, web: bool}>}
 */
function hsbi_gallery_items(Page $page): array
{
    $items = ['videos' => [], 'pdfs' => []];

    foreach ($page->attachments as $attachment) {
        if ($attachment->external) {
            continue;
        }

        $ext = strtolower($attachment->extension ?? '');
        $item = [
            'title'    => hsbi_gallery_title($attachment),
            'url'      => $attachment->getUrl(true),
            'download' => $attachment->getUrl(false),
            'ext'      => $ext,
            // Visible marker of the video transcoder: "<Titel>.web.mp4"
            'web'      => $ext === 'mp4' && (bool) preg_match('/\.web(\.mp4)?$/i', trim($attachment->name)),
        ];

        if (in_array($ext, HSBI_GALLERY_VIDEO_EXT, true)) {
            $items['videos'][] = $item;
        } elseif (in_array($ext, HSBI_GALLERY_PDF_EXT, true)) {
            $items['pdfs'][] = $item;
        }
    }

    return $items;
}

Theme::listen(ThemeEvents::THEME_REGISTER_VIEWS, function (ThemeViews $themeViews) {
    $themeViews->renderAfter('pages.parts.page-display', 'hsbi.gallery');
});

if (filter_var(env('HSBI_CHECKLISTEN', false), FILTER_VALIDATE_BOOLEAN)) {
    require __DIR__ . '/lib/checklisten.php';
}

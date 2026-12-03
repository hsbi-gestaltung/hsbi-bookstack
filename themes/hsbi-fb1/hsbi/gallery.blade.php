{{--
    Galerie unter dem Seitentext (ersetzt die QuickHelp-Galerie).
    Rendered after pages.parts.page-display; returns nothing outside the normal page view.
--}}
@php
    $hsbiGallery = (isset($page) && $page instanceof \BookStack\Entities\Models\Page && empty($diff) && hsbi_gallery_enabled_for_request($page))
        ? hsbi_gallery_items($page)
        : null;
    // Conversion status is only for people who maintain the page (admins, editors), not for guests/viewers.
    $hsbiShowStatus = $hsbiGallery && userCan(\BookStack\Permissions\Permission::PageUpdate, $page);
@endphp
@if($hsbiGallery && (count($hsbiGallery['videos']) || count($hsbiGallery['pdfs'])))
<section class="hsbi-gallery" aria-label="Videos und Dokumente">

    @if(count($hsbiGallery['videos']))
        <div class="hsbi-gallery-section">
            <p class="hsbi-gallery-heading">Videos <span class="hsbi-gallery-count">{{ count($hsbiGallery['videos']) }}</span></p>
            <ul class="hsbi-gallery-grid">
                @foreach($hsbiGallery['videos'] as $item)
                    <li>
                        <a class="hsbi-tile hsbi-tile-video" href="{{ $item['url'] }}"
                           data-hsbi-video="{{ $item['url'] }}" data-hsbi-title="{{ $item['title'] }}" data-hsbi-download="{{ $item['download'] }}">
                            <span class="hsbi-tile-media">
                                <span class="hsbi-tile-frame" aria-hidden="true"></span>
                                <span class="hsbi-tile-play" aria-hidden="true">
                                    <svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg>
                                </span>
                            </span>
                            <span class="hsbi-tile-title">{{ $item['title'] }}</span>
                            <span class="hsbi-tile-meta">
                                @if($hsbiShowStatus)
                                    @if($item['web'])
                                        <span class="hsbi-badge hsbi-badge-web">Web-optimiert</span>
                                    @else
                                        <span class="hsbi-badge hsbi-badge-pending">Noch nicht optimiert</span>
                                    @endif
                                @endif
                                Video
                            </span>
                        </a>
                    </li>
                @endforeach
            </ul>
        </div>
    @endif

    @if(count($hsbiGallery['pdfs']))
        <div class="hsbi-gallery-section">
            <p class="hsbi-gallery-heading">Dokumente <span class="hsbi-gallery-count">{{ count($hsbiGallery['pdfs']) }}</span></p>
            <ul class="hsbi-gallery-grid">
                @foreach($hsbiGallery['pdfs'] as $item)
                    <li>
                        <a class="hsbi-tile hsbi-tile-pdf" href="{{ $item['url'] }}" target="_blank" rel="noopener">
                            <span class="hsbi-tile-media">
                                <span class="hsbi-tile-doc" aria-hidden="true">
                                    <svg viewBox="0 0 24 24"><path d="M6 2h8l6 6v14H6V2zm7 1.5V9h5.5L13 3.5zM8 12h10v1.2H8V12zm0 3h10v1.2H8V15zm0 3h7v1.2H8V18z"/></svg>
                                    <span>PDF</span>
                                </span>
                            </span>
                            <span class="hsbi-tile-title">{{ $item['title'] }}</span>
                            <span class="hsbi-tile-meta">Dokument · öffnet in neuem Tab</span>
                        </a>
                    </li>
                @endforeach
            </ul>
        </div>
    @endif

    @if(count($hsbiGallery['videos']))
        <dialog class="hsbi-player" aria-label="Videoplayer">
            <div class="hsbi-player-bar">
                <p class="hsbi-player-title"></p>
                <a class="hsbi-player-download" href="#" download>Herunterladen</a>
                <button type="button" class="hsbi-player-close" aria-label="Schließen">
                    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M18.3 5.7 12 12l6.3 6.3-1.4 1.4L10.6 13.4 4.3 19.7l-1.4-1.4L9.2 12 2.9 5.7l1.4-1.4 6.3 6.3 6.3-6.3z"/></svg>
                </button>
            </div>
            <video controls playsinline preload="none"></video>
        </dialog>
    @endif
</section>

<script nonce="{{ $cspNonce ?? app(\BookStack\Util\CspService::class)->getNonce() }}">
(function () {
    var gallery = document.currentScript.previousElementSibling;
    if (!gallery || !gallery.classList.contains('hsbi-gallery')) return;

    /* ---- In-page player (dialog). Without JS, tiles are plain links. ---- */
    var dialog = gallery.querySelector('.hsbi-player');
    if (dialog && typeof dialog.showModal === 'function') {
        var player = dialog.querySelector('video');
        var titleEl = dialog.querySelector('.hsbi-player-title');
        var downloadEl = dialog.querySelector('.hsbi-player-download');
        var lastTile = null;

        gallery.querySelectorAll('[data-hsbi-video]').forEach(function (tile) {
            tile.addEventListener('click', function (event) {
                if (event.metaKey || event.ctrlKey || event.shiftKey || event.button !== 0) return;
                event.preventDefault();
                lastTile = tile;
                titleEl.textContent = tile.dataset.hsbiTitle;
                downloadEl.href = tile.dataset.hsbiDownload;
                player.src = tile.dataset.hsbiVideo;
                dialog.showModal();
                var playing = player.play();
                if (playing && playing.catch) playing.catch(function () {});
            });
        });

        var closePlayer = function () { if (dialog.open) dialog.close(); };
        dialog.querySelector('.hsbi-player-close').addEventListener('click', closePlayer);
        dialog.addEventListener('click', function (event) { if (event.target === dialog) closePlayer(); });
        dialog.addEventListener('close', function () {
            player.pause();
            player.removeAttribute('src');
            player.load();
            if (lastTile) lastTile.focus();
        });
    }

    /* ---- Preview frames: one video at a time, then swapped for a still image
       so no connections stay open. Tiles work fine if this fails. ---- */
    var frames = Array.prototype.slice.call(gallery.querySelectorAll('.hsbi-tile-video'));
    if (!frames.length || !window.IntersectionObserver) return;

    var queue = [];
    var busy = false;

    function next() {
        if (busy || !queue.length) return;
        busy = true;
        var tile = queue.shift();
        var holder = tile.querySelector('.hsbi-tile-frame');
        var probe = document.createElement('video');
        var done = false;
        var finish = function (ok) {
            if (done) return;
            done = true;
            clearTimeout(timer);
            if (ok) {
                try {
                    var canvas = document.createElement('canvas');
                    var w = probe.videoWidth, h = probe.videoHeight;
                    var scale = Math.min(1, 640 / w);
                    canvas.width = Math.round(w * scale);
                    canvas.height = Math.round(h * scale);
                    canvas.getContext('2d').drawImage(probe, 0, 0, canvas.width, canvas.height);
                    var img = new Image();
                    img.alt = '';
                    img.src = canvas.toDataURL('image/jpeg', 0.8);
                    holder.appendChild(img);
                    tile.classList.add('has-frame');
                } catch (e) { /* ignore */ }
            }
            probe.removeAttribute('src');
            probe.load();
            busy = false;
            next();
        };
        var timer = setTimeout(function () { finish(false); }, 8000);
        probe.muted = true;
        probe.playsInline = true;
        probe.preload = 'auto';
        probe.addEventListener('loadedmetadata', function () {
            probe.currentTime = Math.min(5, (probe.duration || 0) * 0.2);
        });
        probe.addEventListener('seeked', function () { finish(probe.videoWidth > 0); });
        probe.addEventListener('error', function () { finish(false); });
        probe.src = tile.dataset.hsbiVideo;
    }

    var observer = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
            if (!entry.isIntersecting) return;
            observer.unobserve(entry.target);
            queue.push(entry.target);
            next();
        });
    }, { rootMargin: '200px' });
    frames.forEach(function (tile) { observer.observe(tile); });
})();
</script>
@endif

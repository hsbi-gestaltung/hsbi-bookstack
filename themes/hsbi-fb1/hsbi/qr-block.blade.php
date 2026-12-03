{{-- Sidebar block "QR-Etikett" on page view. Only for users who may edit the page. --}}
@if($canEdit)
    <div id="hsbi-qr-label" class="mb-xl hsbi-qr-block">
        <h5>QR-Etikett</h5>
        <a href="{{ url('/qr-etikett/' . $page->id) }}" target="_blank" rel="noopener" class="hsbi-qr-preview" title="Etikett öffnen">
            {!! hsbi_qr_svg($page, 120, 0) !!}
        </a>
        <div class="icon-list text-link">
            <a href="{{ url('/qr-etikett/' . $page->id) }}" target="_blank" rel="noopener" class="icon-list-item">
                <span>@icon('print')</span>
                <span>Etikett drucken (62 × 62 mm)</span>
            </a>
            <a href="{{ url('/qr-etikett/' . $page->id . '/svg') }}" class="icon-list-item">
                <span>@icon('download')</span>
                <span>QR-Code als SVG</span>
            </a>
        </div>
        <p class="text-muted text-small hsbi-qr-note">Bleibt beim Umbenennen oder Verschieben der Seite gültig. Ziel: <span class="hsbi-qr-url">{{ url('/link/' . $page->id) }}</span></p>
    </div>
@endif

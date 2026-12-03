{{--
    HSBI Theme – Fachbereich Gestaltung (FB1)
    Overrides BookStack's colour settings with the HSBI web palette
    (CD-Manual 2023-04, Kap. 19.5/19.6) and loads the theme stylesheet.
    The colour settings in the admin UI have no effect while this theme is active.
--}}
<style id="hsbi-fb1-base">
    @font-face { font-family: "HSBI Lausanne"; font-weight: 100 450; font-style: normal;  font-display: swap; src: url("{{ url('/theme/hsbi-fb1/fonts/HSBILausanne-300.otf') }}") format("opentype"); }
    @font-face { font-family: "HSBI Lausanne"; font-weight: 100 450; font-style: italic;  font-display: swap; src: url("{{ url('/theme/hsbi-fb1/fonts/HSBILausanne-300Italic.otf') }}") format("opentype"); }
    @font-face { font-family: "HSBI Lausanne"; font-weight: 451 1000; font-style: normal; font-display: swap; src: url("{{ url('/theme/hsbi-fb1/fonts/HSBILausanne-600.otf') }}") format("opentype"); }
    @font-face { font-family: "HSBI Lausanne"; font-weight: 451 1000; font-style: italic; font-display: swap; src: url("{{ url('/theme/hsbi-fb1/fonts/HSBILausanne-600Italic.otf') }}") format("opentype"); }

    :root {
        --hsbi-black: #000000;
        --hsbi-white: #ffffff;
        --hsbi-sand: #d7d2c3;
        --hsbi-sand-light: #efece5;
        --hsbi-hover-dark: #5c4d3d;
        --hsbi-hover-light: #856b47;
        --hsbi-inactive: #555555;
        --hsbi-line: #000000;
        --hsbi-line-soft: #d7d2c3;

        --font-body: "HSBI Lausanne", Arial, sans-serif;
        --font-heading: "HSBI Lausanne", Arial, sans-serif;

        --color-primary: #000000;
        --color-primary-light: rgba(215, 210, 195, 0.45);
        --color-link: #000000;
        --color-bookshelf: #000000;
        --color-book: #000000;
        --color-chapter: #000000;
        --color-page: #000000;
        --color-page-draft: #5c4d3d;
    }
    :root.dark-mode {
        --hsbi-line: #d7d2c3;
        --hsbi-line-soft: #3a3833;
        --color-primary: #d7d2c3;
        --color-primary-light: rgba(215, 210, 195, 0.15);
        --color-link: #d7d2c3;
        --color-bookshelf: #d7d2c3;
        --color-book: #d7d2c3;
        --color-chapter: #d7d2c3;
        --color-page: #d7d2c3;
        --color-page-draft: #c8a591;
    }
</style>
{{-- Inlined: the /theme/ route serves .css as text/plain, which browsers reject as a stylesheet. --}}
<style id="hsbi-fb1-theme">
{!! file_get_contents(theme_path('public/hsbi.css')) !!}
</style>
{{-- Pass the same styles into the WYSIWYG editor iframe (TinyMCE), which only loads BookStack's own CSS. --}}
<script nonce="{{ $cspNonce ?? '' }}">
    window.addEventListener('editor-tinymce::pre-init', function (event) {
        var config = event.detail.config;
        var css = ['hsbi-fb1-base', 'hsbi-fb1-theme'].map(function (id) {
            var el = document.getElementById(id);
            return el ? el.textContent : '';
        }).join('\n');
        config.content_style = (config.content_style || '') + '\n' + css;
    });
</script>

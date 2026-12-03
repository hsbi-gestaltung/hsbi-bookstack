<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>QR-Etikett – {{ $page->name }}</title>
    <style>
        @font-face { font-family: "HSBI Lausanne"; font-weight: 100 450; font-style: normal; src: url("{{ url('/theme/hsbi-fb1/fonts/HSBILausanne-300.otf') }}") format("opentype"); }
        @font-face { font-family: "HSBI Lausanne"; font-weight: 451 1000; font-style: normal; src: url("{{ url('/theme/hsbi-fb1/fonts/HSBILausanne-600.otf') }}") format("opentype"); }

        /* Brother QL-820NWB, DK-22205 (62 mm Endlosband): ein Etikett je Seite */
        @page { size: 62mm 62mm; margin: 0; }

        * { box-sizing: border-box; }
        html, body { margin: 0; padding: 0; }
        body {
            font-family: "HSBI Lausanne", Arial, sans-serif;
            font-weight: 300;
            color: #000;
            background: #efece5;
        }

        .label {
            width: 62mm;
            height: 62mm;
            background: #fff;
            display: grid;
            grid-template-rows: 9mm 38mm 1fr;
            row-gap: 1mm;
            justify-items: center;
            align-items: center;
            padding: 2.5mm 3mm 2mm;
            overflow: hidden;
        }
        .label-title {
            width: 100%;
            text-align: center;
            font-weight: 600;
            font-size: 9pt;
            line-height: 1.1;
            overflow: hidden;
            display: -webkit-box;
            -webkit-box-orient: vertical;
            -webkit-line-clamp: 2;
            word-break: break-word;
        }
        .label-qr { width: 38mm; height: 38mm; }
        .label-qr svg { width: 100%; height: 100%; display: block; }
        .label-footer {
            width: 100%;
            text-align: center;
            font-size: 6.5pt;
            line-height: 1.2;
            align-self: end;
        }
        .label-footer strong { font-weight: 600; }

        /* Bildschirmansicht */
        .screen {
            min-height: 100vh;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            gap: 24px;
            padding: 32px 16px;
        }
        .preview { border: 1px solid #000; transform: scale(2); transform-origin: center; margin: 31mm 0; }
        .controls { display: flex; gap: 12px; flex-wrap: wrap; justify-content: center; }
        .button {
            font: inherit;
            font-size: 15px;
            padding: 9px 20px;
            border: 1px solid #d7d2c3;
            background: #d7d2c3;
            color: #000;
            text-decoration: none;
            cursor: pointer;
        }
        .button.secondary { background: #fff; border-color: #000; }
        .button:hover, .button:focus { background: #000; border-color: #000; color: #fff; }
        .hint { max-width: 440px; font-size: 14px; line-height: 1.5; text-align: center; color: #555; margin: 0; }
        .hint code { font-size: 13px; }

        @media print {
            body { background: #fff; }
            .screen { display: block; min-height: 0; padding: 0; }
            .preview { border: 0; transform: none; margin: 0; }
            .controls, .hint { display: none; }
        }
    </style>
</head>
<body>
<div class="screen">
    <div class="label preview">
        <div class="label-title">{{ $page->name }}</div>
        <div class="label-qr">{!! $qrSvg !!}</div>
        <div class="label-footer">
            @if($page->book)<strong>{{ $page->book->name }}</strong><br>@endif
            HSBI · Fachbereich Gestaltung
        </div>
    </div>

    <div class="controls">
        <button type="button" class="button" id="print-label">Etikett drucken</button>
        <a class="button secondary" href="{{ url('/qr-etikett/' . $page->id . '/svg') }}">QR-Code als SVG</a>
        <a class="button secondary" href="{{ $page->getUrl() }}">Zurück zur Seite</a>
    </div>
    <p class="hint">
        Drucker: Brother QL-820NWB mit 62-mm-Endlosband (DK-22205).
        Im Druckdialog Papierformat 62 × 62 mm, Skalierung 100 % und keine Ränder wählen.<br>
        Ziel des QR-Codes: <code>{{ $target }}</code>
    </p>
</div>
<script nonce="{{ $cspNonce ?? app(\BookStack\Util\CspService::class)->getNonce() }}">
    document.getElementById('print-label').addEventListener('click', function () { window.print(); });
</script>
</body>
</html>

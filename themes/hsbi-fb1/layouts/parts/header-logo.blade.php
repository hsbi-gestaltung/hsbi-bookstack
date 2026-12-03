{{-- HSBI Logo, Fachbereich Gestaltung. Never recolour, crop or distort (CD-Manual 3.4). --}}
<a href="{{ url('/') }}" data-shortcut="home_view" class="logo hsbi-logo" title="{{ setting('app-name') }}">
    <img class="logo-image hsbi-logo-light"
         src="{{ url('/theme/hsbi-fb1/img/HSBI_Logo_RGB_schwarz_FB1.png') }}"
         alt="Hochschule Bielefeld – Fachbereich Gestaltung">
    <img class="logo-image hsbi-logo-dark"
         src="{{ url('/theme/hsbi-fb1/img/HSBI_Logo_RGB_weiss_FB1.png') }}"
         alt="Hochschule Bielefeld – Fachbereich Gestaltung">
    @if(setting('app-name') && setting('app-name') !== 'BookStack')
        <span class="hsbi-app-name">{{ setting('app-name') }}</span>
    @endif
</a>

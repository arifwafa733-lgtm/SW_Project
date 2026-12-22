"""Professional line icons (Lucide / Feather style) and the Tisla Mobile logo.
All are inline SVG, so no internet connection or extra files are needed."""
from markupsafe import Markup

PATHS = {
    "dashboard": '<rect x="3" y="3" width="7" height="9" rx="1"/><rect x="14" y="3" width="7" height="5" rx="1"/><rect x="14" y="12" width="7" height="9" rx="1"/><rect x="3" y="16" width="7" height="5" rx="1"/>',
    "products": '<rect x="5" y="2" width="14" height="20" rx="2.5"/><path d="M12 18h.01"/>',
    "stock": '<path d="M11 21.73a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73z"/><path d="m3.3 7 8.7 5 8.7-5"/><path d="M12 22V12"/>',
    "orders": '<rect x="8" y="2" width="8" height="4" rx="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><path d="M12 11h4M12 16h4M8 11h.01M8 16h.01"/>',
    "sales": '<circle cx="8" cy="21" r="1"/><circle cx="19" cy="21" r="1"/><path d="M2.05 2.05h2l2.66 12.42a2 2 0 0 0 2 1.58h9.78a2 2 0 0 0 1.95-1.57l1.65-7.43H5.12"/>',
    "customers": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "employees": '<rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/>',
    "bell": '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>',
    "users": '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><path d="M9 12l2 2 4-4"/>',
    "logout": '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="m16 17 5-5-5-5"/><path d="M21 12H9"/>',
    "eye": '<path d="M2.06 12.35a1 1 0 0 1 0-.7 10.75 10.75 0 0 1 19.88 0 1 1 0 0 1 0 .7 10.75 10.75 0 0 1-19.88 0"/><circle cx="12" cy="12" r="3"/>',
    "alert": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4M12 17h.01"/>',
    "printer": '<path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><path d="M6 9V3a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v6"/><rect x="6" y="14" width="12" height="8" rx="1"/>',
    "user": '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
    "heart": '<path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"/>',
}


def icon(name, size=20):
    return Markup(
        f'<svg class="ico" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
        f'stroke-linejoin="round" aria-hidden="true">{PATHS[name]}</svg>')


def logo(size=44):
    """Tisla Mobile mark: a gold rounded badge with a sweeping 'T'."""
    return Markup(
        f'<svg class="logo" width="{size}" height="{size}" viewBox="0 0 64 64" role="img" aria-label="Tisla Mobile">'
        '<defs><linearGradient id="tl" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#ffd27a"/><stop offset="1" stop-color="#f59e0b"/></linearGradient></defs>'
        '<rect width="64" height="64" rx="16" fill="url(#tl)"/>'
        '<path d="M10 22 Q32 10 54 22" fill="none" stroke="#1e3a8a" stroke-width="5" stroke-linecap="round"/>'
        '<path d="M28.5 21 H35.5 V46 L32 52 L28.5 46 Z" fill="#1e3a8a"/>'
        '<path d="M17 28.5 Q32 21 47 28.5" fill="none" stroke="#1e3a8a" stroke-width="3" stroke-linecap="round" opacity=".75"/>'
        '</svg>')


def _phone(uid):
    """A realistic grey-scale iPhone (metal frame, glass, dynamic island, lock screen)."""
    return (
        '<svg class="bg-phone" viewBox="0 0 240 480" aria-hidden="true">'
        '<defs>'
        f'<linearGradient id="fr{uid}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f4f4f4"/><stop offset=".5" stop-color="#b9b9b9"/><stop offset="1" stop-color="#ececec"/></linearGradient>'
        f'<linearGradient id="sc{uid}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#d9d9d9"/><stop offset="1" stop-color="#9c9c9c"/></linearGradient>'
        f'<linearGradient id="gl{uid}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".55"/><stop offset=".45" stop-color="#fff" stop-opacity="0"/></linearGradient>'
        '</defs>'
        '<rect x="0" y="112" width="5" height="26" rx="2" fill="#a9a9a9"/>'
        '<rect x="0" y="152" width="5" height="48" rx="2" fill="#a9a9a9"/>'
        '<rect x="0" y="208" width="5" height="48" rx="2" fill="#a9a9a9"/>'
        '<rect x="235" y="170" width="5" height="76" rx="2" fill="#a9a9a9"/>'
        f'<rect x="3" y="3" width="234" height="474" rx="44" fill="url(#fr{uid})" stroke="#a5a5a5" stroke-width="2"/>'
        '<rect x="10" y="10" width="220" height="460" rx="38" fill="#1b1b1b"/>'
        f'<rect x="15" y="15" width="210" height="450" rx="33" fill="url(#sc{uid})"/>'
        '<circle cx="165" cy="330" r="95" fill="#fff" opacity=".13"/>'
        '<circle cx="60" cy="400" r="70" fill="#000" opacity=".08"/>'
        '<text x="120" y="108" text-anchor="middle" font-size="58" font-weight="300" fill="#f7f7f7" font-family="Segoe UI,Arial,sans-serif">9:41</text>'
        '<text x="120" y="74" text-anchor="middle" font-size="13" fill="#f0f0f0" font-family="Segoe UI,Arial,sans-serif">Friday, 18 December</text>'
        '<rect x="88" y="26" width="64" height="20" rx="10" fill="#0d0d0d"/>'
        '<circle cx="142" cy="36" r="4" fill="#2a2a2a"/>'
        '<rect x="88" y="444" width="64" height="5" rx="2.5" fill="#f3f3f3" opacity=".85"/>'
        f'<rect x="15" y="15" width="210" height="450" rx="33" fill="url(#gl{uid})"/>'
        '</svg>')


def phones():
    """Tilted grey phones, one below the other, as a calm background."""
    return Markup('<div class="bg-phones no-print" aria-hidden="true">' + _phone(1) + _phone(2) + _phone(3) + '</div>')


def hero_phones():
    """Phones for the right side of the dashboard welcome banner."""
    return Markup(_phone(4) + _phone(5) + _phone(6))

"""Accessibility checks for a Soft's [theme] table (see docs/DESIGN-SYSTEM.md)."""
import re

LIGHT_SURFACE, DARK_SURFACE, DARK_INK = '#FFFFFF', '#161B22', '#0E1116'
MINIMUM = 4.5

def _rgb(value):
    value = value.strip()
    if not re.fullmatch(r'#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})', value): return None
    h = value[1:]
    if len(h) == 3: h = ''.join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))

def _luminance(rgb):
    lin = [c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4 for c in rgb]
    return .2126 * lin[0] + .7152 * lin[1] + .0722 * lin[2]

def contrast(a, b):
    """WCAG contrast ratio between two #hex colors, or None if either is not a hex color."""
    ra, rb = _rgb(a), _rgb(b)
    if ra is None or rb is None: return None
    hi, lo = sorted((_luminance(ra), _luminance(rb)), reverse=True)
    return (hi + .05) / (lo + .05)

def lint_theme(theme):
    """Return a list of human-readable problems; empty means the theme is accessible."""
    problems = []
    brand = theme.get('brand', theme.get('primary'))
    if isinstance(brand, str):
        ratio = contrast(brand, LIGHT_SURFACE)
        if ratio is not None and ratio < MINIMUM:
            problems.append(f'brand {brand}: white text on it has contrast {ratio:.2f}:1, need at least {MINIMUM}:1 (pick a darker brand color)')
    dark = theme.get('brand_dark')
    if isinstance(dark, str):
        on_surface, with_ink = contrast(dark, DARK_SURFACE), contrast(dark, DARK_INK)
        if on_surface is not None and on_surface < MINIMUM:
            problems.append(f'brand_dark {dark}: contrast {on_surface:.2f}:1 on the dark surface, need at least {MINIMUM}:1 (pick a lighter color)')
        if with_ink is not None and with_ink < MINIMUM:
            problems.append(f'brand_dark {dark}: dark text on it has contrast {with_ink:.2f}:1, need at least {MINIMUM}:1')
    return problems

"""Portable SVG resilience badge."""


def make_badge(score: float, mode: str) -> str:
    """Return an SVG badge that clearly labels the run mode."""
    bounded = max(0, min(100, int(score)))
    color = "#4c1" if bounded >= 80 else "#dfb317" if bounded >= 50 else "#e05d44"
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="210" height="20" role="img">'
        '<rect width="210" height="20" rx="3" fill="#555"/>'
        f'<path fill="{color}" d="M130 0h80v20h-80z"/>'
        '<text x="8" y="14" fill="#fff" font-family="Verdana" font-size="11">'
        'Kintsugi resilience</text><text x="138" y="14" fill="#fff" '
        f'font-family="Verdana" font-size="11">{bounded} {mode}</text></svg>'
    )

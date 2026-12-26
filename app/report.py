"""Generate the README figure from the same package as the dashboard."""

from pathlib import Path


def figure(data):
    plans = data["plans"]
    test = data["metrics"]["diagnostics"]["boost"]["test"]
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="398" viewBox="0 0 1040 398">',
        '<title>Arbitrage entre couverture, distance et erreurs de prévision</title>',
        '<rect width="1040" height="398" rx="20" fill="#103638"/>',
        '<g font-family="Arial, sans-serif" fill="#fff">',
        '<path d="M518 30 V368" stroke="#416163"/>',
    ]

    def label(x, y, value, size=16, fill="#ffffff", weight=400):
        out.append(f'<text x="{x}" y="{y}" font-weight="{weight}" '
                   f'font-size="{size}" fill="{fill}">{value}</text>')

    def bar(x, y, width, color):
        out.append(f'<rect x="{x}" y="{y}" width="{width:.1f}" height="13" '
                   f'rx="4" fill="{color}"/>')

    mint, peach, muted = "#87ecc0", "#ffba89", "#c5dcd5"
    label(32, 43, "Stations desservies", 24, weight=700)
    label(32, 72, "25 déc. 2026 · sans plafond de trajets", 16, muted)
    label(32, 111, "Rayon", 15, muted)
    label(125, 111, "Sur 107 cibles", 15, mint)
    label(394, 111, "Distance", 15, muted)
    for i, (radius, plan) in enumerate(plans.items()):
        y = 149 + i * 41
        n = len(plan["moves"])
        metres = sum(m["m"] for m in plan["moves"])
        label(32, y, f"{int(radius)/1000:g} km".replace(".", ","))
        bar(125, y - 12, 195, "#365c58")
        bar(125, y - 12, 195 * n / plan["targets"], mint)
        label(334, y, n, 17, mint, 700)
        label(394, y, f"{metres/1000:.1f} km".replace(".", ","))
    label(32, 362, "Somme des distances directes entre stations.", 15, muted)
    label(550, 43, "Quel seuil pour le boosting ?", 24, weight=700)
    label(550, 72, "23–24 déc. 2026 · 2 018 pénuries observées", 16, muted)
    label(550, 111, "Seuil", 15, muted)
    label(646, 111, "Pénuries manquées", 15, peach)
    label(842, 111, "Fausses alertes", 15, mint)
    for i, cutoff in enumerate(["10", "20", "30", "40", "50"]):
        y = 149 + i * 41
        label(550, y, cutoff + " %")
        for key, x, color in [("fn", 646, peach), ("fp", 842, mint)]:
            v = test[cutoff][key]
            bar(x, y - 12, 110 * v / 3000, color)
            label(x + 118, y, v, 16, color, 700)
    label(550, 362, "Même échelle pour les deux types d’erreur.", 15, muted)
    return "\n".join(out + ["</g></svg>", ""])


def save_report(data):
    Path("docs/results.svg").write_text(figure(data), encoding="utf8")

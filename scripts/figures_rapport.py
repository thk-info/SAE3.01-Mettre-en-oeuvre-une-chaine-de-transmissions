#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Génère les schémas explicatifs du rapport (chaîne de transmission, trame EV1527).
Sortie : captures/images/schema_chaine.png et schema_trame_ev1527.png
Usage : python scripts/figures_rapport.py
"""
import pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT = pathlib.Path(__file__).resolve().parents[1]
IMG = ROOT / "captures" / "images"
IMG.mkdir(parents=True, exist_ok=True)

BLEU = "#1F4E79"
BLEU2 = "#2E74B5"
GRIS = "#D9E2F3"
VERT = "#2E7D32"


# ----------------------------------------------------------------------
# 1) Schéma de la chaîne de transmission (blocs + flèches)
# ----------------------------------------------------------------------
def schema_chaine():
    fig, ax = plt.subplots(figsize=(11, 4.2))
    ax.set_xlim(0, 11); ax.set_ylim(0, 4.2); ax.axis("off")

    def box(x, y, w, h, texte, fill, fg="white"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.04,rounding_size=0.12",
                                    linewidth=1.4, edgecolor=BLEU, facecolor=fill))
        ax.text(x + w / 2, y + h / 2, texte, ha="center", va="center",
                fontsize=9.5, color=fg, weight="bold", wrap=True)

    def fleche(x1, y1, x2, y2, texte=None, color=BLEU2):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=16,
                                     linewidth=1.8, color=color))
        if texte:
            ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.18, texte, ha="center", va="bottom",
                    fontsize=8, color=color, style="italic")

    # Rangée du haut : réception / décodage
    box(0.2, 2.6, 2.0, 1.1, "Télécommande\nEV1527", BLEU)
    box(3.0, 2.6, 2.0, 1.1, "ADALM Pluto\n(réception)", BLEU2)
    box(5.8, 2.6, 2.3, 1.1, "GNU Radio\ndécodage", BLEU2)
    box(8.8, 2.6, 2.0, 1.1, "Trame\n0xE6CFC", VERT)
    fleche(2.2, 3.15, 3.0, 3.15, "OOK")
    fleche(5.0, 3.15, 5.8, 3.15, "I/Q")
    fleche(8.1, 3.15, 8.8, 3.15, "bits")

    # Rangée du bas : encodage / émission / relais
    box(8.8, 0.3, 2.0, 1.1, "Encodeur\n(trame OOK)", BLEU2)
    box(5.8, 0.3, 2.3, 1.1, "ADALM Pluto\n(émission)", BLEU2)
    box(3.0, 0.3, 2.0, 1.1, "Récepteur\nKR1204B", BLEU)
    box(0.2, 0.3, 2.0, 1.1, "Relais\n(commandé)", VERT)
    # descente trame -> encodeur
    fleche(9.8, 2.6, 9.8, 1.4, color=BLEU2)
    fleche(8.8, 0.85, 8.1, 0.85, "OOK")
    fleche(5.8, 0.85, 5.0, 0.85, "RF")
    fleche(3.0, 0.85, 2.2, 0.85)

    ax.text(5.5, 4.0, "Reverse engineering : réception → décodage → ré-émission → commande du relais",
            ha="center", va="center", fontsize=10.5, color=BLEU, weight="bold")
    plt.tight_layout()
    plt.savefig(IMG / "schema_chaine.png", dpi=130, bbox_inches="tight")
    plt.close()


# ----------------------------------------------------------------------
# 2) Chronogramme de la trame EV1527 (préambule, bit 1, bit 0)
# ----------------------------------------------------------------------
def schema_trame():
    fig, ax = plt.subplots(figsize=(11, 3.4))
    te = 1.0
    t, y = [0.0], [0.0]

    def ajoute(n_high, n_low):
        x = t[-1]
        t.extend([x, x + n_high * te, x + n_high * te, x + n_high * te + n_low * te])
        y.extend([1, 1, 0, 0])

    # préambule : 1 Te haut + 7 Te bas (31 Te réel, tronqué pour la lisibilité)
    ajoute(1, 7)
    x_pre = t[-1]
    # bit 1 : 3 Te haut / 1 Te bas
    ajoute(3, 1)
    x_b1 = t[-1]
    # bit 0 : 1 Te haut / 3 Te bas
    ajoute(1, 3)
    x_b0 = t[-1]
    # bit 1 encore
    ajoute(3, 1)

    ax.plot(t, y, color=BLEU, linewidth=2.2, drawstyle="steps-post" if False else "default")
    ax.fill_between(t, y, step=None, alpha=0.12, color=BLEU2)
    ax.set_ylim(-0.85, 1.7); ax.set_xlim(0, t[-1])
    ax.set_yticks([0, 1]); ax.set_yticklabels(["OFF\n(0)", "ON\n(1)"])
    ax.set_xticks([])
    for spine in ("top", "right", "bottom"):
        ax.spines[spine].set_visible(False)

    def accolade(x0, x1, texte, color=BLEU):
        ax.annotate("", xy=(x0, -0.35), xytext=(x1, -0.35),
                    arrowprops=dict(arrowstyle="<->", color=color, lw=1.3))
        ax.text((x0 + x1) / 2, -0.52, texte, ha="center", va="top", fontsize=8.5, color=color)

    accolade(0, x_pre, "Préambule\n1 Te haut + 31 Te bas", BLEU)
    accolade(x_pre, x_b1, "bit « 1 »\n3 Te haut / 1 Te bas", VERT)
    accolade(x_b1, x_b0, "bit « 0 »\n1 Te haut / 3 Te bas", "#B5651D")
    accolade(x_b0, t[-1], "bit « 1 »", VERT)

    # repère d'un Te
    ax.annotate("", xy=(x_pre, 1.45), xytext=(x_pre + 1, 1.45),
                arrowprops=dict(arrowstyle="<->", color="grey", lw=1.1))
    ax.text(x_pre + 0.5, 1.52, "1 Te", ha="center", va="bottom", fontsize=8, color="grey")

    ax.set_title("Structure d'une trame EV1527 — codage par largeur d'impulsion (Te ≈ 325 µs)",
                 fontsize=11.5, color=BLEU, weight="bold")
    plt.tight_layout()
    plt.savefig(IMG / "schema_trame_ev1527.png", dpi=130, bbox_inches="tight")
    plt.close()


if __name__ == "__main__":
    schema_chaine()
    schema_trame()
    print("Schemas generes dans", IMG)

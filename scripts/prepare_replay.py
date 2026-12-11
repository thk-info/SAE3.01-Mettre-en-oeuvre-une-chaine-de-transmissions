#!/usr/bin/env python3
"""
SAÉ 3.01 - Étape 4 : préparation du fichier de REPLAY.

La capture d'origine (captures/telecommande_200ksps_ref.cf32) est à 200 kS/s,
mais l'ADALM Pluto en émission ne descend pas sous ~521 kS/s. On sur-échantillonne
donc la capture d'un facteur 10 (200 kS/s -> 2 MS/s) pour pouvoir la rejouer avec
le MÊME flowgraph d'émission que l'étape 3 (emission_433.grc, samp_rate = 2 MS/s),
sans toucher à la cadence du Pluto.

Comme le signal est de l'OOK (enveloppe 0/1), un maintien d'ordre zéro (chaque
échantillon répété 10 fois) préserve exactement les durées Te : c'est donc bien la
MÊME trame, rejouée telle quelle, juste ré-échantillonnée.

Usage :
    python scripts/prepare_replay.py
    python scripts/prepare_replay.py --in captures/autre.cf32 --factor 10
Puis dans emission_433.grc : tx_file = "../captures/replay_telecommande_2Msps.cf32"
(laisser samp_rate = 2e6) et lancer (F6).
"""
import argparse
import pathlib

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser(description="Sur-échantillonne une capture OOK pour le replay Pluto")
    ap.add_argument("--in", dest="src", default="captures/decodage/telecommande_200ksps_ref.cf32",
                    help="capture d'entrée (.cf32 complex64)")
    ap.add_argument("--factor", type=int, default=10, help="facteur de sur-échantillonnage (200k -> 2M = 10)")
    ap.add_argument("--out", default="captures/encodage/replay_telecommande_2Msps.cf32", help="fichier .cf32 de sortie")
    a = ap.parse_args()

    src = pathlib.Path(a.src)
    if not src.is_absolute():
        src = ROOT / src
    iq = np.fromfile(src, dtype=np.complex64)
    if iq.size == 0:
        raise SystemExit(f"Capture vide ou introuvable : {src}")

    # Maintien d'ordre zéro : chaque échantillon répété `factor` fois.
    # Pour de l'OOK (0/1) cela préserve exactement les durées -> même trame.
    iq_up = np.repeat(iq, a.factor).astype(np.complex64)

    out = pathlib.Path(a.out)
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    iq_up.tofile(out)

    fs_out = 200e3 * a.factor
    print(f"Entrée  : {src}  ({iq.size} éch. @ 200 kS/s, {iq.size/200e3*1e3:.0f} ms)")
    print(f"Sortie  : {out}  ({iq_up.size} éch. @ {fs_out/1e6:.1f} MS/s)")
    print(f"Replay  : Replay.grc, tx_file = \"../captures/encodage/{out.name}\", samp_rate = {fs_out/1e6:.0f}e6")

    # --- Vérif : re-décodage de la version sur-échantillonnée ---
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    from decode_ook import otsu_threshold, runs, estimate_te, split_frames, decode_frame
    b = (np.abs(iq_up) > otsu_threshold(np.abs(iq_up))).astype(np.int8)
    rl = runs(b, fs_out)
    te = estimate_te(rl)
    frames = split_frames(rl, te)
    dec = [decode_frame(f, te)[:24] for f in frames if len(decode_frame(f, te)) >= 24]
    adrs = {d[:20] for d in dec}
    print(f"Auto-vérif : {len(dec)} trames, Te={te:.0f} µs, adresse(s) {[hex(int(a,2)) for a in adrs]}")


if __name__ == "__main__":
    main()

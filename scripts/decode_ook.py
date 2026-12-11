#!/usr/bin/env python3
"""
SAÉ 3.01 - Étape 2 : décodage d'une trame ASK/OOK capturée à 433 MHz.

Chaîne de traitement :
  fichier IQ .cf32  ->  enveloppe |I+jQ|  ->  filtrage  ->  seuillage (Otsu)
  ->  mesure des largeurs d'impulsions (ON/OFF)  ->  découpage en trames
  (séparées par le long silence du préambule)  ->  classification PWM des
  symboles  ->  bits  ->  champs EV1527 (préambule / 20 bits adresse / 4 bits data).

Le codage EV1527 (datasheet Silvan) :
  - unité de temps Te (= période oscillateur) ;
  - préambule : 1 Te haut  + 31 Te bas  (le long silence qui sépare les trames) ;
  - bit « 0 » : 1 Te haut + 3 Te bas ;
  - bit « 1 » : 3 Te haut + 1 Te bas ;
  - 24 bits utiles = 20 bits d'adresse (C0..C19) + 4 bits data (D0..D3).
Un bit occupe donc toujours 4 Te : on reconnaît un 1 ou un 0 au rapport
cyclique (haut long / haut court), ce qui rend le décodage insensible aux
petites dérives de Te d'une télécommande à l'autre.

Usage :
    python scripts/decode_ook.py captures/telecommande_boutonA_1000ksps.cf32
    python scripts/decode_ook.py <fichier.cf32> --fs 1e6 --plot
"""
import argparse
import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]


def envelope(iq, fs, smooth_us=30.0):
    """Enveloppe OOK : module du signal, débarrassé de la composante continue
    (raie DC du Pluto) puis lissé par moyenne glissante de `smooth_us`."""
    dc = np.convolve(iq, np.ones(2000) / 2000, "same")  # ~2 ms : suit la DC, pas l'OOK
    mag = np.abs(iq - dc)
    w = max(1, int(fs * smooth_us * 1e-6))
    return np.convolve(mag, np.ones(w) / w, "same")


def otsu_threshold(v, bins=256):
    """Seuil d'Otsu : sépare « porteuse ON » / « OFF » en maximisant la variance
    inter-classes de l'histogramme de l'enveloppe (aucune valeur à régler à la main)."""
    h, edges = np.histogram(v, bins=bins)
    h = h.astype(float)
    centers = (edges[:-1] + edges[1:]) / 2
    w0 = np.cumsum(h)
    w1 = np.cumsum(h[::-1])[::-1]
    m0 = np.cumsum(h * centers) / np.maximum(w0, 1)
    m1 = (np.cumsum((h * centers)[::-1]) / np.maximum(w1[::-1], 1))[::-1]
    inter = w0[:-1] * w1[1:] * (m0[:-1] - m1[1:]) ** 2
    return centers[np.argmax(inter)]


def runs(binary, fs):
    """Liste des (niveau, durée_us) des plages consécutives à 0 ou 1."""
    change = np.diff(binary).nonzero()[0] + 1
    bounds = np.concatenate(([0], change, [len(binary)]))
    out = []
    for a, b in zip(bounds[:-1], bounds[1:]):
        out.append((int(binary[a]), (b - a) / fs * 1e6))
    return out


def estimate_te(rl):
    """Estime Te : la plus petite durée d'impulsion ON récurrente (l'unité 1 Te)."""
    highs = np.array([d for lv, d in rl if lv == 1 and 50 < d < 5000])
    if len(highs) < 5:
        return None
    short = highs[highs < np.percentile(highs, 50)]
    if len(short) == 0:                      # cas d'un signal parfait (toutes les
        short = highs[highs <= np.min(highs) * 1.5]   # impulsions courtes identiques)
    return float(np.median(short))


def split_frames(rl, te, gap_factor=8):
    """Découpe en trames : un silence (niveau 0) plus long que gap_factor*Te
    correspond au préambule EV1527 (31 Te bas) et marque une frontière."""
    frames, cur = [], []
    for lv, d in rl:
        if lv == 0 and d > gap_factor * te:
            if cur:
                frames.append(cur)
                cur = []
        else:
            cur.append((lv, d))
    if cur:
        frames.append(cur)
    return [f for f in frames if len(f) >= 8]


def decode_frame(frame, te):
    """Un bit EV1527 = un couple (ON, OFF) de 4 Te : ON long => 1, ON court => 0."""
    bits = ""
    i = 0
    while i + 1 < len(frame):
        (lv_h, d_h), (lv_l, d_l) = frame[i], frame[i + 1]
        if lv_h != 1 or lv_l != 0:
            i += 1
            continue
        ratio = d_h / (d_h + d_l)       # ~0.75 pour un 1, ~0.25 pour un 0
        bits += "1" if ratio > 0.5 else "0"
        i += 2
    return bits


def main():
    ap = argparse.ArgumentParser(description="Décodeur ASK/OOK (EV1527) pour la SAÉ 3.01")
    ap.add_argument("file", help="capture IQ .cf32 (complex64)")
    ap.add_argument("--fs", type=float, default=None, help="fréquence d'échantillonnage (Hz)")
    ap.add_argument("--smooth-us", type=float, default=30.0)
    ap.add_argument("--plot", action="store_true", help="enregistre un chronogramme PNG")
    a = ap.parse_args()

    path = pathlib.Path(a.file)
    if not path.is_absolute():
        path = ROOT / path
    iq = np.fromfile(path, np.complex64)

    fs = a.fs
    meta = path.with_suffix(".json")
    if fs is None and meta.exists():
        fs = json.loads(meta.read_text(encoding="utf-8")).get("sample_rate_hz")
    if fs is None:
        sys.exit("fréquence d'échantillonnage inconnue : préciser --fs")

    env = envelope(iq, fs, a.smooth_us)
    thr = otsu_threshold(env)
    b = (env > thr).astype(np.int8)
    rl = runs(b, fs)
    te = estimate_te(rl)
    if te is None:
        sys.exit("Aucune impulsion exploitable : capture trop faible (rapprocher la télécommande / augmenter le gain).")

    frames = split_frames(rl, te)
    print(f"Fichier        : {path.name}")
    print(f"Échantillons   : {len(iq)}  ({len(iq)/fs*1e3:.0f} ms à {fs/1e6:.3f} MS/s)")
    print(f"Seuil Otsu     : {thr:.4f}")
    print(f"Te estimé      : {te:.0f} µs   (débit ≈ {1e6/(4*te):.0f} bit/s, 1 bit = 4 Te)")
    print(f"Trames trouvées: {len(frames)}")

    from collections import Counter
    decoded = [decode_frame(f, te) for f in frames]
    full = [d for d in decoded if len(d) >= 24]
    print(f"Trames ≥24 bits: {len(full)}")

    if full:
        trimmed = [d[:24] for d in full]
        best, count = Counter(trimmed).most_common(1)[0]
        addr, data = best[:20], best[20:]
        print("\n=== Trame EV1527 décodée (la plus fréquente) ===")
        print(f"  Occurrences : {count}/{len(full)} trames complètes")
        print(f"  24 bits     : {best}")
        print(f"  Adresse C0..C19 (20 b) : {addr}  = 0x{int(addr,2):05X}")
        print(f"  Data   D0..D3   (4 b)  : {data}  = 0x{int(data,2):X}  (boutons K3K2K1K0)")
    else:
        print("\nAucune trame complète de 24 bits décodée.")
        for i, d in enumerate(decoded[:6]):
            print(f"  trame #{i}: {len(d)} bits  {d}")

    if a.plot:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        t = np.arange(len(env)) / fs * 1e3
        on = np.flatnonzero(b)
        if len(on):
            c = (on[0] + on[-1]) // 2
            half = int(fs * 0.035)
            s = slice(max(0, c - half), c + half)
            fig, ax = plt.subplots(2, 1, figsize=(14, 6), sharex=True)
            ax[0].plot(t[s], env[s], lw=0.6)
            ax[0].axhline(thr, color="r", ls="--", lw=0.8, label=f"seuil Otsu {thr:.3f}")
            ax[0].set_ylabel("enveloppe"); ax[0].legend(); ax[0].set_title(f"{path.name} — Te≈{te:.0f} µs")
            ax[1].plot(t[s], b[s], lw=0.8, color="k"); ax[1].set_ylabel("ON/OFF")
            ax[1].set_xlabel("temps (ms)")
            out = ROOT / "captures" / "images" / (path.stem + "_chrono.png")
            out.parent.mkdir(parents=True, exist_ok=True)
            plt.tight_layout(); plt.savefig(out, dpi=90)
            print(f"\nChronogramme : {out}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
SAÉ 3.01 - Étape 3 : encodage d'une trame ASK/OOK EV1527.

Génère le signal en bande de base (enveloppe OOK, fichier .cf32 complex64) qui,
émis par l'ADALM Pluto accordé sur 433,92 MHz, reproduit la trame de la
télécommande et commande le relais.

Structure d'une trame EV1527 (datasheet Silvan, timings mesurés Te = 325 µs) :
    préambule : 1 Te haut + 31 Te bas   (impulsion courte puis long silence de sync)
    24 bits   : bit « 1 » = 3 Te haut / 1 Te bas
                bit « 0 » = 1 Te haut / 3 Te bas
    24 bits = 20 bits d'adresse (C0..C19) + 4 bits data (D0..D3, one-hot = bouton)
La trame est répétée (comme une vraie télécommande maintenue appuyée).

Le fichier produit est une enveloppe réelle (0/1) portée en complexe : émis par le
Pluto à fc = 433,92 MHz, cela donne exactement de l'OOK (porteuse présente/absente).

Usage :
    python scripts/encode_ev1527.py --auto                      # AUTO : decode record.cf32 et encode CETTE trame
    python scripts/encode_ev1527.py --data 1000                 # bouton capturé (K3)
    python scripts/encode_ev1527.py --addr 0xE6CFC --data 0001 --repeat 12
    python scripts/encode_ev1527.py --data 1000 --out captures/tx_boutonA.cf32
Puis émettre avec gnuradio/Encodage.grc (ou Replay.grc pour rejouer la capture).

Mode --auto : après un passage de gnuradio/Décodage.grc (qui enregistre
captures/decodage/record.cf32), cette commande décode l'enregistrement et encode
automatiquement la trame reçue — plus besoin de recopier l'adresse à la main.
"""
import argparse
import json
import pathlib

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "config" / "params.json").read_text(encoding="utf-8"))


def build_envelope(addr_bits, data_bits, te_samples, repeat):
    """Construit l'enveloppe OOK (0/1) d'une trame EV1527 répétée `repeat` fois."""
    def pulse(n_high, n_low):
        return [1.0] * (n_high * te_samples) + [0.0] * (n_low * te_samples)

    bits = addr_bits + data_bits
    frame = pulse(1, 31)                         # préambule : 1 Te haut, 31 Te bas
    for b in bits:
        frame += pulse(3, 1) if b == "1" else pulse(1, 3)
    return np.asarray(frame * repeat, dtype=np.float32)


def decode_record(path, fs):
    """Décode un enregistrement .cf32 (le record.cf32 produit par Décodage.grc) et
    renvoie (trame EV1527 majoritaire sur 24 bits, Te mesuré en µs), ou (None, None).
    Sert au mode --auto : on réutilise la trame ET le Te réellement reçus — ce qui
    rend l'outil valable pour N'IMPORTE QUELLE télécommande EV1527, pas seulement la nôtre."""
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    from decode_ook import envelope, otsu_threshold, runs, estimate_te, split_frames, decode_frame

    iq = np.fromfile(path, dtype=np.complex64)
    if iq.size == 0:
        raise SystemExit(f"Enregistrement vide ou introuvable : {path}")
    env = envelope(iq, fs)
    b = (env > otsu_threshold(env)).astype(np.int8)
    rl = runs(b, fs)
    te = estimate_te(rl)
    if not te:
        return None, None
    frames = split_frames(rl, te)
    decs = [decode_frame(f, te)[:24] for f in frames if len(decode_frame(f, te)) >= 24]
    if not decs:
        return None, None
    vals, cnts = np.unique(decs, return_counts=True)   # vote majoritaire
    return str(vals[np.argmax(cnts)]), float(te)


def main():
    ap = argparse.ArgumentParser(description="Encodeur trame EV1527 -> fichier OOK .cf32")
    tc = CFG["telecommande"]
    ap.add_argument("--addr", default=tc["adresse_hex"], help="adresse 20 bits (hex, ex 0xE6CFC)")
    ap.add_argument("--data", default="1000", help="4 bits data one-hot (ex 1000, 0100, 0010, 0001)")
    ap.add_argument("--rate", type=float, default=CFG["rf"]["sample_rate_hz"], help="fs (Hz)")
    ap.add_argument("--te-us", type=float, default=CFG["ook"]["te_us"], help="unité de temps Te (µs)")
    ap.add_argument("--repeat", type=int, default=CFG["ook"]["repeat"], help="répétitions de la trame")
    ap.add_argument("--offset", type=float, default=0.0, help="décalage porteuse (Hz), 0 = OOK à fc")
    ap.add_argument("--out", default=None, help="fichier .cf32 de sortie")
    ap.add_argument("--auto", nargs="?", const=str(ROOT / "captures" / "decodage" / "record.cf32"),
                    default=None, metavar="RECORD.cf32",
                    help="decode l'enregistrement (record.cf32 par defaut) et encode CETTE trame, "
                         "sans recopier l'adresse")
    ap.add_argument("--auto-fs", type=float, default=CFG["rf"]["sample_rate_hz"] / CFG["rf"]["decimation"],
                    help="fs de l'enregistrement a decoder en --auto (defaut 200 kS/s)")
    a = ap.parse_args()

    if a.auto:
        best, te_mesure = decode_record(a.auto, a.auto_fs)
        if not best:
            raise SystemExit("Aucune trame EV1527 trouvee dans l'enregistrement. "
                             "Relance Decodage.grc et appuie bien sur le bouton pendant la capture.")
        addr_bits, data_bits = best[:20], best[20:24]
        addr = int(addr_bits, 2)
        a.te_us = round(te_mesure)   # reemet au Te REEL mesure (marche pour toute telecommande)
        print(f"[auto] trame decodee depuis {a.auto}")
        print(f"[auto] -> adresse 0x{addr:05X} ({addr_bits}) + data {data_bits} | Te mesure = {te_mesure:.0f} us")
    else:
        addr = int(a.addr, 16)
        addr_bits = format(addr, "020b")
        data_bits = a.data.strip()
    assert len(addr_bits) == 20 and len(data_bits) == 4, "adresse 20 bits + data 4 bits requis"

    te_samples = int(round(a.te_us * 1e-6 * a.rate))
    env = build_envelope(addr_bits, data_bits, te_samples, a.repeat)

    iq = env.astype(np.complex64)
    if a.offset:                                  # OOK portée à +offset (évite la fuite d'OL)
        t = np.arange(len(env)) / a.rate
        iq = (env * np.exp(2j * np.pi * a.offset * t)).astype(np.complex64)

    out = pathlib.Path(a.out) if a.out else ROOT / "captures" / "encodage" / f"tx_{addr:05X}_{data_bits}.cf32"
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    iq.tofile(out)

    # Copie vers un nom FIXE que Encodage.grc lit toujours : plus besoin de
    # changer `tx_file` dans le flowgraph, quel que soit le bouton encodé.
    fixe = ROOT / "captures" / "encodage" / "trame_a_emettre.cf32"
    if out.resolve() != fixe.resolve():
        iq.tofile(fixe)

    dur_ms = len(env) / a.rate * 1e3
    print(f"Trame EV1527 : adresse 0x{addr:05X} ({addr_bits}) + data {data_bits}")
    print(f"Te = {a.te_us:.0f} µs = {te_samples} éch.  |  fs = {a.rate/1e6:.3f} MS/s  |  offset = {a.offset/1e3:.0f} kHz")
    print(f"{a.repeat} trames, durée {dur_ms:.0f} ms, {len(env)} échantillons")
    print(f"Fichier : {out}")
    print(f"Pret a emettre : {fixe}  (Encodage.grc lit ce fichier)")

    # --- Vérification par retro-décodage (round-trip) ---
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    from decode_ook import otsu_threshold, runs, estimate_te, split_frames, decode_frame
    b = (np.abs(iq) > otsu_threshold(np.abs(iq))).astype(np.int8)
    rl = runs(b, a.rate)
    te = estimate_te(rl)
    frames = split_frames(rl, te)
    dec = [decode_frame(f, te)[:24] for f in frames if len(decode_frame(f, te)) >= 24]
    ok = dec and all(d == addr_bits + data_bits for d in dec)
    print(f"Auto-vérif : {len(dec)} trames redécodées, Te={te:.0f} µs -> "
          + ("OK, identiques à la consigne" if ok else f"ATTENTION : {set(dec)}"))


if __name__ == "__main__":
    main()

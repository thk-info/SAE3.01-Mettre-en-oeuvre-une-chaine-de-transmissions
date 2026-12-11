# SAÉ 3.01 — Reverse engineering d'une télécommande 433 MHz (ASK/OOK)

BUT R&T 2ᵉ année — IUT de Valence — 2026-2027.

Objectif : capturer la trame d'une télécommande 433,92 MHz, la **décoder** (EV1527), la **ré-encoder** et
l'**émettre** avec un ADALM Pluto pour commander le récepteur relais QIACHIP KR1204B, puis la **rejouer**
(replay).

**État : étapes 2, 3 et 4 terminées et validées** (relais commandé). Méthode vérifiée sur **2 télécommandes**
(0xE6CFC à Te = 325 µs et 0x893F1 à Te = 175 µs) → le décodage/encodage marche pour n'importe quelle
télécommande EV1527, pas une seule.

## Arborescence

```
SAE/
├── config/params.json         paramètres mesurés (fréquence, Te, adresse, codes boutons)
├── gnuradio/
│   ├── Décodage.grc           RX direct Pluto : enveloppe live + enregistrement + décodage EV1527
│   ├── Encodage.grc           émission de la trame re-fabriquée (étape 3)
│   └── Replay.grc             émission de la capture rejouée (étape 4)
├── scripts/                   voir scripts/README.md pour le détail et les commandes
│   ├── decode_ook.py          décodeur (enveloppe → Otsu → Te → bits → adresse/data)
│   ├── encode_ev1527.py       encodeur (--auto : décode record.cf32 et ré-encode au Te mesuré)
│   ├── prepare_replay.py      sur-échantillonne ×10 une capture pour le replay
│   ├── capture_pluto.py       capture IQ via pyadi-iio (alternative à Décodage.grc)
│   └── figures_rapport.py     génère les schémas du rapport
├── captures/
│   ├── images/                figures et captures d'écran (.png)
│   ├── decodage/              signaux REÇUS (.cf32) : record.cf32, ..._ref.cf32
│   └── encodage/              trames à ÉMETTRE : trame_a_emettre.cf32, tx_*.cf32, replay_*.cf32
├── docs/                      notes de travail 01 à 05 (dont 05 = explication des flowgraphs)
└── rapport/
    ├── Rapport_SAE301.docx    rapport final (~20 p)
    └── generate_rapport.py    générateur du rapport (python-docx)
```

## Installation (Windows)

1. **Radioconda** (GNU Radio 3.10 + pilotes SDR) : installeur `radioconda-*-Windows-x86_64.exe` depuis
   <https://github.com/ryanvolz/radioconda/releases>. Lancer ensuite le **Radioconda Prompt**.
2. **Pilote du Pluto** : *PlutoSDR-M2k-USB-Drivers* d'Analog Devices (sinon le Pluto n'apparaît pas en
   `192.168.2.1`).
3. Dépendances Python (dans Radioconda) : `conda install -c conda-forge pyadi-iio scipy matplotlib`.
4. Vérifications : `gnuradio-config-info --version`, `python -c "import gnuradio, adi; print('OK')"`,
   `iio_info -u ip:192.168.2.1`.

## Utilisation — workflow complet

**Décoder ma télécommande puis l'émettre :**

1. Lancer `gnuradio/Décodage.grc` (**F6**), **appuyer** sur le bouton en regardant l'enveloppe monter, **Stop**.
   → enregistre `captures/decodage/record.cf32` et affiche l'adresse + le data en console.
2. Fabriquer la trame à émettre (décode l'enregistrement et ré-encode automatiquement) :
   ```
   python scripts/encode_ev1527.py --auto
   ```
3. Lancer `gnuradio/Encodage.grc` (**F6**) → le relais réagit *(si la télécommande est appairée au récepteur)*.

**Replay (étape 4) :** `python scripts/prepare_replay.py` puis lancer `gnuradio/Replay.grc`.

**Vérifier une capture :** `python scripts/decode_ook.py captures/decodage/record.cf32 --fs 200e3`.

> Détail de chaque script et de ses options : [scripts/README.md](scripts/README.md).

## Bon à savoir (pièges)

- Le **Te change selon la télécommande** : `encode --auto` réémet au Te mesuré (ne rien câbler en dur).
- Le **Pluto n'émet pas sous ~521 kS/s** : une capture 200 kS/s se rejoue après sur-échantillonnage ×10.
- Le **récepteur KR1204B** n'obéit qu'aux télécommandes **apprises** (bouton *Learning*) — l'appairage est
  indépendant du décodage SDR.
- Dossier avec **accent** → utiliser des chemins **relatifs** dans les flowgraphs (sinon GNU Radio échoue à
  ouvrir le fichier).

## Sécurité et réglementation

- Bande ISM 433,05–434,79 MHz : en Europe, 10 mW PAR max et rapport cyclique limité. En émission, garder le
  Pluto à **forte atténuation** (~40 dB) : à quelques mètres, le récepteur (−104 dBm) suffit largement.
- Toujours **brancher les antennes avant** d'alimenter le Pluto ; ne jamais émettre sans charge ni antenne.
- N'émettre que vers le matériel de la SAÉ ; n'émettre ni en continu ni hors bande ISM.

# Scripts Python — SAÉ 3.01 (mode d'emploi)

Ce dossier contient les scripts Python du projet. Ils complètent les flowgraphs GNU Radio
(`gnuradio/Décodage.grc`, `Encodage.grc`, `Replay.grc`).

---

## ⚙️ Avant tout : quel Python et depuis où lancer

**Quel Python ?**
- Pour **capturer ou émettre** avec le Pluto → il faut **Radioconda** (contient `pyadi-iio`) :
  `C:\Users\HIMAD\radioconda\python.exe`
- Pour **décoder / encoder / préparer** (juste du calcul NumPy) → le **Python classique** suffit :
  la commande `python` marche.

**Depuis où lancer ? (IMPORTANT)**
Les scripts calculent les chemins **à partir du dossier `SAE`**. Le plus simple : se placer dans `SAE`
puis lancer `python scripts\...`. Donne les chemins de fichiers **à partir de `SAE`**, donc
`captures\decodage\record.cf32` — **jamais** `..\captures\...` (le `..\` fait remonter trop haut).

```powershell
cd "C:\Users\HIMAD\Documents\school\IUT\2E_AN\TELECOM\SAé-3.01- chaine de transmissions\SAE"
```

---

## 📜 Les scripts, un par un

### 1. `decode_ook.py` — décoder une capture

**Rôle :** lit un fichier `.cf32` (signal reçu) et affiche la trame EV1527 : **Te, adresse, data**.
C'est l'outil pour **vérifier** ce que contient une capture.

```powershell
python scripts\decode_ook.py captures\decodage\record.cf32 --fs 200e3
```
- `--fs 200e3` : cadence du fichier (200 kS/s en sortie des flowgraphs).
- `--plot` (option) : enregistre un chronogramme PNG dans `captures\images\`.

> Bonne capture de TA télécommande = **adresse 0xE6CFC** et **Te ≈ 325 µs**.
> Si tu vois une autre adresse ou un Te différent (ex. 175 µs), c'est un **autre appareil** (signal trop faible).

### 2. `encode_ev1527.py` — fabriquer la trame à émettre

**Rôle :** construit le fichier OOK `.cf32` que le Pluto émettra. Écrit toujours
`captures\encodage\trame_a_emettre.cf32` (lu directement par `Encodage.grc`).

```powershell
# AUTO : décode captures\decodage\record.cf32 et encode CETTE trame (recommandé)
python scripts\encode_ev1527.py --auto

# Manuel : un bouton précis (adresse 0xE6CFC par défaut)
python scripts\encode_ev1527.py --data 0100
python scripts\encode_ev1527.py --addr 0xE6CFC --data 0001
```
- `--data` = les 4 bits du bouton : `1000`=K3, `0100`=K2, `0010`=K1, `0001`=K0.
- Le script se **re-décode lui-même** (auto-vérif) : s'il affiche « ATTENTION », la trame est douteuse.

### 3. `prepare_replay.py` — préparer le replay (étape 4)

**Rôle :** sur-échantillonne une capture 200 kS/s → 2 MS/s (le Pluto ne peut pas émettre à 200 kS/s).
Produit `captures\encodage\replay_telecommande_2Msps.cf32`, émis par `Replay.grc`.

```powershell
python scripts\prepare_replay.py
```
Par défaut il lit `captures\decodage\telecommande_200ksps_ref.cf32` (la capture de référence).

### 4. `capture_pluto.py` — capturer sans GNU Radio (optionnel)

**Rôle :** capture directe du signal via le Pluto en Python (alternative à `Décodage.grc`).
⚠️ Nécessite **Radioconda** (pyadi-iio).

```powershell
& "C:\Users\HIMAD\radioconda\python.exe" scripts\capture_pluto.py --duration 2 --label boutonA
```
Sort un `.cf32` + un `.json` dans `captures\decodage\`.

### 5. `figures_rapport.py` — schémas du rapport

**Rôle :** génère les schémas du rapport (chaîne de transmission + chronogramme de trame) dans
`captures\images\`.

```powershell
python scripts\figures_rapport.py
```

---

## 🔁 Enchaînement typique (décoder ma télécommande puis l'émettre)

```powershell
cd "C:\Users\HIMAD\Documents\school\IUT\2E_AN\TELECOM\SAé-3.01- chaine de transmissions\SAE"

# 1) Dans GNU Radio : lancer Décodage.grc (F6), appuyer sur le bouton, Stop.
#    -> enregistre captures\decodage\record.cf32

# 2) Vérifier la capture (dois voir 0xE6CFC, Te 325 us)
python scripts\decode_ook.py captures\decodage\record.cf32 --fs 200e3

# 3) Fabriquer la trame à émettre (auto)
python scripts\encode_ev1527.py --auto

# 4) Dans GNU Radio : lancer Encodage.grc (F6) -> le relais réagit.
```

Pour le **replay** (étape 4) : `python scripts\prepare_replay.py` puis lancer `Replay.grc`.

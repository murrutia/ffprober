# ffprober

Wrapper Python typé autour de `ffprobe` : analyse de fichiers media avec accès à **toutes** les pistes (pas seulement la première), valeurs typées (`int`, `float`, `Fraction`, `datetime`), et gestion d'erreurs franche.

Réécriture de l'ancienne classe `FFProbe` de `ffutils`, en trois couches séparées :

- **`raw`** — invocation de ffprobe, sortie JSON brute (`ffprobe_raw`, `packet_sizes`) ;
- **`probe` / `streams`** — le modèle typé (`FFProbe`, `VideoStream`, `AudioStream`…) ;
- **`humanize`** — le formatage pour l'affichage (`format_duration`, `format_bitrate`…).

## Prérequis

- Python ≥ 3.10
- `ffprobe` dans le PATH (ou variable d'environnement `FFPROBE_PATH`)

## Installation

```bash
pip install git+https://<votre-forge>/ffprober.git
# ou en développement :
pip install -e ".[dev]"
```

Optionnel : `pip install ffprober[dates]` installe `python-dateutil` pour un parsing de dates plus tolérant.

## Usage

```python
from ffprober import FFProbe, FFProbeError

try:
    ffp = FFProbe("film.mkv")
except FFProbeError as e:          # fichier absent, corrompu, ffprobe introuvable…
    print(e, e.stderr)
    raise

# Conteneur
ffp.duration            # 5421.7 (float | None)
ffp.size                # 3_215_874_048
ffp.creation_time       # datetime | None (depuis les tags)
ffp.get_tag("title")

# Piste principale (raccourcis)
v = ffp.video           # VideoStream | None — les pochettes (attached_pic) sont exclues
v.resolution            # '1920x1080'
v.frame_rate            # Fraction(24000, 1001) — float(v.frame_rate) pour un nombre
v.dar, v.sar            # Fraction (heuristiques SD/HDV incluses)
v.rotation              # 90 (lit la Display Matrix où qu'elle soit)
v.bit_rate              # int | None (champ natif, puis tags BPS des MKV)
v.bpp                   # bits par pixel

# Toutes les pistes
[a.language for a in ffp.audios]        # ['fra', 'eng']
ffp.audios[1].channel_layout            # 'stereo'
[s.language for s in ffp.subtitles]
ffp.attached_pics                       # les pochettes, à part

# Bitrate absent des métadonnées (fréquent en MKV) : estimation par la taille
# des paquets. Coûteux (lit tout le fichier), résultat mis en cache.
ffp.audios[0].estimated_bit_rate()

# Rapport complet sérialisable en JSON
ffp.summary()

# Affichage
from ffprober.humanize import format_bitrate, format_duration, format_size
format_duration(ffp.duration)           # '01h 30m 21s'
format_bitrate(v.bit_rate)              # '4.7Mb/s'
```

En ligne de commande :

```bash
ffprober film.mkv            # rapport JSON synthétique
ffprober --raw film.mkv      # sortie ffprobe brute
python -m ffprober film.mkv  # équivalent
```

## Migration depuis `ffutils.FFProbe`

Rupture d'API assumée. Les échecs lèvent `FFProbeError` au lieu de positionner `.failed` ; les valeurs manquantes donnent `None` au lieu de `0` ; le formatage humain est dans `humanize` au lieu du paramètre `human=True`.

| Ancien | Nouveau |
|---|---|
| `ffp.failed` / `ffp.failure_causes` | `try: FFProbe(f) except FFProbeError` |
| `ffp.width()`, `ffp.height()` | `ffp.video.width`, `ffp.video.height` |
| `ffp.resolution()` | `ffp.video.resolution` |
| `ffp.frame_rate()` | `float(ffp.video.frame_rate)` |
| `ffp.frame_rate(number=False)` | `str(ffp.video.frame_rate)` |
| `ffp.codec("audio")` | `ffp.audio.codec` (ou `ffp.audios[i].codec`) |
| `ffp.bit_rate("video")` | `ffp.video.bit_rate` (estimation : `estimated_bit_rate()`) |
| `ffp.bit_rate("video", human=True)` | `format_bitrate(ffp.video.bit_rate)` |
| `ffp.duration()` / `duration(human=True)` | `ffp.duration` / `format_duration(ffp.duration)` |
| `ffp.size(human=True)` | `format_size(ffp.size)` |
| `ffp.sar()`, `ffp.dar()`, `ffp.ratio()` | `ffp.video.sar`, `.dar`, `.ratio` (des `Fraction`) |
| `ffp.rotation()`, `ffp.pix_fmt()`, `ffp.bpp()` | `ffp.video.rotation`, `.pix_fmt`, `.bpp` |
| `ffp.time_scale()` | `ffp.video.time_scale` |
| `ffp.nb_frames()` | `ffp.video.nb_frames` (int) ou `estimate_nb_frames()` |
| `ffp.sample_rate()`, `ffp.nb_channels()` | `ffp.audio.sample_rate`, `ffp.audio.channels` |
| `ffp.language("audio", human=True)` | `language_name(ffp.audio.language)` |
| `ffp.has_stream("audio")` | `ffp.audio is not None` |
| `ffp.get_tag(k)`, `ffp.get_tags(k, regex=True)` | `ffp.get_tag(k)`, `ffp.tags_matching(k)` |
| `ffp.creation_time()` | `ffp.creation_time` (tags seuls) ou `ffp.best_creation_time()` (+ heuristique chemin) |
| `ffp.json()` | `ffp.summary()` (liste toutes les pistes) |
| `ffp.set_dar(...)` | supprimé (mutation en mémoire sans effet sur le fichier) |

Différences de comportement voulues :

- les **pochettes d'album** (`attached_pic`) ne sont plus prises pour des pistes vidéo ;
- `frame_rate` privilégie `avg_frame_rate` (fiable en VFR) et ne plante plus sur `0/0` ;
- l'**estimation de bitrate** par lecture des paquets n'est plus déclenchée automatiquement au constructeur : elle est explicite (`estimated_bit_rate()`) et mise en cache ;
- la date déduite du **chemin du fichier** n'intervient plus silencieusement : `creation_time` s'en tient aux tags, `best_creation_time()` l'active explicitement.

## Tests

```bash
pip install -e ".[dev]"
pytest
```

Les tests d'intégration génèrent leurs fichiers media à la volée avec ffmpeg (sources lavfi : mire + sinusoïde, MKV multi-audio, MP3 avec pochette, rotation) et sont sautés si ffmpeg n'est pas installé.

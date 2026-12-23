# Méthode : comment le catalogue est construit

Ce document décrit tout ce qui a été fait et comment le refaire sur une autre machine : sources, outils, chaîne de
traitement, choix et formats, ajout d'un jeu, limites et dépannage.

## 1. But et règles

- Montrer **toutes** les ressources graphiques et sonores existantes de jeux Motion Twin, proprement, avec recherche,
  tri et organisation, pour s'en servir dans d'autres projets non commerciaux (Galaxy55 notamment).
- **Uniquement du matériel officiel Motion Twin**, tel que publié par Motion Twin. Pas de remake, pas de création de fans
  (eMush, EternalTwin…), pas d'éléments tiers même s'ils sont dans l'archive (voir §9).
- Les graphismes Flash sont extraits **avec la même méthode que les portages de jeux Flash de
  [kadokadeo](https://github.com/eternaltwin/kadokadeo)** (skill `flash-port`) : formes rastérisées par FFDec, composition
  des clips par `swfrender.py`. Rien n'est émulé : on dessine ce que contiennent les SWF.

## 2. Source et licence

- Archive : [motion-twin/WebGamesArchives](https://github.com/motion-twin/WebGamesArchives), publiée par Motion Twin
  (sources et données de leurs jeux web 2001-2015), licence **CC BY-NC-SA 4.0** (`LICENSE.txt` de l'archive).
- Commit utilisé : `8b8e2f202e1fa8cdf1d96e4140dad0cba458054e` (2023-11-02), épinglé dans `games.json`
  (`archive_commit`) : `rebuild.py` revient toujours à ce commit, même si l'archive bouge.
- Ce dépôt reprend la même licence (comme Galaxy55) ; `tools/flash/` reste sous AGPL-3.0 (repris de kadokadeo).
  Voir `NOTICE`.
- Seule exception à « tout vient de l'archive » : le **hors archive** (§5.10), icônes Twinoid et jeux absents de
  l'archive, copiés depuis la Wayback Machine (archive.org) qui a gardé les fichiers servis par les sites de Motion
  Twin. Ces fichiers sont sous licence Motion Twin, pas sous la licence de l'archive (`NOTICE`, ligne « Licence » de
  chaque fiche, `license` du jeu dans `games.json`).

## 3. Prérequis

| Outil | Pour | Version utilisée |
|---|---|---|
| Git | sparse checkout de l'archive | récente (sparse-checkout en mode cone) |
| Python | tous les scripts | 3.12 (3.11 minimum : option `-P`) |
| numpy, Pillow | rendus, décodage, catalogue (`requirements.txt`) | numpy 2.x, Pillow 10+ |
| JPEXS FFDec | exports des SWF | 26.2.0 (toute 26.x convient) |
| Java | lancer FFDec | JRE Temurin 21 |
| Navigateur récent | la page | Chrome / Edge / Firefox |

Afficher la page ne demande que Git et Python (`rebuild.py --fetch` n'importe ni numpy ni Pillow).

**FFDec et Java** (seulement pour reconstruire) : télécharger FFDec depuis
[jindrapetrik/jpexs-decompiler](https://github.com/jindrapetrik/jpexs-decompiler/releases) (`ffdec_26.x.zip`) et un JRE 21
(par exemple [Adoptium Temurin](https://adoptium.net/)), puis les ranger ainsi, à la racine du dépôt :

```
.tools/ffdec/ffdec.jar          (contenu du zip FFDec)
.tools/jre/<dossier du JRE>/bin/java(.exe)
```

`.tools/` est ignoré par git. Sinon : `FFDEC_TOOLS=<dossier contenant ffdec/ et jre/>`, ou `FFDEC_JAR=<chemin de
ffdec.jar>` avec `java` dans le PATH.

**Python** : `python -m venv .venv` puis `.venv/Scripts/pip install -r requirements.txt` (Windows) ou
`.venv/bin/pip …` (Linux, macOS), et lancer les scripts avec ce Python.

**Dossier de travail** : `MT_WORK` (défaut `~/motiontwin-assets-work`) reçoit les exports FFDec et les rendus bruts
(environ 60 Mo pour Mush + Alphabounce). Il peut être supprimé : tout se régénère.

## 4. Vue d'ensemble

```
games.json ──► rebuild.py
                 1. archive : git sparse checkout des dossiers des jeux au commit épinglé → sources/WebGamesArchives/
                 2. pour chaque SWF listé : FFDec → MT_WORK/<work>/ {shp4/ svg/ img/ snd/ src.swf}
                 3. render_symbols.py (swfrender) → MT_WORK/render/<work>/ {<id>.png, <id>_sheet.png, symbols.json}
                    (version de travail d'un SWF : swf_diff.py, seuls les clips différents sont rendus)
                 4. build_catalog.py → gen/ (fichiers dérivés) + catalog.js + catalog/<jeu>.js
                    (avec sheets.py : planches découpées ; models.py + render3d.py : modèles 3D)
index.html + viewer/*.js ◄── catalog.js, catalog/, gen/, sources/ (images de l'archive référencées sur place)
```

## 5. Étape par étape

### 5.1 Archive

`git clone --filter=blob:none --depth 1 --sparse` puis `git sparse-checkout set Mush Alphabounce Galaxy55 Muxxu/Kube Muxxu/Kingdom …` (un dossier par
jeu de `games.json`). L'archive complète pèse environ 1,3 Go ; Mush + Alphabounce, environ 110 Mo de fichiers ; Galaxy55,
environ 3 Mo ; les sept jeux Muxxu, environ 190 Mo (dont 94 Mo de `.fla` pour La Brute).

Ce qu'on y trouve :
- Mush : `www/img/**` (site : illustrations, cartes, icônes, habillage, teasing), `clients/iso/gfx/**` (planches du
  client isométrique, animations GraphicsGale `.gal` + leurs exports PNG), 3 SWF AS3 (`iso_deResources.swf` =
  `iso_testResources.swf`, `loading.swf`), des tableurs `.ods` (données, pas de graphismes).
- Alphabounce : `web/img/**` (site), `web/swf/*.swf` (jeu, inventaire, carte des planètes), `client/swf/gfx.swf` et
  `design/fla/inventaire/swf/*.swf` (versions de travail), `design/fla/design.swf` (maquette du site), des `.fla`.
- Galaxy55 (alpha, client 3D Flash compilé absent de l'archive) : `fla/client/gfx/*.png` (atlas des blocs `texture.png`,
  HUD, icônes, rayons laser, halo du vaisseau, particules), `fla/client/sfx/*.wav` (12 bruitages) et leurs `.lch`,
  `fla/explore/gfx/tiles.png` (carte de l'espace), 5 SWF, des modèles 3D (`.bae`, `door.md`), des sources Haxe et un
  tableur `com/data.ods` (définition des blocs). Seule l'archive compte : les blocs et textures ajoutés depuis par les
  portages du jeu (galaxy55-offline…) n'y sont pas et ne sont pas montrés.
- Kube (Muxxu) : `client/bmp/*.png` (une image par face de bloc), `client/game_gfx` (interface), `www/img/**` (site),
  `client/gfx.swf` AS3 (= `client2/gfx.swf`, textures des blocs nommées `BNoel`, `u.BNoel`, `d.BNoel`…, et interface),
  `client2/blocks.ods` (données), `gfx/events/*.jpg` (captures de constructions de joueurs, exclues, §9).
- Kingdom (Muxxu) : `www/img/**` (site, icônes, captures d'aide), `gfx/mapview/img` (éléments de la carte),
  `gfx/puzzle/img`, trois SWF : `gfx/mapview/gfx.swf` et `gfx/battle/gfx.swf` (AS3), `gfx/puzzle/gfx.swf` (AS2),
  des `.fla`.
- CroqueMotel (`Muxxu/Hotel`) : `flash/gfx/**` (décors, personnages, monstres, objets), `art/` (illustrations),
  `www/img/**`, `flash/swf/_gfx.swf` (AS3), des `.fla`, des XML de textes.
- Intrusion : `client/img*`, `client/dockIcons`, `www/img/**`, 49 sons MP3 (`www/sfx`), `client/swf/_gfx.swf` et
  `_cinematics.swf` (AS2). `client/img_faces` (100 portraits), `client/img_cine` et deux autres images sont des
  photographies (visages, objets) venues de banques d'images : montrées à la demande de l'utilisateur.
- La Brute : `www/img/**`, `gfx/*.png`, les arènes (`fla/client/fla/*.png`), trois SWF AS2 (combat, inventaire,
  tournoi). Le corps des brutes n'existe que dans des `.fla` (`perso.fla`, `mini_perso.fla`), assemblés (§5.9).
- Odyssey : `www/img/**`, `design/heroes_HD`, `fla/map/bmp` (dont 16 `.tga`, vues d'un bateau sous 16 angles),
  `fla/client/gfx/icons.png` (planche) et sa source `icons.gal`, dix SWF AS3, plus `all.swf` (mêmes symboles que
  `heroes.swf` + `monsters.swf`), `game.swf` (jeu compilé qui embarque les autres SWF et des données) et deux
  `.mtswf` (SWF ordinaires sous une autre extension) : traités aussi, seul ce qui diffère des autres SWF apparaît, le
  reste est noté comme présent à plusieurs endroits. Neuf `.fla` XFL (§5.9).
- Snake : planches du client `clients/arene/gfx` (fruits, bonus, effets, interface, illustrations des cartes,
  chiffres, tuiles) et `clients/*/gfx`, `www/img/**` (dont chaque fruit et chaque carte en GIF), `docs/`, onze SWF
  de ressources et de clients, des `.gal` (sources des PNG).
- DinoRPG (118 Mo) : `gfx/pnj` (102 `.fla` des portraits animés des PNJ, 97 XFL et 5 binaires, et `grand.swf`),
  `gfx/fight` (combats : `gfx.fla`, `miniMonstres.fla` aux 931 monstres animés, le Monstre en spaghettis volant,
  décors PNG, `swf/gfx.swf`), `gfx/map` (icônes des lieux, `gfx.fla`), `gfx/dungeon` (tuiles PNG des donjons,
  `gfx.fla`, `gfx.swf` = `djview.swf` aux scripts près), des sources Haxe et des textes XML en quatre langues. Les
  dinoz eux-mêmes ne sont pas dans l'archive : le jeu charge leur SWF (`sdino`) à part.
- Hammerfest (20 Mo, rendu public par Motion Twin avec son code source sous CC BY-NC-SA 4.0, `LICENSE.txt` du
  dossier) : `images/` (fonds des niveaux, décors, interface, héros), `images/tiles` (59 bandes de plateformes et
  leurs 59 bouts), `worldmap/` (vues des 100 premiers niveaux), `sfx/` (3 musiques MP3), douze SWF AS2 dont
  `game.swf` (réunion de `_anims`, `_gfx`, `_sounds`, `_ending` et `_editor`, symboles renumérotés), `_code.swf` et
  `_loadercode.swf` (code seul, non rendus), cinq `.fla` binaires (`gfx.fla`, `sounds.fla`…), le code AS2
  (`class/`) et les niveaux en XML.
- Miniville (2007) : `arts/` (grande illustration de la ville, logo et son `.fla`), `client/fla` (quatre versions du
  `.fla` du jeu), `client/swf/gfx.swf` et `client.swf` (le même avec le code ; cinq clips différents, `variant_of`).
- Socrate (2005, l'oracle de la Socratomancie) : `8ball.fla` (la boule et ses animations), le motif de fond
  (`motif/`), le code AS1 de l'oracle et ses phrases.
- TwinoidGoals : les succès Twinoid de vingt jeux (`goals.xml` par langue, deux bases CastleDB), soit des textes et
  les adresses des icônes sur les sites des jeux. Aucune image dans le dossier (celles de Monster Hotel sont dans le
  dossier du jeu) : rien à montrer.

### 5.2 Inventaire des SWF

`python tools/swf_inventory.py <fichiers.swf>` liste les balises utiles de chaque SWF : formes, clips (`DefineSprite`),
bitmaps, sons (`DefineSound`), polices, symboles exportés. C'est ce qui a montré :
- qu'il n'y a **aucun son** dans les SWF de Mush et d'Alphabounce (et aucun mp3/wav dans leurs dossiers) ;
- que les graphismes d'Alphabounce sont presque tous vectoriels (`game.swf` : 763 formes, 550 clips, 163 symboles exportés) ;
- que le SWF de ressources de Mush ne contient que 14 bitmaps (les planches du client) et un écran de chargement ;
- que les SWF de Galaxy55 n'apportent rien de neuf : `explore.swf` embarque `texture.png` et `tiles.png` (mêmes octets)
  et des données Haxe, `clientResources.swf` et `exploreResources.swf` une police, `engine.swf` du code, `ui.swf` est vide
  (36 octets).

Doublons de SWF : comparer les empreintes (`md5sum`). `iso_deResources.swf` = `iso_testResources.swf` et
`web/swf/inv.swf` = `design/fla/inventaire/swf/client.swf` (champ `also` de `games.json`). Les versions de travail
`client/swf/gfx.swf` et `design/fla/inventaire/swf/gfx.swf` ont les mêmes formes et bitmaps mais quelques clips
différents (33 et 6) : champ `variant_of`, voir §5.4.

### 5.3 Exports FFDec

Pour chaque SWF (comme `prepare_game.sh` de kadokadeo), dans `MT_WORK/<work>/` :

```bash
java -jar ffdec.jar -onerror ignore -format shape:png -zoom 4 -export shape shp4 src.swf   # formes, lues par swfrender
java -jar ffdec.jar -onerror ignore -format shape:svg -export shape svg src.swf            # formes en SVG (catalogue)
java -jar ffdec.jar -onerror ignore -export image img src.swf                               # bitmaps
java -jar ffdec.jar -onerror ignore -format sound:mp3_wav -export sound snd src.swf         # sons
```

Les polices embarquées ne sont pas exportées (polices commerciales, pas des créations Motion Twin), ni les scripts.

### 5.4 Rendu des clips (`render_symbols.py`)

Chaque **symbole exporté** (nom de liaison Flash) qui est un clip est rendu avec `tools/flash/swfrender.py` :
- `SWF(src.swf, shp4/, Z=4)` : composition à partir des formes rastérisées par FFDec au zoom 4, réduite à **2 px par
  pixel Flash** (`Renderer(out_scale=2)`) ; options `flash_replace`, `blur_filters`, `inner_filters` activées (filtres
  Flash 8 dessinés : flou, lueur intérieure…).
- **Images montrées** : un clip de N > 1 images montre chacune de ses images (ses propres scripts sont ignorés, pour tout
  voir : variantes d'icônes, étapes d'animation), ses clips imbriqués jouent leur timeline et leurs scripts
  (stop / play / goto). Un clip d'une seule image montre autant d'images que sa plus longue timeline imbriquée
  (animations internes). Plafonds : 120 images (60 pour les animations imbriquées). Un clip géant (plus d'un milliard de pixels en tout, comme le
  décor parcouru par la caméra du `trailer.swf` de Mush) ne rend que ses premières images, autant que la planche en accepte. Si toutes les images sont
  identiques, une seule est gardée.
- Sorties : `<id>.png` (première image), `<id>_sheet.png` (planche en grille à peu près carrée, 8192 px maximum),
  `symbols.json` (dimensions, nombre d'images, colonnes, cadence = celle de l'en-tête du SWF).
- Une forme de largeur ou hauteur nulle n'a pas de PNG chez FFDec : elle est remplacée par une image vide (sinon
  `mcBlock` et `mcEditorBrush` d'Alphabounce échouaient).
- Rendu partiel : `python tools/render_symbols.py <MT_WORK/work> <MT_WORK/render/work> 758,760` ne refait que ces
  identifiants et met `symbols.json` à jour.

**Versions de travail** (`variant_of`) : `swf_diff.py` compare les balises (scripts ignorés) et liste les symboles
exportés dont le clip ou un caractère affiché diffère ; seuls ceux-là sont rendus, avec les formes de la version
principale quand elles sont identiques. Si la version de travail redessine ou renumérote des formes
(`swf_diff.py --shapes`, cas de `desert.swf` de Hordes), elle a ses propres exports FFDec. Au catalogue, un rendu identique au pixel près à celui de la version principale devient un
doublon. Résultat pour Alphabounce : les 33 + 6 clips différents donnent des rendus identiques (seule la structure
interne change), donc aucune ressource en plus, mais les fiches indiquent ces copies.

### 5.5 Animations GraphicsGale (`gal.py`)

Mush garde ses animations de personnages au format GraphicsGale (`.gal`, en-tête `Gale106`). Le format a été lu
à la main et vérifié contre les exports PNG faits par Motion Twin :
- en-tête : entiers 32 bits petit-boutistes à l'octet 15 (largeur), 19 (hauteur), 23 (bits par pixel, seul 24 est
  géré), 27 (nombre d'images) ;
- image : `[u32 longueur][nom ASCII][u32 couleur transparente][u32 délai en ms]` (noms jusqu'à 66 caractères,
  `Copy_Copy_…_Frame1`) ;
- calque : `[u8 visible][u32 couleur transparente 0x00BBGGRR, 0xFFFFFFFF = aucune][u8 opacité][u32][u32 longueur][nom]
  [u32 taille][données zlib]`, pixels BGR ligne par ligne de haut en bas, lignes alignées sur 4 octets ;
- composition : calques visibles, couleur transparente du calque (ou de l'image), un calque uni sans transparence est
  un fond et n'est pas dessiné.

Le lecteur cherche ces enregistrements dans le fichier et vérifie le nombre d'images. Résultat : 50 fichiers sur 50
décodés ; 39 identiques au pixel près aux PNG de Motion Twin, les autres viennent d'une version un peu différente du
fichier (les deux sont montrés). Chaque animation garde ses délais, sa planche et un lien vers le `.gal` d'origine.

### 5.6 Catalogue (`build_catalog.py`, `swf_items.py`)

`gen/` est vidé puis reconstruit à chaque fois. Les jeux de l'archive ne dépendent pas les uns des autres : ils sont
traités à plusieurs en même temps, chacun dans son processus (`MT_JOBS`, quatre au plus par défaut, à baisser si la
mémoire manque). Les jeux hors archive suivent, un par un dans l'ordre de `games.json`, parce qu'une image déjà vue
ailleurs se replie sur la fiche qui la porte. Le résultat des jeux de l'archive est gardé dans
`MT_WORK/catalogue/archive.pickle` : `build_catalog.py --hors-archive` le reprend et ne refait que les jeux de `extra/`,
quelques minutes au lieu d'une heure quand seul le hors archive change. L'option refuse de partir si le commit ou une
entrée d'un jeu de l'archive a changé ; après un changement des outils ou des rendus de l'archive, il faut la
construction complète. Pour chaque jeu :
- **fichiers de l'archive** sous les dossiers `scan` (moins `exclude`) : images (png, jpg, gif, bmp, ico, webp),
  SVG, sons (mp3, wav, ogg) et `.gal` ; les images sont référencées sur place (`sources/…`), rien n'est copié ;
- **SWF** : clips rendus, formes SVG, bitmaps et sons exportés, copiés dans `gen/<jeu>/swf/<chemin du SWF>/` ;
- **planches d'animation** (clips et `.gal`) : en WebP sans perte quand il est plus léger que le PNG (`compact.py`).
  Le WebP est relu et comparé au PNG pixel à pixel, couleurs sous les pixels transparents comprises (`exact`) ; au
  moindre écart, ou s'il est plus lourd, le PNG reste. L'encodage (méthode 6) est lent : il est gardé dans
  `MT_WORK/webp/<sha1 du PNG>` et une reconstruction ne réencode que les planches nouvelles ;
- **planches** (§5.7) dans `gen/<jeu>/sheets/`, **modèles 3D** et réglages LabChirp (§5.8) ;
- **fichiers GIMP `.xcf`** (`xcf.py`, sans dépendance, d'après la description du format de GIMP) : versions 0 à 2
  (GIMP 2.8 et avant), RGB / gris / indexé, 8 bits, tuiles de 64 px compressées en RLE ou non. Chaque fichier donne
  l'image composée (calques visibles du bas vers le haut, mode normal, opacité et masque appliqués) et une fiche par
  calque dessiné ; un calque vide ou d'une seule couleur unie n'est pas une ressource. Validé sur `maravision.xcf` de
  La Bourinette : identique au pixel près à son export `maravision.png`, sauf le titre de l'onglet du navigateur dans
  la capture (« DEV La Bourinette » dans le PNG), deux versions donc toutes deux montrées ;
- **durée des sons** (`audio.py`, sans dépendance) : WAV = taille du bloc `data` / octets par seconde ; MP3 = somme
  des trames MPEG (ID3 et trame d'en-tête Xing/Info ignorées) ; OGG = position de la dernière page / fréquence Vorbis
  (Opus : 48 kHz). Les 502 sons du catalogue sont mesurés ; la page affiche la durée et trie par elle (« Plus grandes /
  plus longs » : images par surface, puis sons par durée) ;
- **banques d'images CastleDB** (`cdb_images`, `cdb_images.py`) : un `.img` est un JSON {md5 : image en base64} ;
  chaque image est écrite telle quelle dans `gen/<jeu>/cdb/` (octets décodés, base64 de Haxe complété de ses « = »)
  et nommée d'après la ligne du `.cdb` dont une colonne « image » renvoie à son md5 (Monster Hotel :
  `data/goals.img`, objets et distinctions, 146 noms sur 155 images).

Types : `img` (image), `gif` (GIF animé), `anim` (GraphicsGale), `clip` (clip Flash rendu), `svg` (forme vectorielle),
`snd` (son), `lch` (réglage de son LabChirp), `mdl` (modèle 3D).

Dédoublonnage :
- images : pixels décodés identiques (RGBA + taille) → une seule fiche, les autres chemins dans `dup` ;
- bitmaps de SWF : identiques à une image de l'archive de même taille à 1 près en alpha prémultiplié (Flash stocke
  l'alpha prémultiplié, FFDec le défait avec un autre arrondi) → doublon (12 des 13 bitmaps de Mush) ;
- formes SVG : fichier identique aux numéros près (motif `PatternID_<forme>_…` et `ffdec:fill-bitmapId` d'un
  remplissage bitmap, dont l'image est dans le SVG : un dessin renuméroté d'une version à l'autre) → dans le même SWF,
  numéros listés sous « Formes identiques » ; dans un autre SWF, doublon ;
- formes dégénérées (largeur ou hauteur nulle) et clips entièrement vides (repère AS3 `Sharepoint__` de Mush) ignorés ;
- miniature d'un clip : sa première image non vide.

Collections : le plus long préfixe de chemin trouvé dans `collections` de `games.json` (sinon le dossier). Les formes,
bitmaps et sons d'un SWF ont la collection du SWF suivie de « · formes vectorielles », « · bitmaps », « · sons ».

Mots-clés de recherche : nom entier et morceaux (`mcHeroRun` → `mcherorun`, `mc`, `hero`, `run`), étiquettes des
clips, et pour une forme les noms des clips exportés qui l'affichent (« Utilisée par »).

### 5.7 Planches découpées (`sheets.py`, `galaxy55.py`, `pixels.py`)

Une planche (sprite sheet) n'est pas montrée telle quelle : elle mélange des dizaines d'éléments, et celle des blocs de
Galaxy55 porte des repères de travail. Chaque planche déclarée dans `sheets` (games.json) est découpée en morceaux qui
gardent **les pixels d'origine, sans modification ni ajout** ; la planche entière reste téléchargeable depuis chaque
fiche (« Planche d'origine »), et ses copies ailleurs (bitmaps d'un SWF) sont notées sur ses morceaux.

1. **Découpes du jeu** (`slices`) : rectangles repris tels quels du code (`SpriteLib.slice` / `sliceUnit`), avec leur
   nom. Galaxy55 : `tiles.png` d'après `fla/explore/src/exp/Manager.hx` (lock, deleted, unknown, flag, counter,
   system ×3, asteroid, hex, planet ×3, brush), `icons.png` d'après `fla/client/src/Interface.hx` (charge ×4,
   status_unknown, status_power).
2. **Cases nommées** (`grid` + `cells`) : `texture.png` est une grille de 64 × 64 cases de 32 px. Chaque bloc du tableur
   officiel `com/data.ods` (feuille `blocks`) y désigne ses faces : `texture` (côtés), `texUp` (dessus), `texDown`
   (dessous), drapeau `Textures(…)` (faces avant, arrière, gauche, droite), lus comme `com/Block.hx`. Une case utilisée
   donne un morceau au nom français du bloc (colonne `name`, sinon son identifiant) ; la fiche liste tous les blocs qui
   l'utilisent. 250 cases pour 213 blocs.
3. **Reste de la planche** : pixels non transparents restants, regroupés quand 2 px ou moins les séparent ; un fragment
   de moins de 64 px rejoint le morceau le plus proche à 6 px ou moins (dessins en points séparés), deux morceaux plus
   grands ne fusionnent jamais. Un groupe aligné sur la grille est coupé case par case (« case x,y »), sinon il forme un
   morceau nommé par sa position (« texture x,y »). Collection « · autres éléments de la planche ». Un bord de moins de
   24 px collé à une case déjà découpée (dessin qui déborde de sa case) n'est pas un morceau à part.
4. **Planche entière** : si des pixels dessinés (hors repères seuls) ne sont dans aucun morceau, la planche est aussi
   montrée telle quelle (collection « · planche entière ») ; c'est le cas de `texture.png` (46 px de débords),
   `tiles.png` (24 px) de Galaxy55, `fx.png` (2 px) et `elements.png` (16 px) de Snake.

**Planches de Mush** (`slices_from`, `mush.py`) : le client isométrique décrit ses découpes dans
`clients/iso/xml/tiles.xml` (`<sheet src="BmpGfx2">`, `<slice id params="x,y,l,h,nb_x,nb_y">`, lu par
`Data.addToStore`) ; la classe de chaque planche est reliée à son PNG par les bitmaps de `iso_deResources.swf`
(BmpGfx2 = gfx_01, BmpGfxFx = fx, BmpSmallFill, BmpMidFill, BmpMidFill2, BmpBigFill, BmpBigFill2, BmpGfxDev = dev).
Les personnages (`char.png`, BmpGfxChar) sont découpés par `Data.hx` (regChar, cases de 32 × 48) : une ligne par
héros de `data/Data.ods` (feuille `heros`), Derek Hogan et Andie Graham, puis les apparences de `data/DataEco.ods`
(feuille `heroSkins`, nom « HÉROS$n ») ; poses, marches à droite et à gauche, ligoté, couché. Les découpes
retournées (`flipX`, `WALK_DOWN`…) reprennent les mêmes pixels et ne sont pas refaites. `Masks.png`,
`char_flipped.png` (miroir de char.png), `char_02.png`, `raluca.png` et `gfx_02.png`, absents du code, sont découpés
par groupes de pixels. `ShipMap.png` (carte de données), `bg.png`, `starship_map.png` et `vaisseaux.png` restent
entiers.

**Atlas de Rockfaller** (`slices_from: ["texturepacker", "….xml"]`, `atlas.py`) : chaque planche du client
OpenFL est livrée avec son fichier TexturePacker (`<SubTexture name x y width height …>`), qui donne le nom et le
rectangle de chaque image ; le morceau est ce rectangle, sans les marges que TexturePacker avait rognées. Autour de
chaque image, TexturePacker répète ses bords sur 1 à 2 px (extrusion, contre les coutures au rendu) : ces pixels,
tous à 2 px ou moins d'un rectangle, sont ignorés (`bleed: 2`) et ne font ni morceau ni planche entière. Cinq atlas
(`fx`, `fx2`, `taupinotron`, `benchNineFont`, `birminghamFont`) n'ont que leur XML dans `assetsWeb/` : leur image
manque à l'archive (sauf `taupinotron.png`, présent dans `www/img/ss/`), et l'animation Flump `taupiFlump/` n'a que son
`library.json`.

**Planches de Teacher Story** : `characters.png` et `tiles.png` sont découpées d'après `client/src/Manager.hx`
(`mt.deepnight.SpriteLib` : `slice(nom, x, y, l, h, n)` = n images côte à côte, `sliceUnit` en cases de
`setUnit`) ; les deux rangées de numéros de travail (00 à 34) peintes entre les rangées de cheveux et d'yeux sont
déclarées comme bandes de repères (`marks` en rectangles) et écartées. `interface.png` et `pictos.png`, absentes du
code, sont découpées par groupes de pixels ; pour `pictos.png`, `gap: 3` garde entières les annotations manuscrites
du professeur (« peut mieux faire », « non non et non !! ») et `groups` regroupe « du grand art », aux mots plus
espacés. Aucun pixel n'est modifié : seul le cadrage des morceaux change.

**Planches de Fever** (`slices_from: ["pix_store", "clients/run/src/Gfx.hx", "<store>"]`, `pix_store.py`) : le client
remplit un `pix.Store` par planche (`games`, `hero`, `mod`, `inter`, `monsters`, `world`, `fx`, `illus`) ;
`addIndex(nom)` nomme les images qui suivent et `slice(x, y, l, h, nb_x, nb_y)` découpe une case ou une rangée de
cases. `pix_store.py` déroule les boucles `for (i in a...b)` et évalue les variables simples (listes de noms) ; une
découpe retournée (`flipX`, `flipY`) ou refaite sur le même rectangle redessine les mêmes pixels et n'est pas reprise.
736 morceaux nommés par le code, 46 morceaux de pixels hors découpes et la planche entière de `monsters.png` ; les sept
premières planches ont un fond blanc (`background`), pas `illus.png`. Les bitmaps de
`clients/run/obj/runResources.swf` sont ces mêmes planches (notées sur leurs morceaux) ; ceux de la visionneuse du monde
(`clients/viewer/obj/runResources.swf`) en sont d'autres versions (autre taille ou autres pixels), montrées entières.

**Planches à fond** (`background`, Snake et Odyssey) : le code du jeu rend transparent le blanc pur
(`makeTransp(…, 0xFFFFFFFF)`). Ce blanc est ignoré pour trouver les morceaux et pour sauter les cases vides, mais il
reste dans les pixels montrés. Un morceau dont le dessin (fond ôté) est identique à une ressource déjà présente,
par exemple un fruit du site `www/img/icons/fruits_NNN.gif`, n'est pas montré deux fois : il est noté dans les
« Aussi dans l'archive » de cette ressource. Les noms d'images peuvent venir d'un tableur (`names` : cartes de Snake,
colonne `id` de `clients/com/data.ods`). Les découpes retournées par le code (miroir) ne sont pas reprises : ce ne
sont pas des pixels de la planche.

**Repères de `texture.png`** : Motion Twin a peint dans la planche les numéros de colonne (0 à 63, ligne 5, orange) et
de ligne (1 à 12, colonne 26, bleu), avec contour noir et ombre. Ce sont des repères de travail, pas des ressources :
un repère qui ne touche aucun dessin (peint sur du transparent) n'apparaît dans aucun morceau. Sept dessins hors grille
sont recouverts par un repère (deux dalles de glace, trois parties des lianes, la caisse « 52 53 », les pavés « 11 12 ») :
ils le gardent, car le dessin d'origine n'existe plus sous les chiffres et les retirer laisserait des trous.

### 5.8 Modèles 3D (`models.py`, `render3d.py`) et réglages de son

Entrée `models` de games.json. Formats lus (aucun lecteur dans l'archive, décodés à la main, lecture vérifiée jusqu'au
dernier octet) :
- `.bae` (cosmonaute `cosmo.bae` : objets visi_re, combi, jetpack ; foreuse `foreuse.bae`) : COLLADA binaire,
  structure décrite en tête de `models.py`. Les `<input>` et `<asset>` ne sont pas dans le fichier : les indices de
  `<p>` donnent position puis normale (vérifié par les bornes de chaque source) ; sans `<up_axis>`, COLLADA est en Y
  vers le haut (le cosmonaute a les pieds à y = 0). Matériaux nommés sans couleur ni texture : rendu gris uni.
- `door.md` (porte ouverte, `Model(DoorOpenX)` du bloc `ShipDoorOpen`) : sommets x, y, z, u, v, ombrage (comme
  `Macro.getModel`) puis le script de l'éditeur 3D de Motion Twin qui l'a construite, montré dans la fiche. Texture :
  case 14,2 de `texture.png` (celle du bloc dans data.ods et du script), ombrage du fichier.

Pour chaque modèle : maillage pour la page (`gen/<jeu>/models/<nom>.js`, chargé à la demande), OBJ converti
(géométrie seule) et aperçu PNG (projection orthographique, sans rien ajouter). La fiche montre une vue 3D WebGL
(glisser pour tourner, molette, double-clic pour recadrer) et propose le fichier d'origine, l'OBJ et l'aperçu.

Réglages LabChirp (`.lch`, en-tête `LabChirp100`) : fichiers de paramètres du générateur de sons qui a servi aux
bruitages ; type `lch`, collection « · réglages LabChirp », fiche avec le WAV du même nom. Leurs paramètres ne sont pas
décodés.

### 5.9 Fichiers .fla (`fla_items.py`, `xfl.py`, `fla_bin.py`, `fla_compose.py`, `vector_svg.py`)

Tous les `.fla` du dossier d'un jeu sont lus (sauf `exclude`) : leurs symboles sont rendus en SVG, leurs bitmaps
et leurs sons extraits. Un élément d'un `.fla` s'exclut seul par `chemin.fla#nom` dans `exclude`. Deux formats :
- **XFL** (Flash CS5 et plus, archive ZIP de XML : les `.fla` d'Odyssey) — `xfl.py`. Flash écrit un répertoire
  central ZIP non standard : l'archive est lue par ses en-têtes locaux. Formes `DOMShape` (bords en twips :
  « ! x y », « | x y », « [ cx cy x y », nombres décimaux ou « #hex.hex » sur 24 bits signés, fraction en 256ᵉ),
  instances `DOMSymbolInstance` (par nom, matrice, transformation de couleur), groupes, bitmaps (`bin/*.dat`),
  calques de masque et de guide, images clés (`DOMFrame`). Les symboles sont **composés entiers**.
- **Binaire** (Flash MX à CS4, conteneur OLE : tous les autres) — `fla_bin.py` avec **fla-decoder** (MIT,
  `tools/fla_decoder/`, et olefile, `tools/olefile/`, ajoutés avec l'accord de l'utilisateur). fla-decoder décode
  la sérialisation MFC (`CPicPage`, `CPicLayer`, `CPicFrame`, `CPicShape`) ; ses fichiers ne sont pas modifiés,
  `fla_patch.py`, `fla_archive.py` et `fla_filters.py` remplacent à l'import les fonctions qui lisent mal les
  fichiers de l'archive. Structure relevée sur l'archive, vérifiée contre les SWF compilés depuis les mêmes `.fla`
  (inventaire de La Brute, Alphabounce) :
  - numéros des objets MFC : chaque classe nouvelle **et** chaque objet créé prennent un numéro ; fla-decoder ne
    comptait que les classes, un renvoi vers une classe déclarée tard sortait de sa table et la suite de la page
    (autres calques) était perdue ;
  - calques : tous lus (fla-decoder sautait au dernier marqueur de fin : premier calque seul), type (0 normal,
    1 guide, 4 masque) et calque parent (`ReadObject` : un masque est sérialisé dans le premier calque qu'il masque,
    les suivants y renvoient par son numéro) ; guides et dossiers non dessinés, masques appliqués ; calques du bas
    vers le haut dans l'ordre du fichier ; schéma 13 (CS4) : un octet de plus ;
  - images : 10 octets finaux aux schémas 26 (CS3) et 29 (CS4) ;
  - formes : unité 1/5120 px (fla-decoder supposait 1/2560 : formes deux fois trop grandes), indices de style
    dans l'ordre trait, remplissage, remplissage, octet nul après chaque bord droit (données de schéma 5 dans une
    forme de schéma 3 et plus ; pas en Flash MX), dégradés à en-tête de 8 octets (point focal), courbes cubiques
    d'édition (copie des bords, format non décodé) sautées en cherchant la structure suivante ;
  - instances (`CPicSprite` clip, `CPicSymbol` graphique inconnu de fla-decoder, `CPicButton` ; schémas 19 et 22
    CS4) : matrice, transformation de couleur, numéro du flux « S n » du symbole posé, nom d'instance, filtres,
    mode de fusion (premier octet du bloc qui suit les filtres, numéros SWF ; CS4 : bloc de 126 octets au lieu
    de 24, sa matrice 4 × 5 n'est pas interprétée) ; bitmaps posés (`CPicBitmap`, numéro du flux « M n ») ;
  - filtres (`fla_filters.py`) : ombre portée, flou, lueur, réglage de couleur (luminosité, contraste, saturation,
    teinte convertis par les formules de Flash : matrices identiques à celles des SWF) ; un filtre désactivé
    n'est pas rendu (Flash ne l'exporte pas).
  Les noms viennent du flux `Contents` (chaque flux y est cité, suivi du nom de l'élément de bibliothèque).
  Les symboles sont **composés entiers**, comme les XFL. Sur les 7 073 symboles binaires de l'archive, 487 restent
  lus en partie (structures non reconnues : la fin d'un symbole peut manquer).

Rendu (`vector_svg.py`, `fla_compose.py`, le même pour les deux formats) : chaque remplissage est reconstitué en
enchaînant ses bords (ceux de l'autre côté à l'envers), chaque trait en enchaînant les bords de son style ;
dégradés linéaires et radiaux (point focal), remplissages bitmap, transformations de couleur (`feColorMatrix`),
masques (`mask` alpha), filtres (primitives SVG : flou gaussien de même variance que le flou en boîte de Flash,
lueur et ombre = alpha flouté × intensité, teinté, sous l'objet ou en dedans), modes de fusion (`mix-blend-mode` :
produit, écran, éclaircir, assombrir, différence, addition, incrustation, lumière crue ; soustraction, inversion,
alpha et effacement restent normaux). Un bord qui a le même remplissage des deux côtés n'entre pas dans le contour
de ce remplissage (sinon la règle pair-impair y perce des trous). Les bitmaps sont incorporés en data URI (un SVG
affiché par `<img>` ne charge pas de fichier externe). FFDec ignore certains modes de fusion : un symbole rendu
depuis le SWF peut alors différer du même symbole rendu depuis le `.fla` (planches de l'inventaire de La Brute).

Animations (`fla_timeline.py`) : chaque calque garde ses images clés — durée, type d'interpolation, accélération,
sens et nombre de tours, étiquette ; binaires : u16 `frame_18c`, octet bas de `frame_188` (1 classique, 2 forme),
s16 `frame_190`, puis après le script de l'image (CString qui suit son sous-objet de ligne de temps) u32 sens
(0 automatique, 1 horaire) et s32 tours ; XFL : `index`, `duration`, `tweenType`, `acceleration`,
`motionTweenRotate`, `motionTweenRotateTimes`, `motionTweenScale`. L'état d'un symbole à une image est calculé comme
à la publication : interpolation classique élément par élément (échelles, angles des axes et point de
transformation interpolés, accélération t' = t − a·t·(1 − t) avec a = valeur enregistrée / 100, transformation de
couleur linéaire) ; un clip placé déroule sa propre ligne de temps depuis son apparition (même symbole au même rang
dans des images clés contiguës = même instance), un graphique suit celle du parent depuis sa première image (u16
avant son type dans l'instance ; boucle, une fois ou image fixe), un bouton reste sur sa première image. Vérifié
image par image contre les SWF compilés depuis les mêmes `.fla` (matrices et alphas des `PlaceObject`) : 26
symboles interpolés sur 27 dans Alphabounce, 7 sur 8 dans La Brute, 17 sur 19 dans `fx.fla` d'Odyssey (XFL),
identiques au millième ; les autres diffèrent par un calque non lu, un champ texte ou une image vide. Un symbole de plusieurs images reçoit une planche SVG (`NNNN_planche.svg` :
une case par image, cadre commun, symboles placés et formes définis une fois dans `<defs>`) que le lecteur
d'animations de la page joue comme les planches des clips, plus finement que son cadre ; sa fiche garde le SVG de
la première image dans le même cadre, la cadence du document (`Contents` : u16 en 8.8 avant « 00 00 03 b4 » ; XFL :
`frameRate`) et les étiquettes d'images. Limites : interpolations de forme non calculées (forme de l'image clé),
courbes d'accélération personnalisées et guides de mouvement ignorés, scripts non exécutés (toutes les images
jouées en boucle, comme pour les clips des SWF), 400 images au plus par planche.

Bitmaps (`fla_bitmaps.py`) : même format dans les flux `M n` des binaires et les `bin/*.dat` des XFL — `03 05`
sans perte 32 bits (blocs zlib, A R G B prémultiplié), `03 03` 8 bits à palette A R G B, ou JPEG ; vérifié au pixel
près contre les mêmes bitmaps exportés des SWF par FFDec. Sons : enregistrements `CMediaSound` de `Contents`
(fla-decoder) et flux correspondants, en MP3 ou WAV.

Doublons : un symbole au rendu identique à un autre, un bitmap ou un son identique à une ressource existante devient
un doublon (« Aussi dans l'archive ») ; un symbole du même nom qu'un clip ou une forme d'un SWF du jeu est relié à
celui-ci (« Même nom dans »), sans être fusionné, les deux rendus étant différents.

### 5.10 Hors archive : icônes Twinoid et jeux absents (`wayback.py`, `twinoid_icons.py`, `extra/`)

Ce que l'archive Motion Twin n'a pas, la Wayback Machine l'a souvent gardé à l'adresse d'origine. Chaque ensemble est
un jeu `local` de `games.json` (dossier `extra/<id>` du dépôt au lieu de l'archive), avec `license` : sous licence
Motion Twin, pas sous CC BY-NC-SA (ligne « Licence » de la fiche, attribution copiée en conséquence, mention dans le
pied de page). Les fichiers sont versionnés dans le dépôt : ils ne sont dans aucune archive à récupérer. Dans la page,
ils restent à part de l'archive : la liste des jeux a une section « Archive Motion Twin », puis quatre sections hors
archive (`section` de `games.json`) : « Compléments de l'archive » (fichiers des sites de jeux dont l'archive a le
dossier), « Twinoid » (icônes et pictos), « Jeux absents de l'archive » et « Motion Twin » (site, publicités) ; un
titre de section filtre toute la section (`#section=…`). Les jeux y sont par ordre alphabétique (`MT.sortGames`, sans
toucher à l'ordre de `games.json`, qui décide quel jeu porte une image commune) ; la grille suit le même ordre. L'en-tête compte à part l'archive
officielle et le hors archive, et le pied de page donne la licence de chaque ensemble.

Section « Captures de jeux » (`viewer/captures.js`) : les images qui montrent un jeu, de l'archive comme hors archive,
quittent la liste de leur ensemble et sont rangées par jeu. Le classement se fait au chargement de la page : aucun
fichier n'est déplacé, chaque fiche garde son ensemble, sa provenance et sa licence. Un dossier de captures y entre en
entier ; dans un dossier mélangé (portfolio, blog de Motion Twin), les images sont nommées une à une, sans les logos, les
dessins ni les publicités. Après l'ajout d'un jeu ou d'un site, déclarer ses captures dans ce fichier.

Téléchargement commun (`wayback.py`) : chaque fichier tel que servi (`web.archive.org/web/<date>id_/<adresse>`, sans
la barre d'archive.org), trois requêtes à la fois et une seconde entre deux pour chacune (archive.org refuse les
connexions un moment quand on va plus vite) ; une copie qui n'est ni une image, ni un SWF, ni un son (page d'erreur
archivée) est écartée ; un fichier déjà présent n'est pas refait. `sources.json` : chemin -> adresse d'origine et
date de capture ; `failed.json` : échecs du dernier passage (adresse, capture, raison : pas de copie sur archive.org,
copie qui n'est pas un fichier, refus d'archive.org à relancer), retentés en relançant la même commande. Un relevé
qu'archive.org a refusé n'écrit pas de `captures.json` : `--discover` ne refait que ceux qui manquent (`--force` pour
tout refaire). Rangement : `extra/<id>/<site>/<chemin>` (site sans « www. » ni port, chemin sans paramètres ; une
image relayée par le proxy de Twinoid, `data.twinoid.com/proxy/<site>/…`, est rendue à son site ; un fichier servi
sans extension de média prend celle de son type MIME, `frutiparc.com/ad.php` → `ad.php.gif`, pour que le catalogue le
lise).

Versions : une même adresse a souvent servi plusieurs dessins au fil des années (portraits de l'équipe refaits,
logos des jeux, boutons, icônes corrigées). Le relevé demande à l'API CDX chaque contenu différent
(`collapse=digest` : empreinte de la capture). Cette requête fusionne aussi deux adresses voisines au contenu
identique (`destroyer27.png` et `destroyer28.png`) : une seconde requête (`collapse=urlkey`, première capture de chaque
adresse) les garde toutes. La première capture garde le nom du fichier, chaque contenu suivant
est rangé à côté sous `<nom>@<date>.<ext>` (date et heure si deux le même jour ; `with_versions`). Deux versions aux
pixels identiques (fichier réenregistré) n'en font qu'une dans le catalogue (« Aussi dans »). Icônes Twinoid :
`twinoid_icons.py --versions` (un relevé par dossier, ajouté à `captures.json`, nom de la récompense repris).

Compléter des copies reprises d'un GitLab (`only_missing`, ensemble `hordes`) : le relevé ne garde que les contenus
qu'aucun fichier de `extra/` ni le dossier de l'archive n'a (empreinte de la capture = SHA-1 du fichier) ; à une adresse
dont le fichier repris (`mirrors.json`) diffère, celui-ci garde le nom et la capture est rangée à côté, sous
`<nom>@<date>`.

**Icônes Twinoid** (`twinoid_icons.py`, `extra/twinoid/<jeu>/<site>/<chemin>`) : récompenses et pictos, smileys des
forums, interface de Twinoid, de Muxxu et des jeux. `TwinoidGoals` n'a que les listes de succès (noms, descriptions,
nom de fichier de chaque icône) et les adresses des smileys. Adresses :
- relevées avec l'API CDX d'archive.org (`web.archive.org/cdx/search/cdx`, captures d'images en 200, une par adresse)
  sous les dossiers d'icônes des sites (`<jeu>/img/icons/…`, `gfx/forum/smiley/…`), `muxxu.com/img`,
  `twinoid.com/img`, `data.twinoid.com/img` et le proxy de Twinoid (qui relayait les icônes de tous les jeux dans
  toutes leurs langues : Die2Nite, Zombinoia, El Bruto, MyBrute…) ;
- complétées par les pages archivées de **Pictoid** (`pictoid.fr`, 2014-2016), classement des pictos de tous les
  jeux Twinoid : chaque page affichait les icônes directement depuis les serveurs officiels, ce qui donne leurs
  adresses exactes (1 352 des 1 355 retrouvées) ; pour Arkadeo, seuls les fichiers que Pictoid cite sont repris ;
- écartés : badges des boutiques d'applications (App Store, Google Play, Amazon), logos de réseaux sociaux
  (Facebook, Google+, Twitter, RSS), drapeaux de pays génériques, pixel transparent, badge « Haxe powered » de la
  barre Twinoid (`THIRD_PARTY` de `wayback.py`, appliqué à `captures.json` à chaque lancement). Gardées à la
  demande de l'utilisateur, pour l'instant : les photos de l'équipe dans ses locaux de la page « À propos » de Twinoid
  (`img/apropos/`), alors que celles du site de Motion Twin sont écartées.
`captures.json` liste les captures retenues ; `names.json` donne le nom et la description de chaque récompense, lus
dans les listes de succès balise par balise (certaines ne sont pas du XML valide). Un sous-jeu par jeu.

**Boîtes des jeux** (`twinoid_icons.py --boxes`, `extra/twinoid/twinoid/twinoid.com/file/`) : la liste des jeux de
l'accueil de Twinoid montrait chaque jeu en boîte, image `twinoid.com/file/<n>_<clé>.png` (servie aussi par
`data.twinoid.com/file/` à partir de 2014, même fichier) posée sur la boîte vide `img/design/gbox_bg.png`, sous
`gbox_mask.png` (logo Twinoid, reflet) ; ces trois images d'interface sont déjà parmi les icônes. Ces adresses ne sont
dans aucun dossier d'icônes (`/file/` sert aussi les envois des membres, jamais relevés en bloc) : le relevé lit les
pages d'accueil archivées, une capture par mois et par langue (`twinoid.com/fr`, `en`, `es`, `de`, API CDX
`collapse=timestamp:6`, pages gardées dans `MT_WORK/twinoid_accueil`), et prend dans chaque `tid_gameBox` l'image
(`tid_boxArt`) et le nom du jeu (une lettre par balise `tid_chN`) ; jusqu'à fin novembre 2011, `tidBox`, `tidArt`
et `chN`. Les pages de la racine `twinoid.com/` n'ajoutent rien (redirection vers une langue), celles d'après 2020
n'ont plus la liste. `boxes.json` garde chaque boîte : adresses, nom du jeu sur l'accueil français (sinon le premier
relevé), noms dans les autres langues, numéro du jeu dans chaque langue (il diffère : Galaxy55 est le 63 en
français, le 65 en allemand), langues, première et dernière capture où elle figure, adresse de la copie
(`twinoid.com` puis `data.twinoid.com`, essayés tous deux) ; l'image est copiée à sa première capture. Relevé de
décembre 2026 : 44 boîtes sur 440 pages, dont deux sans copie sur archive.org (Arkadeo vue le 2 avril 2013 sur
l'accueil français, première boîte de Die Verdammten en février-mars 2012) ; celle de TowerQuest va à l'ensemble
`towerquest` de `wayback.py` (son adresse est dans ses `domains`, son nom dans `extra/towerquest/names.json`).
Fiche : « Boîte de <jeu> » ; un jeu qui a eu plusieurs boîtes sous le même nom les distingue par leurs langues si
elles ne se recoupent pas (Teacher Story, AlphaBounce, MiniTroopers), sinon par la date de leur première capture
(boîtes refaites : Mush, Arkadeo, Die Verdammten). Pas encore relevées : les grandes images du carrousel de
l'accueil (`#feat .art`, aussi sous `/file/`).

**Jeux absents de l'archive** (`SETS` de `wayback.py`, `extra/<id>/<site>/<chemin>`) : Frutiparc, Mon Lapin (créé par
Seb33, repris par Motion Twin en 2004), Naturalchimie (et Naturalchemist), Pioupiouz, Popotamo, CroqueMonster, Studio
Quiz, Hyperliner, Antiville, Carapass, Conquisla, Fever, Majority, MotionBall 2, Mini Troopers (quatre serveurs),
Arkadeo, Street Writer, Braziball, Drakarnage, Tower Quest et le site de Motion Twin. Pioupiouz, dont l'archive a le
dossier (intégré depuis), est passé dans la section « Compléments de l'archive » (`pioupiouz_site` dans `games.json`,
ensemble `pioupiouz` de `wayback.py`, placé après le jeu de l'archive : un fichier identique à celui de l'archive n'est
noté que sur la fiche de l'archive) ; Arkadeo et Frutiparc ont eux aussi un dossier dans l'archive, pas encore
intégré, et y passeront de même. Naturalchimie reste ici : sa première version manque à l'archive, qui n'a de la
seconde que le client Flash (« Naturalchimie 2 »). Jeux trouvés dans la liste de
Wikipédia (article Motion Twin) ; Tower Quest, développé par Carpe Ludem et édité par Motion Twin (Muxxu, 2011), est
repris à la demande de l'utilisateur avec sa licence propre (`license.holder` dans `games.json` : « © Carpe Ludem /
Motion Twin ») : icône de son site, bannières de Muxxu (retirées des icônes Twinoid) et vignette des actualités de
Motion Twin (retirée du site), avant 2023 (page de fermeture : logo de Motion Twin seul) ; towerquest.com n'a jamais été
son site (d'autres sociétés en 2004 et à partir de 2013). `python tools/wayback.py --discover` relève, domaine par
domaine (sous-domaines compris) ou dossier par dossier (adresse avec un `/`), les captures en 200 d'images, de SWF et
de sons :
- les captures d'avant 2021 : la fin de Flash ; plusieurs domaines ont changé de mains
  depuis (antiville.com, déjà à quelqu'un d'autre avant le jeu, n'est pas relevé) ; dates propres à un ensemble
  (`since`, `until`) quand le domaine n'était pas à Motion Twin avant ou après : Mon Lapin depuis la reprise
  (30 novembre 2004), Carapass depuis 2008 (avant, carapass.com et carapass.fr servaient le logiciel d'une autre
  société), Conquisla avant 2010 (domaine repris ensuite, page d'erreur de Cloudflare) ;
- sans les envois des membres : images envoyées (`imgup.motion-twin.com`, `usrimg`), pages des membres
  (sous-domaines de Frutiparc et de Mini Troopers : seuls les sites et leurs serveurs `data.`, `img.`, `swf.` sont
  gardés), billets de blog des membres (`wp-content`), pièces jointes des listes de diffusion ;
- sans les éléments tiers (`THIRD_PARTY`, polices SVG comme Font Awesome comprises, logos des sites partenaires, photos
  des lots de concours : un jouet du commerce pour Naturalchimie, icônes des listes de dossiers d'Apache sous `/icons/`,
  badges « Get Firefox », logos de navigateurs, badges « Haxe powered » et du W3C, logos de YouTube, d'Android et
  d'Apple) ; motion-twin.com : site, `data.`, support, presse, publicités (`pub.`, `aquapub.`) et PHPTAL seulement, pas
  la boutique (drapeaux, moyens de paiement), le SVN ni les listes ; dans le blog et les divers (`MT_SITE`, tri image
  par image) : pas les photos (locaux, salons, équipe, objets, carnets de croquis photographiés), les passages à la
  télé, la revue de presse, les logos, jeux et livres d'autres sociétés (festivals Web Flash et du Jeu Vidéo, médias,
  Haxe, Neko, Totoro, artbook de Café Salé), ni les sites partenaires (le wiki de fans
  Twinpedia, Formula Wan, Prizee, Pet-iz, Mon Zoo, même ceux auxquels Motion Twin a contribué). MyMiniCity, version
  anglaise de Miniville, est bien de Motion Twin. Gardés à la demande de l'utilisateur : les portraits de l'équipe
  (pixel art, et dessins de 2007 sauf une photo et un portrait d'Einstein), les visuels de produits dérivés (badges,
  sac, t-shirt, jeu de plateau), les papertoys (filigrane Motion Twin) et le Kube de Noël 2010 ; ailleurs : les photos
  des lapins et des objets de Mon Lapin (certaines retouchées avec des marques inventées : Twinuts, Lapinou) et les
  drapeaux du choix de langue d'Antiville ;
- une même image sur le site et sur son serveur `data.` est gardée une fois ; une adresse déjà relevée pour Twinoid
  n'est pas reprise ;
- chaque version de chaque adresse (voir plus haut).
Un filtre ajouté après coup (`THIRD_PARTY`, `exclude`, `hosts`) s'applique aux relevés existants avec
`wayback.py --refilter`, sans repasser par archive.org (un relevé complet prend plusieurs heures). Les SWF d'un jeu
`local` passent dans la chaîne comme ceux de l'archive (`swf_entries` : tous ceux du dossier, sans liste à tenir dans
`games.json`) : exports FFDec, clips rendus, formes, bitmaps, sons. Une version suivante (`<nom>@<date>.swf`) est
traitée comme une version de travail (`variant_of`) : seuls ses clips différents de la première (`swf_diff.py`) sont
rendus, mais elle a ses propres exports et garde ses formes, bitmaps et sons, dédoublonnés (`version`). Les trois
versions du client de Studio Quiz, sans clip différent, passent ainsi en quelques secondes au lieu de deux heures et
demie de rendu chacune.

**Copies d'Eternaltwin** (`gitlab_mirror.py`, `extra/<id>/mirrors.json`) : ce qu'archive.org n'a pas gardé et que
l'équipe d'Eternaltwin avait copié depuis un site avant sa fermeture. `mirrors.json`, tenu à la main, donne pour chaque
fichier le dépôt GitLab et son commit, le chemin, l'empreinte git (un contenu différent est refusé), l'adresse
d'origine quand elle est attestée et la preuve retenue, montrée sur la fiche. Ces dépôts mêlent copies du site et
éléments redessinés pour le nouveau jeu : un fichier n'est repris que si quelque chose d'extérieur au dépôt
l'authentifie. Pour Naturalchimie (`naturalchimie3`, `naturalchimie3-extra`) :
- images : le commit `9961d7c` (20 janvier 2021) verse 385 fichiers du site d'un coup ; 302 sont identiques octet pour
  octet à nos copies d'archive.org, et deux autres (`tpjz.png`, `tpska.png`) ont l'empreinte qu'archive.org en avait
  relevée sans pouvoir les rendre. Repris : les 83 qui manquaient, dont 47 décors de lieux (`/img/bg/<nom>.jpg`, noms
  de `data/map.xml` dans l'archive). Les 34 dont l'adresse n'est pas attestée sont sous `copie-du-site/` ;
- musiques : adresse et noms donnés par `SoundManager.hx` et `data/map.xml` ; `sk1.mp3` est identique à la copie
  d'archive.org, et les treize fichiers ont le même encodeur, l'album « Naturalchimie » et des pistes qui se suivent. Le
  wiki d'Eternaltwin intervertit les titres de `gm2` / `gm3` et d'`ap2` / `ap3` : les étiquettes font foi. L'album
  de khinsider (13 pistes) a les mêmes titres, durées et tailles : rien de plus. La quatorzième, `cup.mp3` (Coupe des
  écoles), a un autre album et une version suivante de l'encodeur, et le code de l'archive ne la nomme pas ; reprise
  parce que ses étiquettes (titre, album, Zotho Lhun, 2010) et sa durée sont celles que donne le wiki, et que Twinpedia
  (`twin.tithom.fr/naturalchimie2/`) date la « 14ème et dernière musique du jeu » du 31 mai 2012, après les autres ; pas
  d'adresse d'origine attestée ;
- SWF : 9 des 17 du lot sont identiques à l'archive ou à archive.org ; les huit autres sont repris ;
- écartés : les chiffres `score_*.gif`, `belt_slot.gif` et `bag.png` ajoutés plus tard sans source, les `.xcf`, `.svg`,
  logos modifiés et images recadrées du projet, les exports FFDec ;
- deux autres archives publiques passent par le même `mirrors.json` : Flashpoint (zip d'une entrée ; sa copie du site
  prise en 2022 donne `selector.swf`, `welMc.swf` et le décor `intro/guildian2.jpg`) et Arquivo.pt, l'archive du web
  portugaise (333 de ses 337 images et SWF du site sont les nôtres, octet pour octet ; les quatre autres sont repris).

DinoRPG (`dinorpg-extra`, ensemble `dinorpg_site`) : 488 fichiers, dont 288 ont l'empreinte qu'archive.org a relevée sur
le serveur du jeu ; les autres sont nommés par les données officielles (`objects.xml`, `collection.xml`, dialogues) ou
partagent symboles, images ou code brouillé avec les fichiers authentifiés. Les dinoz sont dans `dino.swf` et
`sdino.swf`, sans leurs couleurs : le code les peint d'après le clip `palette`. Écartés : gazettes, captures d'écran,
invocations retravaillées dans Photoshop ou Paint.NET.

Hordes (`myhordes/assets`, ensemble `hordes_site`) : l'archive n'a que les clients Flash, les images du site viennent
de la copie de `hordes.fr/gfx/` versée dans ce dépôt. 879 images, dont 399 identiques à une capture d'archive.org ; les
332 dont l'adresse n'est pas attestée sont sous `copie-du-site/`. Dans les deux dossiers où la copie est contredite à la
même adresse (`icons/`, `loc/de/`), chaque fichier est trié à part ; 54 images de ces dossiers, sans preuve complète, sont
gardées sur décision de l'utilisateur, avec « origine probable » sur leur fiche. Six images de `design/` portent la même mention :
archive.org n'a, à leur adresse, qu'un autre rendu du même dessin. Le relevé d'archive.org ajoute 148 fichiers (83 images
différentes) des quatre sites : habillage, bandeaux et affiches de chaque langue. Écartés : 352 captures de joueurs, 20 icônes
« cassées » fabriquées par le remake (l'objet et un cadre rouge pur), le wiki Twinpedia, les envois de joueurs, une
couverture de livre Disney pourtant servie par le site, les logos de presse ; 373 fichiers restent douteux et ne sont pas repris.

KadoKado (`kadokadeo/mirror`, ensemble `kadokado_site`) : quatre jeux compilés (K-slash, Starfang, Tianan Man,
Xian-Xiang), reconnus aux bitmaps et aux courbes des sources de l'archive, et l'habillage commun des jeux. Écartés :
quatre jeux déjà entiers dans l'archive et les 16 jeux d'Arkadeo du même dépôt, chiffrés (clé envoyée par le serveur du
jeu) : rien n'y est lisible. Seul le chargeur d'Arkadeo de 2021, identique à la capture d'archive.org, est repris.

Twinoid (`motion-twin-websites`, ensemble `twinoid_site`, section Twinoid) : 269 images, toutes identiques à une capture
d'archive.org à leur adresse : 171 captures d'écran citées par la fiche officielle du jeu sur motion-twin.com, 70 de la
même série dont la fiche archivée est vide (surtout l'anglais), 15 bannières du carrousel de l'accueil, 13 favicons.
Écartées : une construction de joueur de Kube avec des personnages d'un autre éditeur, les drapeaux génériques ; les 8
images de Dead Cells ne sont pas reprises (jeu toujours vendu).

Origine non prouvée, gardés sur décision de l'utilisateur et signalés sur leur fiche (« Fiabilité ») et dans leur
collection : 103 captures renommées des mêmes métadonnées, surtout allemandes et espagnoles (ensemble `captures`,
`extra/captures/` ; 95 fiches, les huit autres étant identiques à des écrans attestés de Hordes (site)), le bandeau « ERROR 404 » de Mini Troopers et 23 sons (ci-dessous). Le reste demande toujours une preuve.

Frutiparc (`frutiparc/archive`) : 17 PSD de 2004-2005 (smileys animés, émotes, récompenses, icônes) et deux `.fla` du
lecteur de jeux. Le dépôt est une copie des sources (101 des 118 fichiers du même dossier sont dans l'archive, octet pour
octet), et les images composées sont celles servies par le site. Un PSD est montré en image composée (copie PNG dans
`gen/`, fichier d'origine en téléchargement), comme un TGA ; ses calques masqués ne se voient pas.

SWF compilés et images de sites des jeux de l'archive (ensembles `<id>_site`) ; un SWF n'est repris que s'il a des dessins ou
des sons absents de l'archive (pixels des formes et des bitmaps comparés) :
- Hammerfest : 86 images du site, 72 identiques aux captures d'archive.org ; les 14 autres, jamais capturées, sont sous
  `copie-du-site/` ;
- CaféJeux : `magmax` (jeu absent de l'archive), les avatars, les coffrets cadeaux et la visionneuse ;
- La Brute : `perso.swf` et `mini_perso.swf`, les corps des brutes, que l'archive n'a que dans des `.fla` non lisibles ;
- Dinoparc : bannière, marchand, prophète. `fight`, `map`, `dinoz`, `fusion`, `sacrifice` et `pubLittleBoy` diffèrent des
  versions capturées ou ne sont pas attestés : non repris ;
- Miniville : 26 images de l'interface, `name.swf` et `rank.swf` ; `silo.swf` et `name_anti.swf` ne sont pas attestés ;
- Mush : `trailer.swf` (moins ses boutons Twitter, Google+ et Facebook) et `iso.swf` (planche des personnages) ; Socrate : le SWF de l'oracle (capture de 2005) ;
- Teacher Story : `TeaserEN.swf`, la bande-annonce anglaise ; trois dessins de joueurs signés et une vignette d'auteur
  inconnu n'ont pas de fiche (`exclude`) ;
- Snake, Kingdom, Kube, SkyWar et CroqueMotel : rien que l'archive n'ait déjà.

MotionBall 2 (`mb2`) et Studio Quiz : leurs MP3 sont des réencodages de sons de l'archive ou déjà extraits des SWF, non
repris ; 23 autres n'ont pas d'original connu (10 et 13, sous `copie-du-site/`, origine non prouvée).

Jeux absents de l'archive, complétés de la même façon :
- Tower Quest (`towerquest/mirror`) : 9 musiques (étiquettes ID3 et encodage identiques, noms = thèmes des SWF),
  `worldMap` et `tdMap` (crédit « CARPE LUDEM », appels au serveur du jeu). Les 83 images du dossier `twinpedia` sont
  ajoutées sur décision de l'utilisateur, après planche contact : origine probable, pas prouvée une par une, ce que dit
  leur fiche. Écartés : captures de joueurs et monstres recadrés dans ces captures ;
- Mini Troopers (`minitroopers-extra`) : `army.swf`, `mini.swf` et 13 images à l'empreinte relevée par archive.org, 14
  images du même lot (196 des 224 identiques à nos copies) ; `skills.png`, déjà là, est découpée en 140 compétences ;
- Popotamo (`popotamo-extra`) : 77 lettres du plateau, chargées par `popotamo.js`, et 18 icônes. Écartés : bannières
  « ePopotamo » du remake, avatars, images d'actualités prises ailleurs ;
- CroqueMonster (`croquemonster`) : 5 images et le générateur de monstres de mars 2021, seuls fichiers dont archive.org
  a relevé l'empreinte ; environ 470 images de l'application mobile du remake ne sont pas reprises, faute de preuve ;
- l'icône du site de Dinocard, identique à la capture d'archive.org, rejoint « Motion Twin (site) ».

Catalogue : collection = site et dossier d'origine ; la fiche donne la licence, l'adresse d'origine, la date de
capture (et la description d'une récompense), avec un lien vers la copie d'archive.org ou de GitLab. Un clip, une forme
ou un morceau de planche montre l'origine de son fichier (`origins` du jeu dans `catalog.js`, une entrée par fichier). Un fichier identique à une
ressource déjà vue (archive Motion Twin ou jeu précédent de `games.json`) n'est pas répété : il est noté sur la fiche
de celle-ci (« Aussi dans l'archive : <jeu> : <copie> »).

### 5.11 La page

`index.html` + `viewer/` : scripts classiques sans module ni dépendance (fonctionne aussi en `file://`), espace de noms
`MT`.

| Fichier | Rôle |
|---|---|
| `util.js` | types, création d'éléments, formats, attribution |
| `load.js` | charge les fiches de chaque jeu (`catalog/<jeu>.js`), puis démarre la page |
| `filters.js` | état des filtres, facettes avec compteurs, tris, adresse (`#…`) |
| `grid.js` | grille par paquets de 160 au défilement, en-têtes de collection, miniatures, animation au survol |
| `player.js` | lecture d'une planche dans un canvas (cadence du SWF ou délais du `.gal`) |
| `model.js` | vue 3D WebGL d'un modèle (sans bibliothèque) |
| `detail.js`, `detail-info.js` | fiche : zoom, lecture, clavier (← → ressource, espace, `,` `.` image), infos, téléchargements |
| `app.js` | barre latérale, barre d'outils, liens |

Une plateforme qui regroupe plusieurs jeux (`parts` de games.json : CaféJeux, KadoKado) déplie ses jeux sous sa ligne
quand on la choisit ; chaque ressource porte son jeu (`sg`, plus long préfixe de chemin, `parts.py`), l'adresse le
garde (`#jeu=cafejeux&sous=anticorps`) et la fiche l'affiche (« CaféJeux · Anticorp's »). Un sous-jeu sans aucune
ressource n'a pas de ligne : sous Twinoid, toutes les icônes de dix jeux sont déjà dans l'archive, donc sur les fiches de
ces jeux.

Miniatures : agrandissement entier en pixels nets pour les petites images matricielles, lissé pour le reste. Thèmes
clair et sombre selon le système ; mise en page mobile avec volet de filtres.

## 6. Ajouter un jeu

1. Repérer le dossier du jeu dans l'archive (`git -C sources/WebGamesArchives ls-tree -d --name-only HEAD`).
2. Ajouter une entrée dans `games.json` (voir §7) avec `scan` larges au départ, puis lancer `rebuild.py --fetch`.
3. Lister ce qu'il y a : types de fichiers par dossier, SWF (`tools/swf_inventory.py`), doublons de SWF (`md5sum`,
   `tools/swf_diff.py <principal> <autre>` pour une version de travail).
4. Regarder les images (planche contact, ou directement la page) et **exclure tout ce qui n'est pas de Motion Twin**
   (bibliothèques, logos de tiers, captures d'autres sites…). En cas de doute, demander.
5. Déclarer les SWF : `file`, `work` (nom du dossier de travail), `also` (copies identiques), `variant_of` (version
   de travail).
6. Nommer les collections (`collections`) et écrire les `notes` (ce qui manque, ce qui est exclu).
7. `python tools/rebuild.py`, relire les erreurs « clip non rendu », vérifier la page, puis versionner `games.json`,
   `catalog.js`, `catalog/` et `gen/`.

Les SWF AS3 (Flash 9+) exposent leurs symboles par `SymbolClass` (balise 76), que `swfrender` ne lit pas :
`tools/swf_symbols.py` la lit et ajoute ces symboles aux exports, pour le rendu comme pour le catalogue. Leurs clips
sont rendus comme les autres, timeline seulement (le code AS3 n'est pas exécuté). Les
formes animées (`DefineMorphShape`) ne sont pas exportées en PNG par FFDec : un clip qui en contient est signalé « non
rendu » ; la solution de kadokadeo est de faire rendre ce clip image par image par FFDec
(`-format sprite:png -selectid <id> -export sprite`).

## 7. `games.json`

| Champ | Rôle |
|---|---|
| `archive`, `repo`, `archive_commit` | dossier local, dépôt et commit de l'archive |
| `license` | nom, adresse et texte d'attribution affichés |
| `games[].id`, `name`, `year`, `folder`, `summary`, `notes` | identité du jeu, dossier dans l'archive, textes de la page |
| `games[].scan` | dossiers parcourus (relatifs au dossier du jeu) |
| `games[].exclude` | motifs `fnmatch` exclus (éléments tiers) ; `chemin.fla#nom` pour un bitmap, un son ou un symbole d'un `.fla`, `chemin.swf#bitmap12` (`#shape12`, `#sound12`, `#12` pour un clip) dans un SWF |
| `games[].swf[]` | `file`, `work`, et au besoin `also` (copies identiques) ou `variant_of` (autre version) |
| `games[].sheets[]` | planches à découper : `file`, `slices` (`name`, `rect`, `cols`, `rows`, `names`), `slices_from`, `grid`, `cells`, `marks`, `gap`, `groups`, `bleed`, `background` (§5.7) |
| `games[].models[]` | modèles 3D : `file`, et pour un `.md` `texture` + `cell` (§5.8) |
| `games[].cdb_images[]` | banques d'images CastleDB : `img` (`.img`) et `cdb` (noms) (§5.6) |
| `games[].collections` | préfixe de chemin → nom de collection |
| `games[].parts`, `root_part` | jeux d'une plateforme (`id`, `name`, `path`) ; nom des ressources hors de ces jeux |
| `games[].fetch` | sous-dossiers à récupérer au lieu de tout `folder` (KadoKado : `KadoKado/Games/Alphabounce`) |
| `games[].local`, `license`, `section` | hors archive (§5.10) : dossier `extra/<id>`, licence propre, section de la liste des jeux (`complements`, `twinoid`, `jeux`, `site`) |

## 8. `catalog.js` et `catalog/`

`catalog.js` : `window.MT_CATALOG = { generated, repo, commit, license, games[] }`. Les fiches (`items`) sont à part, un
fichier par jeu et une fiche par ligne : `catalog/<jeu>.js`, `window.MT_ITEMS["<jeu>"] = [ … ]`. GitHub avertit au-delà
de 50 Mo par fichier et refuse au-delà de 100 ; une mise à jour ne change ainsi que les fichiers des jeux touchés.
`tools/catalog_files.py` écrit (`write`) et relit (`read`, catalogue entier avec `items`) cet ensemble ; la page le charge
par des balises `<script>` (`viewer/load.js`), qui marchent aussi en `file://`, et signale un fichier manquant. Champs d'une ressource : `i` identifiant
(`<jeu>:<chemin>[#…]`), `g` jeu, `c` collection, `t` type, `n` nom, `s` image affichée, `p` chemin dans l'archive (`#id`,
`#shapeN`, `#bitmapN`, `#soundN` dans un SWF), `u` lien GitHub, `w` `h` taille (clips : pixels du rendu ×2), `f` nombre
d'images, `sh` planche (WebP ou PNG), `cols` colonnes de la planche, `fps` cadence, `d` délais en ms (`.gal`), `fmt` format,
`z` poids, `dur` durée d'un son (s), `k` mots-clés, `sg` jeu d'une plateforme, `dup` autres emplacements, `o` fichier d'origine (`.gal`), `vec` vectoriel, `px` pixel art,
`x` infos SWF (`swf`, `id`, `timeline`, `labels`, `owners`, `same`), de planche (`sheet`, `rect`, `cell`, `slice`,
`blocks`, `sheet_dup`), de banque CastleDB (`cdb`, `md5`, `uses`), de fichier GIMP (`layers`, `skipped` ; calque : `layer`, `offset`,
`visible`, `opacity`), de modèle (`objects`, `tris`, `mats`, `up`, `mesh`, `obj`, `texture`, `script`) ou de réglage
(`header`, `snd`, `snd_name`, `snd_id`).

## 9. Exclusions (ce qui n'est pas de Motion Twin)

- Mush : `www/img/jquery/*` (thème jQuery UI) ; dans `www/img/social/`, les logos de sites de presse (Gamalive,
  Game-Guide, Gameblog, Gamer News, GameSphere, Gaminfo, Gamingway, Indie Statik, JeuxCapt, JeuxOnline, jeuxvideo.com,
  IG Magazine, Canard PC, Massively, N-Gamz, Rock Paper Shotgun, RomStation, Selectbutton, USgamer). Gardés : l'image
  Facebook, la boîte et les captures du jeu.
- Alphabounce : `web/img/bank/cat_cb*` (bannières de paiement avec les logos PayPal, Visa et MasterCard) ; dans
  `client/fla/planet.fla`, un rendu 3D de la Terre gardé comme modèle (`Sphere.JPG`, au format d'une image vidéo
  480 × 360) et le symbole `terre` qui ne pose que lui. `web/swf/adtk.swf` n'a que du code (aucun dessin).
- Kube : `gfx/events/*` (56 captures de constructions de joueurs pour des événements de la communauté, dont des
  personnages d'autres sociétés), dossier non parcouru.
- Odyssey `fla/client/gfx/icons.gal` et Snake `clients/playground/gfx/src/elements.gal` : sources GraphicsGale des
  planches `icons.png` et `elements.png`, déjà découpées (elles les montreraient en entier).
- CaféJeux : rien d'exclu. Quelques accessoires du café, dessinés par Motion Twin, évoquent des marques ou des
  œuvres (`boite_chocapic`, `boite_nesquick`, `flipper_StarWars`, `toile_joconde`, `toile_vanGogh`) sans logo
  lisible : gardés. `games/trigolo/gfx_ani/bg01.RIF` et `PREVIEW.PIX` (fichiers Corel Painter) ne sont pas lus ;
  `bg01.TGA` en est l'export.
- Teacher Story : `www/img/twitter.png` et `www/img/rss.png` (logos de Twitter et du flux RSS).
  `client/obj/classroom.clientResources.swf` et `corrector/obj/ClassCorrectionResources.swf` ne contiennent que des
  polices : non rendus. `client/fla/sprites/eddie.png` est vide dans l'archive (0 octet). Les objets du site
  évoquent parfois des jouets connus (console, poneys, trolls…) : dessins de Motion Twin, gardés.
- Rockfaller : rien d'exclu. Beaucoup d'objets à collectionner (`www/img/goals`) sont des clins d'œil à d'autres
  licences (Pokéball, Triforce, Pac-Man, Tetris, casque de stormtrooper…) : dessins de Motion Twin, gardés. Les
  icônes `assets/ic` sont le cube de Twinoid.
- Monster Hotel : rien d'exclu (`common/obfu.key`, clé d'obfuscation, et les bases `.cdb` ne sont pas des
  ressources). Le fond libre de l'atlas `rooms0.png` est noir opaque : déclaré en `background`.
- Uppercup Football : rien d'exclu ; `obj/uppercupResources.swf` et `obj/wtfootResources.swf` ne contiennent que des
  polices (non rendus).
- Dinoparc : `www/img/firefox.gif` (bannière de Firefox, Mozilla) et `www/img/habbo.gif` (bannière de Habbo, Sulake).
  Le « Zapping Internet » (`www/img/zap`) annonce des jeux Motion Twin : gardé.
- La Bourinette : rien d'exclu. Les trois `.xcf` de `www/img/help` (fichiers GIMP) sont lus par `xcf.py` (§5.6).
- SkyWar : `web/www/gfx/flags/` (141 drapeaux de pays et 104 emblèmes d'organisations : ONU, OTAN, Croix-Rouge,
  anneaux olympiques…), jeux d'icônes génériques d'un tiers, pas des dessins de Motion Twin.
- Dinocard : les images d'autres auteurs gardées comme modèles dans les `.fla` : Yoda de Star Wars (dessin signé
  toonzone.net) et Superman dans `persosSketches.fla`, Sakura de Naruto au visage de Guu (Haré+Guu) dans
  `charSelect/characterSelect.fla` (`art_guu.png`, aussi en fichier dans `charSelect/bitmaps/`), deux morceaux
  d'illustrations (pied aux jambières roses, pattes vertes) copiés dans `bouilles.fla`, `milo.fla` et
  `persosSketches.fla`, un tatouage tribal de banque d'images dans `dino/dino.fla`. Aucun symbole ne les pose.
  `client/swf/code.swf` et `client/fla/portrait/portrait.swf` n'ont que du code (non rendus).
- DinoRPG : dans `gfx/pnj/PNJ_01.fla` (gabarit des PNJ), les images gardées comme modèles : capture du dessin animé
  Goldorak (Hydargos), deux créatures peintes, un croquis au crayon (copié dans `all.fla`), et les symboles `jhkl` et
  `bel model` qui ne posent que la capture et le croquis. Gardées : la maquette de l'interface et la palette du même
  `.fla`. Quelques PNJ et monstres parodient des personnages connus (Monstre en spaghettis volant…) : dessins de
  Motion Twin, gardés.
- Fever : dans `clients/gfx/fla/bumdum.fla`, une capture d'écran de bureau (3 200 × 1 200 : Windows XP, navigateur et
  éditeur de code autour de la page d'accueil de CroqueMonster), gardée comme modèle ; aucun symbole ne la pose.
  Gardés : les portraits en pixel art de l'équipe de `white.fla` (aussi dans `white.swf`), les images des taquins, les
  fruits et Gromelin de `bumdum.fla`, le fond `corde-BG` de `hiko.fla`, le logo de CroqueMonster.
- Bitmaps des `.fla` des autres jeux (CaféJeux, CroqueMotel, Hammerfest, Hordes, Intrusion, KadoKado, Kingdom,
  La Brute, Miniville, Odyssey, SkyWar, Socrate, Teacher Story) : revus sur planche contact, rien d'exclu. Les photos
  et rendus que le jeu compilé contient aussi (même image dans un SWF du jeu : montre à gousset et zombie du Hordes de
  CaféJeux, ascenseur de Hammerfest, icônes et photo d'appel d'Intrusion) ont été publiés avec lui : gardés, comme
  les autres images de banques d'Intrusion (le clap de cinéma de `gfx.fla` compris) et la texture de fond du
  chargeur de l'exploration de Hordes. Une image d'un autre auteur ou d'une autre œuvre qui n'est que dans un `.fla`
  est un modèle : exclue avec ses copies, fichier de l'archive compris (une copie aux pixels presque identiques
  n'est pas vue comme un doublon : comparer à toutes les images de même taille), et les symboles qui la posent
  (images `data:image` des SVG de `gen/<jeu>/fla/*/symboles/`).
- Partout : polices embarquées, `Thumbs.db`, tableurs de données.

## 10. Limites connues

- Pas de son pour Mush et Alphabounce (absent de l'archive) ; Galaxy55 a ses 12 bruitages en WAV.
- Naturalchimie 2 : 17 bruitages chargés depuis `data.naturalchimie.com/sfx/` manquent partout (archive et ses copies
  GitHub, archive.org, Arquivo.pt, 118 index de Common Crawl de 2008 à 2025, Flashpoint, dont la copie du site prise
  en 2022 s'arrête au choix de l'avatar, GitLab d'Eternaltwin et son historique, wikis Eternal Twinpedia et Twinpedia,
  forum d'Eternaltwin, khinsider ; relevé du 23 décembre 2026) : `interface_endgame`, `shake`, `interface_in`,
  `interface_out`, `wombat_loop`, `wombat_dent1`, `wombat_dent2`, `special_start`, `special_loop`, `dynamite`,
  `protoplop`, `inversion`, `inversion_chorus`, `chute_accentue`, `arcelectrique`, `congelation`, `vent`.
- Galaxy55 : paramètres LabChirp non décodés ; `.bae` sans couleurs de matériaux (gris) ; en `file://` le navigateur
  refuse la texture dans WebGL, la porte s'affiche alors sans texture (l'aperçu PNG la montre) ; données Haxe chiffrées
  de explore.swf non lues ; `ui.fla` / `ui.swf` vides.
- `.fla` : 487 symboles binaires sur 7 073 lus en partie ; la matrice 4 × 5 des instances CS4 n'est pas interprétée ;
  soustraction, inversion, alpha et effacement rendus en mode normal ; interpolations de forme et guides de
  mouvement non calculés ; champs texte des `.fla` non rendus (§5.9).
- Les champs texte dynamiques (remplis par le code du jeu) restent vides dans les rendus ; les textes statiques sont là.
- Rendus à 2 px par pixel Flash : agrandir au-delà dans la fiche pixellise ; les formes, elles, sont en SVG.
- Formes animées, voir §6 ; clips AS3 : timeline seulement, sans leur code.
- « Image courante (PNG) » ne marche pas en `file://` (sécurité du canvas) : passer par `tools/serve.py`.

## 11. Dépannage

| Symptôme | Cause et solution |
|---|---|
| La page affiche un ancien catalogue | cache du navigateur : `tools/serve.py` (sans cache) ou Ctrl+F5 |
| Images de l'archive manquantes (cases vides) | `sources/` absent ou incomplet : `python tools/rebuild.py --fetch` |
| `FFDec introuvable` | ranger FFDec dans `.tools/ffdec/` ou définir `FFDEC_TOOLS` / `FFDEC_JAR` (§3) |
| `ModuleNotFoundError: numpy` / `PIL` | `pip install -r requirements.txt` dans le Python utilisé |
| `clip non rendu … shp4/N.png` | forme absente des exports FFDec (forme animée) : voir §6 |
| Un clip est vide ou incomplet | regarder ses étiquettes et `ctrl` de `swfrender` ; certains clips n'existent qu'une fois remplis par le code |

## 12. Temps et volumes mesurés

| Étape | Durée mesurée lors de la première construction |
|---|---|
| `rebuild.py --fetch` (première fois) | quelques minutes selon la connexion |
| Exports FFDec des 6 SWF | quelques minutes |
| Rendu des clips de `game.swf` (163 symboles) | environ 35 minutes (`kit dev planet` 6 min, `mcTable` 3 min) |
| Rendu des 33 clips de la version de travail | environ 15 minutes |
| `build_catalog.py` | 30 à 50 secondes |

Volumes (première version, 2 jeux) : `catalog.js` 1,2 Mo, `gen/` 32 Mo, dossier de travail 60 Mo, archive environ
185 Mo avec git. Avec dix jeux : `catalog.js` 6 Mo, `gen/` 180 Mo (dont 124 Mo pour Odyssey : planches d'animation
des décors, chaque image étant un fond entier), `build_catalog.py` environ 2 à 5 minutes. Avec douze jeux et les
planches d'animation en WebP sans perte (§5.6) : 19 992 ressources, `catalog.js` 11 Mo, `gen/` 264 Mo (Odyssey
130 Mo, Hordes 71 Mo) ; planches d'animation des dix premiers jeux 65,7 Mo au lieu de 112,9 Mo en PNG (Odyssey
47,7 Mo au lieu de 84 Mo), une seule planche reste en PNG ; `build_catalog.py` environ 13 minutes. Le premier
encodage WebP de toutes les planches (méthode 6) prend plusieurs dizaines de minutes ; ensuite le cache sert. Avec
le hors archive (66 252 ressources) : `build_catalog.py` environ 32 minutes caches compris, 1 h 40 au premier passage
(planches neuves à encoder) ; rendu des clips d'un client hors archive jusqu'à deux heures et demie (Studio Quiz). Avec
Pioupiouz et Naturalchimie 2 (71 471 ressources) : `gen/` 1 527 Mo, `catalog.js` 39 Mo ; le premier passage de
`build_catalog.py` a pris 4 h 40. Avec les compléments de décembre 2026 (90 510 ressources) : environ une heure pour
les jeux de l'archive, quatre à la fois, puis une dizaine de minutes pour le hors archive, seule partie refaite par
`--hors-archive` ; `catalog/` 53 Mo en tout, 4,5 Mo pour le plus gros fichier (Odyssey).

## 13. Historique

**2026-11-15** — première version :
1. Recherche de la source légale : l'archive `motion-twin/WebGamesArchives` (CC BY-NC-SA 4.0) contient Mush et
   Alphabounce ; sparse checkout de ces deux dossiers.
2. Inventaire des fichiers et des SWF (§5.2) : pas de son ; Alphabounce surtout vectoriel dans les SWF.
3. Extraction des SWF avec la méthode kadokadeo (FFDec + `swfrender`), sans nouvel outil ; rendu des 189 clips.
4. Décodeur GraphicsGale écrit et validé contre les exports PNG de Motion Twin.
5. Tri du matériel tiers (planches contact des dossiers suspects) et exclusions (§9).
6. Contrôle des versions de travail des SWF : rendus identiques, notés comme doublons.
7. Page de visualisation, testée sur bureau, mobile, thème sombre et en `file://`.
8. Chaîne rendue reproductible (`rebuild.py`, commit d'archive épinglé, `--fetch`) et documentée ; publication dans
   ce dépôt sous la licence de Galaxy55 (CC BY-NC-SA 4.0).

**2026-11-15** — Galaxy55 et barre du haut :
1. Ajout de Galaxy55 (dossier `Galaxy55/` de l'archive, même commit épinglé) : images de `fla/client/gfx` et
   `fla/explore/gfx`, 12 sons WAV, `explore.swf` (ses deux bitmaps sont des copies des PNG). Rien des portages du jeu.
   Aucun élément tiers trouvé sur la planche contact.
2. La planche des blocs montrée entière exposait les repères numérotés de Motion Twin et des dizaines d'éléments
   mêlés : planches découpées en morceaux aux pixels d'origine, nommés par le tableur et le code du jeu (§5.7).
3. Tout le matériel officiel, même absent du jeu : modèles 3D `.bae` et porte `door.md` décodés, vue 3D dans la page,
   réglages LabChirp (§5.8).
4. Page : l'en-tête restait en haut du document au lieu de suivre le défilement (`body` de hauteur 100 % : un en-tête
   `sticky` ne colle que dans son parent). `body` prend `min-height: 100vh` et la hauteur réelle de l'en-tête
   (`--top-h`, mesurée par un `ResizeObserver`) cale la barre d'outils et le volet des filtres au lieu de 64 px fixes.

**2026-11-15** — Kube et Kingdom (Muxxu) :
1. Dossiers `Muxxu/Kube` et `Muxxu/Kingdom` de l'archive, même commit épinglé ; images du jeu et du site, SWF.
   Kube : captures de constructions de joueurs (`gfx/events`) exclues (§9) ; rien de tiers dans Kingdom.
2. Symboles AS3 (`SymbolClass`) lus par `tools/swf_symbols.py` : les clips de `client/gfx.swf` (Kube),
   `gfx/mapview/gfx.swf` et `gfx/battle/gfx.swf` (Kingdom) sont rendus, et celui de `loading.swf` de Mush
   (`Mc_whole_loader`) l'est désormais aussi.

**2026-11-15** — reste de Muxxu (sauf Fever) : CroqueMotel, Intrusion, La Brute, Odyssey, Snake :
1. Dossiers `Muxxu/Hotel`, `Muxxu/Intrusion`, `Muxxu/LaBrute`, `Muxxu/Odyssey`, `Muxxu/Snake`. Rien de tiers ni de
   fans ; les photos d'Intrusion (banques d'images) sont montrées à la demande de l'utilisateur.
2. Planches de Snake et d'Odyssey découpées d'après leur code (`Gfx.hx`, `mt.pix.Store.slice`), avec un fond blanc
   ignoré mais gardé (§5.7) ; cartes de Snake nommées d'après `clients/com/data.ods` ; les 301 fruits de la planche
   rattachés aux GIF du site, identiques au dessin près.
3. `.tga` (Odyssey) montrés par une copie PNG ; `.gal` d'une seule image dédoublonnés avec leur PNG ; un clip au
   rendu identique dans un autre SWF du jeu (SWF embarqué) devient un doublon : le chargeur de Mush (dans
   `iso_deResources.swf`) et `quarterAnim` d'Alphabounce (`inv.swf` = `game.swf`) ne sont plus montrés deux fois.

**2026-11-15** — Odyssey complet, planches entières, fichiers .fla :
1. Odyssey : `all.swf`, `game.swf`, `all.mtswf` et `heroes.mtswf` rendus ; seuls 65 clips des `.mtswf`, différents
   de ceux des autres SWF, s'ajoutent, le reste est noté comme présent à plusieurs endroits.
2. Une planche dont des pixels dessinés ne sont dans aucun morceau est aussi montrée entière (§5.7, quatre planches).
3. Nouvelle méthode pour les `.fla` (§5.9) : XFL lus et composés (`xfl.py`), binaires lus avec fla-decoder (MIT,
   ajouté à `tools/` avec l'accord de l'utilisateur) ; rendu SVG commun ; bitmaps décodés au pixel près ; doublons
   et symboles de même nom qu'un clip SWF signalés. 16 293 ressources en tout ; `gen/` environ 226 Mo.

**2026-11-15** — planches de Mush découpées d'après `tiles.xml` et `Data.hx` (mush.py) : 14 planches, 2 323
morceaux dont 1 279 nommés (décor, équipements, effets, personnages et apparences) ; les six planches qui gardent
quelques pixels hors morceaux sont aussi montrées entières.

**2026-11-16** — Hordes, Alphabounce de KadoKado, planches d'animation allégées :
1. Hordes (dossier `Hordes/`) : images de la carte (`fla/map/img`), clients Flash de la carte, de l'exploration des
   ruines (`explo.swf` ; les quatre versions par langue ont les mêmes dessins, `_gfx.swf` / `_code.swf` en version de
   travail), de l'attaque (`attack.swf`, `desert.swf`, `zombie_cool.swf`), chargeurs, prototype DeathGrower, et leurs
   huit `.fla`. Rien de tiers. `desert.swf` reprend les clips d'`attack.swf` avec des formes renumérotées : il a ses
   propres exports et ses rendus, identiques, sont notés comme doublons.
2. Alphabounce : tout le dossier du jeu était déjà couvert (`adtk.swf` = code seul). Sa première version, mini-jeu de
   KadoKado (`KadoKado/Games/Alphabounce`), est ajoutée sous la plateforme KadoKado : 34 clips, 270 formes,
   bitmaps.
3. `variant_of` : `swf_diff.py --shapes` détecte une version de travail aux formes redessinées, qui reçoit alors ses
   propres exports FFDec (§5.4).
4. Planches d'animation en WebP sans perte quand il est plus léger (`compact.py`, §5.6) : 113 Mo → 66 Mo pour les dix
   premiers jeux, pixels vérifiés identiques.

**2026-11-16** — CaféJeux (dossier `CafeJeux/`) : images du café (`bitmaps` : barman, murs, meubles, bornes,
consommations, personnages), images, SWF et `.fla` des treize jeux (Anticorp's, Bandas, Billard, Boum, Grapiz, Hordes,
La Ferme, Marbils, Opalus, Pâturage, Power 4, Trigolo, Utopiz). Bandas et Marbils partagent le même `gfx.swf` ; les
`gfx.swf` de Boum et Trigolo sont des versions de travail aux mêmes dessins ; ceux de La Ferme et Pâturage, aux formes
différentes, sont rendus à part. 2 487 ressources ; 22 479 en tout, `gen/` 317 Mo (CaféJeux 76 Mo, dont 23,5 Mo pour
le clip `mcGradient` du Hordes de CaféJeux : 64 images d'un dégradé plein écran).

**2026-11-16** — plateformes : CaféJeux et KadoKado rangent leurs jeux en sous-lignes (`parts`, §5.11, §7) ;
l'Alphabounce de KadoKado passe sous KadoKado (seul ce dossier est récupéré, `fetch`). Année de CaféJeux corrigée
d'après le README de l'archive (2007).

**2026-11-16** — Teacher Story (dossier `TeacherStory/`) : graphismes et sprites du client, icônes d'actions, site
(objets, compétences, annotations, ancêtres…), 151 sons et musiques, 3 réglages LabChirp (associés à leur son), sept
SWF et sept `.fla`. Planches découpées d'après `Manager.hx` (§5.7), numéros de travail écartés ; nouveaux réglages
de planche `marks` en rectangles, `gap` et `groups`. 3 590 ressources ; 26 069 en tout, `gen/` 331 Mo, `catalog.js`
14 Mo.

**2026-11-16** — Teacher Story : `corrector/gfx` parcouru (`paper.png`, la feuille de copie, manquait). Rockfaller
(dossier `Rockfaller/`, Rockfaller Journey) : atlas TexturePacker découpés d'après leur XML (§5.7, `atlas.py`,
`bleed`), mondes, tutoriel, icônes des applications, site (objets à collectionner, captures, textes par langue),
79 bruitages et 2 musiques, `loading.swf`. 1 116 ressources ; 27 186 en tout, `gen/` 341 Mo, `catalog.js` 15 Mo.

**2026-11-22** — Monster Hotel (dossier `MonsterHotel/`) : dix atlas TexturePacker découpés (décor de la rue,
décoration, monstres, chambres, interface), fonds, icônes des applications (dont celles de Noël), 155 icônes d'objets
et de distinctions tirées de la banque CastleDB `data/goals.img` (`cdb_images.py`, noms d'après `goals.cdb`),
209 sons (bruitages, ambiances, bonheur des clients, musiques). 1 578 ressources. Durée des sons mesurée pour tout le
catalogue (`audio.py`) et prise en compte par le tri par taille.

**2026-11-22** — Uppercup Football (dossier `Uppercup/`) : cinq atlas TexturePacker découpés (terrain, interface,
maillots, joueurs), `misc.png` découpée d'après `src/m/Game.hx` (ballon, fumée, grille de 16 px), `gfx.swf` (41 clips),
captures, 53 sons. 1 268 ressources ; 30 032 en tout, `gen/` 364 Mo, `catalog.js` 17 Mo.

**2026-11-22** — Dinoparc (dossier `Dinoparc/`, images du site : habillage, objets, récompenses, lieux, personnages,
smileys ; bannières Firefox et Habbo exclues) et La Bourinette (dossier `LaBourinette/`, images du site :
compétences, équipement, récompenses, soins, aide, interface de travail). Pas de SWF ni de son. 379 et 803
ressources ; 31 214 en tout, `gen/` 364 Mo, `catalog.js` 17 Mo.

**2026-11-22** — fichiers GIMP : lecteur `.xcf` écrit à la main (`xcf.py`, §5.6), sans installer GIMP ni paquet. Les
trois `.xcf` de La Bourinette donnent 4 images de plus (trois compositions et la capture non assombrie de
`maravision-explain`) ; le calque noir uni qui l'assombrit n'est pas une ressource. Lecture des `.gal` déplacée
dans `gal.py`.

**2026-11-22** — SkyWar (dossier `SkyWar/` : site, avatars, bitmaps et SWF du client, cinq `.fla`, le `.xcf` du bouton
« Img » ; drapeaux d'un jeu d'icônes tiers exclus) et Dinocard (dossier `Dinocard/` : illustrations des 389 cartes,
cadres, boosters, interface, icônes, douze SWF, onze `.fla`). 2 273 et 3 744 ressources ; 37 235 en tout, `gen/`
465 Mo (Dinocard 68 Mo, SkyWar 29 Mo), `catalog.js` 20 Mo.

**2026-11-22** — `.fla` binaires assemblés (§5.9) : la lecture de fla-decoder est corrigée (numéros des objets MFC,
tous les calques, masques et guides, unité des formes, bords droits, dégradés, images et instances CS3 et CS4,
bitmaps posés, filtres, modes de fusion) et vérifiée contre les SWF compilés depuis les mêmes `.fla`. Les brutes de
La Brute (`perso.fla`, `mini_perso.fla`), les icônes et le tableau d'armes de l'inventaire, les croquis de Dinocard,
les symboles d'Alphabounce, de CaféJeux, de SkyWar… sont composés entiers. Symboles SVG : La Brute 906 → 1 371,
Alphabounce 1 679 → 2 016, CaféJeux 1 648 → 1 970, SkyWar 800 → 984, CroqueMotel 318 → 445, Kingdom 156 → 232. XFL
d'Odyssey : point focal des dégradés radiaux. 38 998 ressources en tout, `gen/` 533 Mo, `catalog.js` 21 Mo.

**2026-11-23** — animations des `.fla` (§5.9, `fla_timeline.py`) : images clés, interpolations classiques
(accélération, sens et nombre de tours, point de transformation), lignes de temps des clips et graphiques placés,
cadence du document, pour les binaires comme pour les XFL ; vérifié image par image contre les SWF compilés. 2 965
symboles ont plusieurs images (72 798 en tout) et reçoivent une planche SVG jouée par la page (fiche et survol de la
grille), dont 839 pour Odyssey, 402 pour La Brute (les brutes `F` et `H` : une image par arme), 368 pour
Alphabounce. Le SVG statique d'un graphique placé montre désormais sa première image. 39 348 ressources, `gen/`
659 Mo (planches 122 Mo), `catalog.js` 21 Mo.

**2026-11-23** — DinoRPG (dossier `DinoRPG/`) : portraits animés des 102 PNJ (`.fla`, dont 97 XFL), combats
(`miniMonstres.fla` : 931 monstres animés, `gfx.fla`, `swf/gfx.swf`), carte et donjons (tuiles PNG, `gfx.fla`,
`gfx.swf` ; `djview.swf` en est une copie aux scripts près, `also`). Les dinoz eux-mêmes ne sont pas dans l'archive.
Rien d'exclu. 6 601 ressources dont 5 718 symboles (1 512 animés) ; 45 949 en tout, `gen/` 989 Mo (DinoRPG 331 Mo,
dont 142 Mo pour `miniMonstres.fla`), `catalog.js` 25 Mo.

**2026-11-28** — Hammerfest (dossier `Hammerfest/`, rendu public par Motion Twin avec son code source sous CC BY-NC-SA
4.0) : fonds des niveaux, décors, interface, plateformes, vues des 100 premiers niveaux, 3 musiques, dix SWF rendus
(`game.swf`, qui réunit les autres, n'apporte que ses clips différents), cinq `.fla`. Rien d'exclu. Un son identique
octet pour octet à un son déjà présent devient un doublon, aussi pour les sons des SWF (`game.swf` reprend les 21
bruitages de `_sounds.swf`) ; un son en flux vide (`-1.wav`, en-tête sans données) est ignoré. 4 917 ressources
(426 images, 212 clips, 4 244 formes et symboles dont 57 animés, 35 sons) ; 50 866 en tout, `gen/` 1 006 Mo
(Hammerfest 63 Mo), `catalog.js` 28 Mo.

**2026-11-30** — Miniville, Socrate et hors archive :
1. Miniville (dossier `Miniville/` : illustration de la ville, logo, `.fla` du jeu, `gfx.swf` et `client.swf` en
   version de travail) et Socrate (dossier `Socrate/` : la boule de `8ball.fla` et ses animations, motif de fond).
   Rien d'exclu. 1 355 et 70 ressources. Année de DinoRPG corrigée d'après la liste de Wikipédia (2007). Case « Sans
   formes » dans la barre d'outils : masque les formes des SWF et les symboles des `.fla` (`#formes=0`).
2. Hors archive (§5.10), copies d'archive.org sous licence Motion Twin rangées dans `extra/` : icônes Twinoid
   (récompenses, pictos, smileys, interface ; 1 642 fiches, les icônes déjà dans l'archive n'y sont que notées),
   dix-neuf jeux absents de l'archive, Tower Quest (licence Carpe Ludem / Motion Twin) et le site de Motion Twin ;
   chaque version de chaque adresse (`<nom>@<date>`). Tri du matériel tiers image par image (§5.10, §9) ; les fichiers
   servis sans extension de média prennent celle de leur type MIME.
3. Page : la liste des jeux sépare l'archive officielle des trois sections hors archive (Twinoid, jeux absents, site
   de Motion Twin ; `#section=…`), l'en-tête les compte à part, le pied de page donne la licence de chaque ensemble ;
   les longues adresses des collections passent à la ligne au lieu d'élargir le volet.
4. SWF des jeux hors archive : une version suivante ne rend que ses clips différents (`variant_of` + `version`) ;
   empreinte des formes SVG sans les numéros de motif et de bitmap : un dessin renuméroté devient un doublon, aussi
   dans l'archive (Hammerfest −201 formes, `game.swf` reprenant `_gfx.swf` ; Teacher Story −113 ; Hordes −55,
   `desert.swf` ; Studio Quiz −122). Catalogue : un doublon venu d'une planche sans jeu (`by_hash`) ne fait plus
   échouer la construction ; un bitmap ou un son au nom brouillé par l'obfuscateur (« 25_=[H%16… », Studio Quiz,
   Mini Troopers) est écrit sous son seul numéro, et la page encode « % », « # » et « ? » des chemins
   (`Hchain3D#.mp3` de Monster Hotel ne se chargeait pas). 51 884 ressources dans l'archive, 14 368 hors archive,
   66 252 en tout ; `gen/` 1 241 Mo
   (hors archive 283 Mo, dont Studio Quiz 142 Mo de planches d'animation), `extra/` 113 Mo, `catalog.js` 36 Mo.

**2026-12-12** — Pioupiouz et Naturalchimie 2 :
1. Pioupiouz (dossier `Pioupiouz/` : images du site, SWF et `.fla` du jeu et de l'éditeur de niveaux) : 2 299
   ressources (471 images, 6 GIF, 116 clips, 1 706 formes et symboles). `temple.swf` (jeu et éditeur) et
   `pioupiouz.swf` reprennent les dessins des autres SWF : seuls six éléments de `pioupiouz.swf` s'ajoutent. Les
   copies d'archive.org du site passent dans la nouvelle section « Compléments de l'archive » (`pioupiouz_site`) :
   755 fiches au lieu de 1 013, les fichiers identiques à ceux de l'archive n'étant plus notés que sur sa fiche.
2. Naturalchimie 2 (dossier `Naturalchimie2/` : client Flash et illustrations `com/`) : 3 195 ressources (121
   images, 139 clips, 2 918 formes et symboles, 17 sons) ; démonstration `botGame` en trois habillages, versions de
   travail en `variant_of`.
3. Bitmaps des `.fla` passés en revue (planche contact) : beaucoup d'images de référence d'autres auteurs (captures
   d'autres jeux, photos, illustrations) ; `exclude` vise désormais aussi un élément d'un `.fla` (`chemin.fla#nom`,
   bitmap, son ou symbole), 29 fiches retirées (§9). Les `.fla` des autres jeux sont à revoir de même.
4. Doublons avec les autres ensembles hors archive : Twinoid −9 fiches, site de Motion Twin −7, Naturalchimie −1.
   57 378 ressources dans l'archive, 14 093 hors archive, 71 471 en tout ; `gen/` 1 527 Mo (Naturalchimie 2 229 Mo,
   surtout les `.fla` des personnages), `catalog.js` 39 Mo.

**2026-12-12** — bitmaps des `.fla` des jeux intégrés avant Pioupiouz :
1. 1 371 bitmaps de seize jeux (Alphabounce, CaféJeux, CroqueMotel, Dinocard, DinoRPG, Hammerfest, Hordes,
   Intrusion, KadoKado, Kingdom, La Brute, Miniville, Odyssey, SkyWar, Socrate, Teacher Story) revus sur planches
   contact numérotées, les douteux à pleine taille. Une image aussi présente dans un SWF compilé du jeu (même
   taille, mêmes pixels à la compression près) a été publiée avec lui et reste ; les images `data:image` des
   symboles des `.fla` concernés sont comparées aux bitmaps exclus, et un symbole qui ne pose qu'un modèle part avec
   lui.
2. Exclus (§9) : 15 fiches et 5 copies. Alphabounce 2 (rendu 3D de la Terre et son symbole), Dinocard 7 (Yoda,
   Superman, Sakura de Naruto et sa copie en fichier, deux morceaux d'illustrations, tatouage tribal), DinoRPG 6
   (capture de Goldorak, deux créatures peintes, un croquis, deux symboles). Rien de tiers dans les autres jeux.
3. 57 363 ressources dans l'archive, 14 093 hors archive, 71 456 en tout ; `gen/` environ 1 526 Mo, `catalog.js`
   39 Mo ; `build_catalog.py` 1 h 05 avec les caches remplis.

**2026-12-13** — Fever et boîtes des jeux de Twinoid :
1. Fever (dossier `Muxxu/Fever` : client, mini-jeux, site) : 5 371 ressources (1 208 images, 2 GIF, 53 animations
   GraphicsGale, 645 clips, 3 463 formes et symboles), pas de son. Les huit planches du client sont découpées d'après
   `clients/run/src/Gfx.hx` (`pix_store.py`, §5.7) : 736 morceaux nommés par le code. `clients/run/swf/game.swf`
   réunit les SWF des mini-jeux (tous ses éléments sont des doublons) ; `www/swf/<langue>/game.swf` (noms brouillés)
   et `clients/viewer/swf/game.swf` reprennent les mêmes dessins sous d'autres numéros (contenus comparés) et ne sont
   pas rendus. 206 bitmaps des `.fla` revus sur planche contact : une capture d'écran de bureau exclue (§9). Exports
   et rendus environ 25 minutes.
2. Les copies d'archive.org du site passent dans « Compléments de l'archive » (`fever_site`) : 5 fiches au lieu de
   40. Les icônes du site déjà dans l'archive retirent aussi 77 fiches de Twinoid.
3. Boîtes des jeux de l'accueil de Twinoid (`twinoid_icons.py --boxes`, §5.10) : 44 boîtes relevées sur 440 pages,
   41 copiées ; 37 fiches dans « Boîtes des jeux », 4 identiques à un fichier de l'archive (Snake, Fever, Teacher
   Story, Rockfaller) et notées sur sa fiche ; la boîte de Tower Quest rejoint son ensemble (6 fiches).
4. 62 734 ressources dans l'archive, 14 019 hors archive, 76 753 en tout ; `gen/` 1 601 Mo (Fever 75 Mo),
   `catalog.js` 42 Mo ; `build_catalog.py` 1 h 19 avec les caches remplis.

**2026-12-23** — Naturalchimie complété par les copies d'Eternaltwin :
1. Demande : les sons de la partie (rideau, récolte, wombat), chargés depuis `data.naturalchimie.com/sfx/` et absents
   des SWF. `SoundManager.hx` donne leurs noms ; 17 restent introuvables (§10).
2. GitLab de Naturalchimie 3 (§5.10) : 104 fichiers repris par `gitlab_mirror.py`, empreintes contrôlées : 13 musiques
   (la quatorzième, `sk1`, était déjà là), 47 décors, 34 images du site sans adresse attestée, 2 icônes, 8 SWF. Les 17
   bruitages de `sfx/game` sont ceux de `sound.swf`, déjà extraits. L'album de khinsider reprend les mêmes 13 pistes.
3. Naturalchimie passe de 2 544 à 3 523 fiches : 1 041 nouvelles, 62 anciennes repliées sur un dessin identique des
   nouveaux SWF (contenus comparés). `chouettex`, `enfa` et `guildian`, identiques à des images de Naturalchimie 2,
   sont notés sur leur fiche.
4. 62 734 ressources dans l'archive, 14 998 hors archive, 77 732 en tout ; `catalog.js` 43 Mo.
5. Page : jeux par ordre alphabétique dans chaque section ; la colonne de gauche ne bouge plus au clic (`keepPlace`,
   `app.js` : le bouton cliqué reste à la même hauteur, position gardée aussi en fermant le volet sur mobile).

**2026-12-23** — ce que le GitLab d'Eternaltwin a de plus que l'archive (§5.10) :
1. Nouveaux ensembles dans « Compléments de l'archive » : DinoRPG (site) 6 756 fiches (dinoz, monstres, lieux,
   objets), Hordes (site) 946, KadoKado (site) 786. Une image identique à celle de l'archive est notée
   sur la fiche de l'archive.
2. Ensembles complétés : Tower Quest (861 fiches au lieu de 6, dont 9 musiques), Mini Troopers (891),
   Popotamo (325), CroqueMonster (1 342), Arkadeo (468), site de Motion Twin (icône de Dinocard).
   Naturalchimie (3 605) reçoit sept fichiers de Flashpoint et d'Arquivo.pt.
3. Construction : jeux de l'archive en parallèle (`MT_JOBS`) et `--hors-archive` ; les fiches de l'archive sont restées
   les mêmes, comparées une par une à celles de la construction précédente.
4. Page : une sous-catégorie sans ressource n'a plus de ligne (dix sous Twinoid, dont toutes les images sont sur les
   fiches des jeux de l'archive).
5. Twinoid : fiches des jeux (264 fiches) et fichiers de travail de Frutiparc (1 372 fiches au lieu de 1 334), PSD compris.
6. SWF et images des sites de Hammerfest (86 fiches), CaféJeux (537), La Brute (501), Dinoparc (333),
   Miniville (71), Mush (472), Socrate (88) et Teacher Story (276) ; 148 images de Hordes retrouvées sur archive.org.
7. 62 734 ressources dans l'archive, 27 776 hors archive, 90 510 en tout ; catalogue 53 Mo.
8. Catalogue découpé : `catalog.js` ne garde que les jeux, les fiches passent dans `catalog/<jeu>.js` (§8).
9. Section « Captures de jeux » (§5.10) : 661 images de 49 jeux, regroupées à l'affichage ; 119 ressources d'origine non
   prouvée, signalées : 95 captures, un bandeau, 10 sons de MotionBall 2 et 13 de Studio Quiz. 27 895 ressources hors
   archive, 90 629 en tout.

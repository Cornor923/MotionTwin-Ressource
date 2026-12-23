"""Construit catalog.js : toutes les ressources graphiques et sonores officielles des jeux listés dans games.json.

usage : python build_catalog.py [--hors-archive]  (depuis n'importe où ; MT_WORK = dossier des exports FFDec et rendus,
                                            MT_JOBS = jeux de l'archive traités en même temps, 4 au plus par défaut ;
                                            --hors-archive : jeux de `extra/` seulement, voir main())
Sources : fichiers de l'archive Motion Twin (référencés sur place), animations GraphicsGale décodées, clips Flash
rendus par render_symbols.py, formes SVG / bitmaps / sons exportés par FFDec (rebuild.py), copiés dans gen/, morceaux
des planches découpées (sheets.py), modèles 3D (models.py), réglages de son LabChirp (.lch, avec le son du même nom),
symboles, bitmaps et sons des .fla (fla_items.py).
"""
import collections, fnmatch, hashlib, json, os, pickle, re, shutil, subprocess, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'flash'))
import audio, cdb_images, fla_items, gal, gitlab_mirror, models, parts, presets, sheets, swf_items, wayback, xcf

WORK = os.environ.get('MT_WORK', os.path.join(os.path.expanduser('~'), 'motiontwin-assets-work'))
GEN = os.path.join(ROOT, 'gen')
STATE = os.path.join(WORK, 'catalogue', 'archive.pickle')  # fiches des jeux de l'archive, pour --hors-archive
RASTER = {'.png', '.jpg', '.jpeg', '.gif', '.bmp', '.ico', '.webp', '.tga', '.psd'}  # .tga, .psd : copie PNG dans gen/
AUDIO = {'.mp3', '.wav', '.ogg'}


def rel(p):
    return os.path.relpath(p, ROOT).replace(os.sep, '/')


def pixel_hash(im):
    im = im.convert('RGBA')
    return hashlib.sha1(b'%dx%d' % im.size + im.tobytes()).hexdigest()


def premultiplied(im):
    a = np.asarray(im.convert('RGBA'), dtype=np.int32)
    return np.dstack([a[..., :3] * a[..., 3:] // 255, a[..., 3:]])


def collection(game, path):
    best = ''
    for prefix in game['collections']:
        if (path == prefix or path.startswith(prefix + '/')) and len(prefix) > len(best):
            best = prefix
    if not best and game.get('local'):  # [<jeu>/]<site>/<dossier> : collection = site et dossier d'origine
        folder = os.path.dirname(path)
        return (folder.split('/', 1)[-1] if game.get('parts') else folder) or 'Racine'
    return game['collections'][best] if best else os.path.dirname(path) or 'Racine'


def words(*parts):
    """mots-clés de recherche : chaque nom entier et ses morceaux (mcHeroRun -> mcherorun, mc, hero, run)"""
    out = []
    for p in parts:
        out.append(str(p))
        out += [w for w in re.split(r'[^0-9A-Za-zÀ-ÿ]+|(?<=[a-z])(?=[A-Z])', str(p)) if w]
    return sorted({w.lower() for w in out})


SEEN = {}  # empreinte des pixels -> ressource, tous jeux confondus (pour les jeux `local`)


class Game:
    def __init__(self, cfg, archive, repo):
        self.cfg = cfg
        self.base = os.path.join(archive, cfg['folder'])
        self.repo = repo
        self.origin, self.names = {}, {}
        if cfg.get('local'):  # dossier du dépôt hors de l'archive : copies d'archive.org (wayback.py)
            self.base = os.path.join(ROOT, cfg['local'])
            self.origin = json.load(open(os.path.join(self.base, 'sources.json'), encoding='utf-8'))
            self.origin.update(gitlab_mirror.load(self.base))  # copies reprises d'un GitLab d'Eternaltwin
            names = os.path.join(self.base, 'names.json')  # noms des récompenses (Twinoid)
            self.names = json.load(open(names, encoding='utf-8')) if os.path.exists(names) else {}
        self.items = []
        self.by_hash = {}
        self.by_size = {}
        self.clips = {}  # chemin du SWF -> id -> (ressource, empreinte du rendu)
        self.svg_seen = {}  # empreinte d'un SVG -> ressource

    def source_url(self, path):
        o = self.origin.get(path.split('#')[0])
        if o and o.get('mirror'):
            return o['page']
        if o:  # copie de la Wayback Machine
            return 'https://web.archive.org/web/%s/%s' % (o['capture'], o['url'])
        return '%s/blob/main/%s/%s' % (self.repo, self.cfg['folder'], path)

    def copied_from(self, path):
        """copie hors archive : adresse d'origine, puis date de capture ou dépôt GitLab et preuve"""
        o = self.origin[path]
        return dict(origin=o['url'], **{k: o[k] for k in (('mirror', 'commit', 'proof') if o.get('mirror') else ('capture',))})

    def provenance(self, item, path):
        """copie hors archive : origine du fichier, nom et description (récompense, musique)"""
        named = self.names.get(path, {})
        if path in self.origin:
            item['x'] = dict(self.copied_from(path), **({'desc': named['d']} if named.get('d') else {}))
            if named.get('n'):
                item['n'] = named['n']
        return item

    def excluded(self, path):
        return any(fnmatch.fnmatch(path, pat) for pat in self.cfg.get('exclude', []))

    def excluded_part(self, ref):
        """élément tiers d'un SWF : `chemin.swf#bitmap12`, `#shape12`, `#sound12` ou `#12` (clip) dans exclude"""
        return any('#' in pat and fnmatch.fnmatch(ref, pat) for pat in self.cfg.get('exclude', []))

    def add(self, item, phash=None):
        item.setdefault('c', collection(self.cfg, item['p'].split('#')[0]))
        item['g'] = self.cfg['id']
        item['i'] = '%s:%s' % (self.cfg['id'], item['i'])
        if phash:
            first = self.by_hash.get(phash)
            if first is None and self.cfg.get('local'):  # déjà dans l'archive Motion Twin (autre jeu)
                first = SEEN.get(phash)
            if first is not None:
                same = first.get('g', item['g']) == item['g']  # by_hash : ce jeu (entrées sans `g` comprises)
                first.setdefault('dup', []).append(item['p'] if same else '%s : %s' % (self.cfg['name'], item['u']))
                return
            self.by_hash[phash] = item
            SEEN.setdefault(phash, item)
        self.items.append(item)

    def scan(self):
        own = {e['file'] for e in self.cfg.get('sheets', []) + self.cfg.get('models', [])}  # traités à part
        for top in self.cfg['scan']:
            for dirpath, _, files in os.walk(os.path.join(self.base, top)):
                for fn in sorted(files, key=lambda f: (f.lower().endswith('.gal'), f)):  # .gal après son PNG
                    full = os.path.join(dirpath, fn)
                    path = os.path.relpath(full, self.base).replace(os.sep, '/')
                    ext = os.path.splitext(fn)[1].lower()
                    if self.excluded(path) or path in own:
                        continue
                    if ext in RASTER:
                        self.raster(full, path)
                    elif ext == '.svg':
                        self.add(dict(i=path, t='svg', n=os.path.splitext(fn)[0], s=rel(full), p=path,
                                      z=os.path.getsize(full), u=self.source_url(path)))
                    elif ext in AUDIO:
                        self.add(self.provenance(
                            dict(i=path, t='snd', n=os.path.splitext(fn)[0], s=rel(full), p=path,
                                 z=os.path.getsize(full), u=self.source_url(path)), path))
                    elif ext == '.gal':
                        gal.add(self, full, path, sys.modules[__name__])
                    elif ext == '.xcf':
                        xcf.add(self, full, path, sys.modules[__name__])
                    elif ext == '.lch':
                        self.add(presets.item(self, full, path, sys.modules[__name__]))

    def raster(self, full, path):
        try:
            im = Image.open(full)
            n = 1 if path.lower().endswith('.psd') else getattr(im, 'n_frames', 1)  # PSD : image composée
            w, h = im.size
            ph = pixel_hash(im)
        except Exception as e:
            print('  illisible', path, e)
            return
        t = 'gif' if n > 1 else 'img'
        item = dict(i=path, t=t, n=os.path.splitext(os.path.basename(path))[0], s=rel(full), p=path, w=w, h=h,
                    f=n, z=os.path.getsize(full), fmt=os.path.splitext(path)[1][1:].upper(), u=self.source_url(path))
        self.provenance(item, path)
        if path.lower().endswith(('.tga', '.psd')):  # illisibles par le navigateur : copie PNG, fichier d'origine en `o`
            out = os.path.join(GEN, self.cfg['id'], 'conv', path + '.png')
            os.makedirs(os.path.dirname(out), exist_ok=True)
            im.convert('RGBA').save(out, optimize=True)
            item.update(s=rel(out), o=rel(full))
        if ph not in self.by_hash:
            self.by_size.setdefault((w, h), []).append((item, full))
        self.add(item, ph)

    def same_as_file(self, im):
        """image d'archive identique à `im` (bitmap Flash : alpha prémultiplié, arrondi à 1 près)"""
        mine = premultiplied(im)
        for item, full in self.by_size.get(im.size, []):
            if int(np.abs(premultiplied(Image.open(full)) - mine).max()) <= 1:
                return item
        return None


def git_commit(path):
    out = subprocess.run(['git', '-C', path, 'rev-parse', 'HEAD'], capture_output=True, text=True)
    return out.stdout.strip() or None


def build_game(gcfg, archive, repo):
    """un jeu -> (entrée de `games`, ressources, images vues la première fois dans ce jeu : empreinte -> ressource)"""
    t0, known = time.time(), set(SEEN)
    g = Game(gcfg, archive, repo)
    sheets.register(g, sys.modules[__name__])
    g.scan()
    presets.pair(g)
    sheets.add_sheets(g, sys.modules[__name__])
    for extra in (models.add_models, cdb_images.add):  # modèles 3D, banques d'images CastleDB
        extra(g, sys.modules[__name__])
    swfs = wayback.swf_entries(gcfg)
    for entry in swfs:
        swf_items.add_swf(g, entry, sys.modules[__name__])
    fla_items.add_fla(g, sys.modules[__name__])
    sheets.finish(g)
    for it in g.items:
        it.setdefault('k', words(it['n']))
        audio.measure(it, ROOT)  # durée des sons (`dur`, en secondes)
    parts.assign(gcfg, g.items)
    # origine des fichiers dont viennent clips, formes, morceaux de planche et symboles : une fois par fichier
    parents = {(it.get('x') or {}).get(k) for it in g.items for k in ('swf', 'sheet', 'fla')}
    origins = {p: g.copied_from(p) for p in sorted(parents - {None}) if p in g.origin}
    game = dict(id=gcfg['id'], name=gcfg['name'], year=gcfg['year'], folder=gcfg['folder'],
                summary=gcfg['summary'], notes=gcfg.get('notes', []), count=len(g.items),
                swf=[dict(file=e['file'], also=e.get('also', [])) for e in swfs],
                **{k: gcfg[k] for k in ('license', 'section') if k in gcfg},  # hors archive
                **(dict(origins=origins) if origins else {}),
                **parts.summary(gcfg, g.items))
    print('== %s : %d ressources %s, %.0f s' % (gcfg['name'], len(g.items),
                                               dict(collections.Counter(it['t'] for it in g.items)), time.time() - t0),
          flush=True)
    return game, g.items, {h: it for h, it in SEEN.items() if h not in known}


def archive_key(first, commit):
    """ce dont dépendent les fiches des jeux de l'archive : le commit de l'archive et leur entrée, textes à part"""
    return commit, [{k: v for k, v in g.items() if k not in ('name', 'summary', 'notes')} for g in first]


def build_archive(first, archive, repo):
    """jeux de l'archive : indépendants, chacun dans son processus ; remplit SEEN dans l'ordre de games.json"""
    games, items = [], []
    jobs = int(os.environ.get('MT_JOBS', 0)) or max(1, min(4, (os.cpu_count() or 2) // 2))
    with ProcessPoolExecutor(jobs) as pool:
        for job in [pool.submit(build_game, g, archive, repo) for g in first]:
            game, found, seen = job.result()
            games.append(game)
            items += found
            for phash, item in seen.items():
                SEEN.setdefault(phash, item)
    return games, items


def main():
    """--hors-archive : ne refait que les jeux `local`, ceux de l'archive sont repris de la dernière construction
    complète (à ne pas utiliser après un changement des outils ou des rendus de l'archive)"""
    t0 = time.time()
    cfg = json.load(open(os.path.join(ROOT, 'games.json'), encoding='utf-8'))
    archive = os.path.join(ROOT, cfg['archive'])
    commit = git_commit(archive)
    first = [g for g in cfg['games'] if not g.get('local')]
    local = [g for g in cfg['games'] if g.get('local')]
    assert cfg['games'] == first + local, "games.json : les jeux de l'archive d'abord, puis les jeux `local`"
    key = archive_key(first, commit)
    if '--hors-archive' in sys.argv[1:]:
        with open(STATE, 'rb') as f:
            state = pickle.load(f)
        assert state['key'] == key, "les jeux de l'archive ont changé : relancer sans --hors-archive"
        games, items = state['games'], state['items']
        SEEN.update(state['seen'])
        for game, gcfg in zip(games, first):
            game.update(name=gcfg['name'], summary=gcfg['summary'], notes=gcfg.get('notes', []))
        for name in set(os.listdir(GEN)) - {g['id'] for g in first}:
            shutil.rmtree(os.path.join(GEN, name))
    else:
        shutil.rmtree(GEN, ignore_errors=True)  # gen/ ne contient que ce que ce catalogue référence
        games, items = build_archive(first, archive, cfg['repo'])
        os.makedirs(os.path.dirname(STATE), exist_ok=True)
        with open(STATE, 'wb') as f:
            pickle.dump(dict(key=key, games=games, items=items, seen=SEEN), f)
    for gcfg in local:  # jeux hors archive : dans l'ordre, une image déjà vue se replie sur la fiche qui la porte
        game, found, _ = build_game(gcfg, archive, cfg['repo'])
        games.append(game)
        items += found
    catalog = dict(generated=time.strftime('%Y-%m-%d'), repo=cfg['repo'], commit=commit,
                   license=cfg['license'], games=games, items=items)
    with open(os.path.join(ROOT, 'catalog.js'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('window.MT_CATALOG = ')
        json.dump(catalog, f, ensure_ascii=False, separators=(',', ':'))
        f.write(';\n')
    print('%d ressources, %.1fs' % (len(items), time.time() - t0))


if __name__ == '__main__':
    main()

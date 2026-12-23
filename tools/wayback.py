"""Jeux et sites de Motion Twin absents de l'archive : copies que la Wayback Machine (archive.org) a gardées des
fichiers (images, SWF, sons) servis par leurs sites. Chaque ensemble est un jeu `local` de games.json (extra/<id>).

usage :
  python tools/wayback.py --discover [id…]   relevé (API CDX d'archive.org) -> extra/<id>/captures.json (un relevé
                                             déjà fait n'est refait qu'avec --force)
  python tools/wayback.py --refilter [id…]   filtres modifiés (THIRD_PARTY, SETS) : les réappliquer aux relevés
  python tools/wayback.py [id…]              téléchargement -> extra/<id>/<site>/<chemin>, extra/<id>/sources.json
Sans id : tous les ensembles de SETS. Relevé : captures réussies avant 2021 (fin de Flash ; plusieurs domaines ont
changé de mains depuis) ou entre les dates propres à l'ensemble (années où le domaine était à Motion Twin), sans les
envois des membres (avatars, images de profil, pièces jointes) ni les éléments tiers ; la première capture de chaque
adresse, puis chaque contenu différent servi ensuite à la même adresse (dessin refait, corrigé : <nom>@<date>) ; une
même image servie par le site et par son serveur `data.` n'est gardée qu'une fois, une icône déjà relevée pour la
catégorie Twinoid (twinoid_icons.py) n'est pas reprise. Téléchargement :
https://web.archive.org/web/<horodatage>id_/<adresse>, le fichier tel que servi ; trois requêtes à la fois, une
seconde entre deux pour chacune ; un fichier déjà téléchargé n'est pas refait.
"""
import base64, hashlib, json, os, re, sys, time, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EXTRA = os.path.join(ROOT, 'extra')
UNTIL = '2021'
# id -> domaines (sous-domaines compris) et, s'il le faut, sites gardés (les autres sous-domaines sont des pages de
# membres), motif d'adresses écartées en plus de THIRD_PARTY, dates de début (`since`, domaine repris par Motion Twin)
# et de fin (`until`, domaine passé à d'autres avant 2021)
# motion-twin.com (blog, divers) : photos (locaux, salons, équipe, objets), passages à la télé et revue de presse,
# logos, jeux et livres d'autres sociétés (festivals, médias, Haxe, Neko, Totoro, Café Salé…), wiki de fans
# (Twinpedia), drapeaux, carnets de croquis photographiés ; sites partenaires (Twinpedia, Formula Wan, Prizee, Pet-iz,
# Mon Zoo) ; parmi les portraits de l'équipe de 2007, une photo et un portrait d'Einstein
MT_SITE = (r'FJV2010|/press/revue/|/blog/carnets/|/webflashfestival\.|/gfx/avatars/(bumdum|warp)\.|'
           r'/projects/badass/flag_|'
           r'data\.motion-twin\.com/pq\d\.|/gfx/screens/(formulawan|prizee|twinpedia)\.|/gfx/news/formulawan\.|'
           r'/img/(bsoule|ncannasse|petiz_off|prizee_off|zoo_off)\.|/news/(fjv|cfsl[^/]*)\.|'
           r'/gfx/misc/webflash\d+\.|/fnac2009/img/cfsl\.|/fjv2008/logos\.|'
           r'/blog/(Locaux-yukas-MT|armageddon|atalan\d|bo1|bonneanne_03|cafesale3|capferret|conf\d|dont_look_back|'
           r'fjv_stand2010|fotos_fjv|gateau_motion_twin|hammerfest_0[37]|haxe|hordes_cafetiere|lemouv|maxoe|'
           r'motiontwintv7|neko_logo|nolife\d?|onlinegamer|picooz|presse_ecrite_hordes|relite_hammerfest|'
           r'resident|revue-de-presse|rpgmagazine|stickers|totoro|tv7|twinpedia|virgin17|zombis_\d+)\.|'
           r'/misc/(PICT0025|artbook_mockshot_01_1000|bentoGeek|billets|chocap|conferencia|contrat|dellmen|'
           r'equipe_maintenance_\d|fans|gatopiou|gnt|logofjv|relite|rennes|residentCrab|reunionMT|revioo|stand\d|'
           r'touran|tuber)\.')
TQ = r'|/news/Vignette-TQ\.'  # vignette de Tower Quest : ensemble towerquest
SETS = {
    'frutiparc': dict(domains=['frutiparc.com'], hosts=r'^(img\.|swf\.)?frutiparc\.com$'),
    'monlapin': dict(domains=['monlapin.net', 'miconejo.net'], since='20041130',  # repris par Motion Twin
                     exclude=r'/forum/images/'),  # forum phpBB (images du logiciel)
    'naturalchimie': dict(domains=['naturalchimie.com', 'naturalchemist.com']),
    'pioupiouz': dict(domains=['pioupiouz.com']),
    'popotamo': dict(domains=['popotamo.com']),
    'croquemonster': dict(domains=['croquemonster.com']),
    'studioquiz': dict(domains=['quiz.muxxu.com']),
    'hyperliner': dict(domains=['hyperliner.com']),
    'antiville': dict(domains=['antiville.fr'], exclude=r'/__ovh/'),  # images du jeu servies par chaque ville
    'carapass': dict(domains=['carapass.com'], since='2008'),  # avant, et carapass.fr : service d'une autre société
    'conquisla': dict(domains=['conquisla.com'], until='2010'),
    'fever': dict(domains=['fever.muxxu.com']),
    'majority': dict(domains=['majority.muxxu.com']),
    'motionball2': dict(domains=['mb2.muxxu.com']),
    'minitroopers': dict(domains=['minitroopers.fr', 'minitroopers.com', 'minitroopers.net', 'minitroopers.es'],
                         hosts=r'^(data\.)?minitroopers\.\w+$'),
    'arkadeo': dict(domains=['arkadeo.com']),
    'streetwriter': dict(domains=['street-writer.com']),
    'braziball': dict(domains=['braziball.com'], hosts=r'^(data\.)?braziball\.com$'),  # ww11. : domaine parqué
    'drakarnage': dict(domains=['drakarnage.com']),
    # développé par Carpe Ludem, édité par Motion Twin (Muxxu, 2011) : son site, ses bannières de Muxxu et sa boîte de
    # l'accueil de Twinoid (retirées des icônes Twinoid ; boîte relevée par twinoid_icons.py --boxes) et sa vignette
    # des actualités de Motion Twin ; avant 2023 (page de fermeture, logo de Motion Twin) ; towerquest.com : autres
    # sociétés
    'towerquest': dict(domains=['towerquest.muxxu.com', 'data.muxxu.com/img/games/towerquest/',
                                'twinoid.com/file/122_4dcb.png', 'data.motion-twin.com/news/Vignette-TQ'],
                       since='2011', until='2023'),
    'motiontwin': dict(domains=['motion-twin.com'], hosts=r'^(data\.|support\.|presse\.|aquapub\.|pub\.|phptal\.)?'
                                                         r'motion-twin\.com$', exclude=MT_SITE + TQ),
    # site de Hordes (images sous /gfx/) : complète les copies reprises du GitLab d'Eternaltwin (mirrors.json) ;
    # `only_missing` : seulement les contenus que rien d'autre n'a, ni le dossier de l'archive ainsi nommé
    'hordes': dict(domains=[h + '/gfx/' for d in ('hordes.fr', 'die2nite.com', 'zombinoia.com', 'dieverdammten.de')
                            for h in (d, 'data.' + d)], only_missing='Hordes',
                   # logos de presse, de prix et du PEGI, drapeaux génériques, couverture d'un livre Disney, photo d'une
                   # personne tirée d'une vidéo (fond du lecteur de l'accueil)
                   exclude=r'/gfx/press/|gn_award|/gfx/design/(pegi\.gif|flag_(de|fr|uk|us)\.png|bg_video_offline\.)|'
                           r'/gfx/art/hunterBook\.'),
}
# envois des membres, éléments tiers (badges des boutiques d'applications et des navigateurs, réseaux sociaux,
# drapeaux génériques, pages d'erreur de Cloudflare, logos de sites partenaires, photos de lots de concours,
# icônes des listes de dossiers d'Apache, badges « Haxe powered » et du W3C, logos de YouTube, d'Android et
# d'Apple), polices SVG (Font Awesome…)
THIRD_PARTY = re.compile(r'imgup\.|/usrimg/|/img/fb/|/wp-content/|/pipermail/|/(social|n?flags)/|app_?store|'
                         r'app_google|gplay|amazon|facebook|gplus|twitter|rss[-.]|/pixel\.gif$|/cdn-cgi/|'
                         r'/fonts?/[^/]*\.svg|/partners/|/prizes/|://[^/]+/icons/|firefox|safari|haxe_powered|'
                         r'/bar/haxe\.|css-button|xhtml-button|youtube|ff2b80x15|/img/(android|apple)\.png', re.I)
MAGIC = (b'GIF87a', b'GIF89a', b'\x89PNG\r\n\x1a\n', b'\xff\xd8', b'BM', b'\x00\x00\x01\x00',  # images
         b'FWS', b'CWS', b'ZWS', b'ID3', b'\xff\xfb', b'\xff\xf3', b'RIFF', b'OggS')  # SWF, sons


def host_path(url):
    """adresse -> (site sans « www. » ni port, chemin sans paramètres) ; une image relayée par le proxy de Twinoid
    est rendue à son site d'origine"""
    p = urllib.parse.urlsplit(url)
    host = re.sub(r'^www\.', '', (p.hostname or '').lower())
    path = urllib.parse.unquote(p.path).lstrip('/')
    if host == 'data.twinoid.com' and path.startswith('proxy/'):
        host, path = path.split('/', 2)[1:]
        host = re.sub(r'^www\.', '', host.lower())
    return host, re.sub(r'/+', '/', path)


def local_path(url):
    host, path = host_path(url)
    return '%s/%s' % (host, re.sub(r'[<>:"|?*\\]', '_', path))


def key(url):
    """même fichier servi par le site et par son serveur `data.`"""
    host, path = host_path(url)
    return re.sub(r'^data\.', '', host), path


def cdx(target, match='domain', collapse='urlkey', since='', until=UNTIL):
    """captures réussies d'images, de SWF et de sons d'un domaine (ou d'un dossier, `match='prefix'`) entre deux
    dates : [(adresse, horodatage, type, empreinte du contenu)], la première de chaque adresse (ou de chaque version,
    `collapse='digest'`)"""
    url = ('https://web.archive.org/cdx/search/cdx?url=%s&matchType=%s&filter=statuscode:200'
           '&filter=mimetype:(image/.*|application/x-shockwave-flash|audio/.*)&collapse=%s&from=%s&to=%d'
           '&fl=original,timestamp,mimetype,digest&output=json&limit=200000'
           % (target, match, collapse, since, int(until[:4]) - 1))
    for attempt in range(8):
        try:
            with urllib.request.urlopen(url, timeout=300) as r:
                return [tuple(row) for row in json.loads(r.read() or b'[]')[1:]]
        except Exception as e:  # archive.org surchargé ou connexions refusées un moment : attendre et réessayer
            print('  %s : %s, nouvel essai' % (target, e), flush=True)
            time.sleep(60 * (attempt + 1))
    return None


def versioned(path, stamp, used):
    """chemin d'une version suivante : <nom>@<date>.<ext> (date et heure si deux versions le même jour)"""
    for when in (stamp[:8], stamp):
        out = re.sub(r'(\.\w+)?$', lambda m: '@%s%s' % (when, m.group(0)), path, 1)
        if out not in used:
            used.add(out)
            return out
    return None


def with_versions(found, ident, place, base=None):
    """captures [(adresse, horodatage, type, empreinte)] -> lignes de captures.json : la première capture de chaque
    fichier ([adresse, horodatage, type]) puis chaque autre contenu servi à la même adresse (redessiné, corrigé :
    [adresse, horodatage, type, chemin], rangé à côté du premier sous <nom>@<date>). `ident` : adresse -> fichier.
    Avec `base` (fichier -> ligne déjà relevée, twinoid_icons) : seulement les autres versions de ces fichiers"""
    groups = {}
    for cap in sorted(found, key=lambda r: r[1]):
        groups.setdefault(ident(cap[0]), []).append(cap)
    heads, later = [], []
    for k, caps in groups.items():
        if base is None:
            head, ref = list(caps[0][:3]), caps[0]
            heads.append(head)
        elif k in base:  # contenu de référence : la capture déjà retenue (ou la suivante)
            head = base[k]
            ref = next((c for c in caps if c[1] >= head[1]), caps[-1])
        else:
            continue
        seen = {ref[3]}
        for cap in caps:
            if cap[3] not in seen:
                seen.add(cap[3])
                later.append((place(head[0]), cap))
    rows = sorted(heads)
    used = {place(r[0]) for r in (rows if base is None else base.values())}
    for path, (url, stamp, mime, _) in sorted(later, key=lambda x: (x[0], x[1][1])):
        path = versioned(path, stamp, used)
        if path:
            rows.append([url, stamp, mime, path])
    return rows


def versions_of(rows, place):
    """autres versions des fichiers déjà relevés (lignes [adresse, horodatage, type]) : un relevé CDX par dossier"""
    norm = lambda u: re.sub(r'^\w+://(www\.)?|:80(?=/)|[?#].*$', '', u).lower()  # noqa: E731
    base = {norm(r[0]): r for r in rows}
    found = []
    for k, folder in enumerate(sorted({b.rsplit('/', 1)[0] + '/' for b in base}), 1):
        caps = cdx(folder, 'prefix', 'digest')
        if caps is None:
            print('  %s : relevé impossible, à relancer' % folder, flush=True)
            return None
        found += caps
        if k % 20 == 0:
            print('  %d dossiers' % k, flush=True)
        time.sleep(2)
    return with_versions(found, norm, place, base)


def filters(sid):
    """adresse, horodatage -> gardée ? (dates, éléments tiers, adresses écartées, sites gardés, icônes Twinoid)"""
    cfg = SETS[sid]
    twinoid = os.path.join(EXTRA, 'twinoid', 'captures.json')
    known = {key(r[0]) for r in json.load(open(twinoid, encoding='utf-8'))} if os.path.exists(twinoid) else set()

    def wanted(url, stamp):
        host, path = host_path(url)
        return not (not cfg.get('since', '') <= stamp < cfg.get('until', UNTIL) or THIRD_PARTY.search(url)
                    or key(url) in known or not path
                    or (cfg.get('hosts') and not re.match(cfg['hosts'], host))
                    or (cfg.get('exclude') and re.search(cfg['exclude'], url)))
    return wanted


def save(sid, rows):
    os.makedirs(os.path.join(EXTRA, sid), exist_ok=True)
    with open(os.path.join(EXTRA, sid, 'captures.json'), 'w', encoding='utf-8') as f:
        json.dump(rows, f, ensure_ascii=False, indent=0)


def known_roots(folder):
    """dossiers dont les contenus ne sont pas repris par un ensemble `only_missing`"""
    return [EXTRA, os.path.join(ROOT, 'sources', 'WebGamesArchives', folder)]


def mirrored(sid):
    """chemins des fichiers d'un ensemble repris d'un GitLab (gitlab_mirror.py)"""
    path = os.path.join(EXTRA, sid, 'mirrors.json')
    return set(json.load(open(path, encoding='utf-8'))['fichiers']) if os.path.exists(path) else set()


def contents(sid, folder):
    """empreintes (SHA-1 en base32, comme l'API CDX) des fichiers des autres ensembles, des copies reprises d'un GitLab
    et du dossier de l'archive ; les fichiers de ce relevé lui-même (sources.json) ne comptent pas, pour qu'un relevé
    refait les retrouve"""
    path = os.path.join(EXTRA, sid, 'sources.json')
    mine = json.load(open(path, encoding='utf-8')) if os.path.exists(path) else {}
    mine = {os.path.normcase(os.path.abspath(os.path.join(EXTRA, sid, rel))) for rel in mine}
    found = set()
    for root in known_roots(folder):
        if not os.path.isdir(root):
            print('  absent, non comparé : %s' % os.path.relpath(root, ROOT), flush=True)
        for dirpath, _, files in os.walk(root):
            for fn in files:
                path = os.path.join(dirpath, fn)
                if os.path.normcase(os.path.abspath(path)) not in mine:
                    with open(path, 'rb') as f:
                        found.add(base64.b32encode(hashlib.sha1(f.read()).digest()).decode())
    return found


def aside(rows, taken):
    """une adresse dont le fichier repris d'un GitLab diffère de la capture : la capture est rangée à côté, sous
    <nom>@<date>"""
    place = lambda r: typed(r[3] if len(r) > 3 else local_path(r[0]), r[2])  # noqa: E731
    used = taken | {place(r) for r in rows}
    out = []
    for r in rows:
        if place(r) in taken:
            r = [r[0], r[1], r[2], versioned(typed(local_path(r[0]), r[2]), r[1], used)]
        out.append(r)
    return out


def discover(sid):
    """relevé d'un ensemble ; False si archive.org n'a pas répondu (à relancer)"""
    cfg, wanted = SETS[sid], filters(sid)
    found = []
    # chaque version de chaque adresse, dans les dates de l'ensemble ; collapse=digest fusionne aussi deux adresses
    # voisines au contenu identique : collapse=urlkey (première capture de chaque adresse) les garde toutes
    for domain, collapse in ((d, c) for d in cfg['domains'] for c in ('urlkey', 'digest')):
        rows = cdx(domain, match='prefix' if '/' in domain else 'domain', collapse=collapse,  # domaine ou dossier
                   since=cfg.get('since', ''), until=cfg.get('until', UNTIL))
        if rows is None:
            print('%-14s relevé impossible (%s), à relancer' % (sid, domain), flush=True)
            return False
        found += [r for r in rows if wanted(r[0], r[1])]
        time.sleep(3)
    if cfg.get('only_missing'):
        have = contents(sid, cfg['only_missing'])
        found = [r for r in found if r[3] not in have]
    rows = aside(with_versions(found, key, local_path), mirrored(sid))
    save(sid, rows)
    print('%-14s %d adresses' % (sid, len(rows)), flush=True)
    return True


def refilter(sid):
    """filtres modifiés : les réappliquer à un relevé déjà fait, sans repasser par archive.org"""
    path = os.path.join(EXTRA, sid, 'captures.json')
    rows = json.load(open(path, encoding='utf-8'))
    wanted = filters(sid)
    kept = [r for r in rows if wanted(r[0], r[1])]
    if len(kept) < len(rows):
        save(sid, kept)
        print('%-14s %d captures écartées' % (sid, len(rows) - len(kept)), flush=True)


def fetch(url, stamp, dst):
    """un fichier (3 essais espacés si archive.org refuse) ; None si téléchargé, sinon la raison de l'échec"""
    error = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen('https://web.archive.org/web/%sid_/%s' % (stamp, url), timeout=120) as r:
                data = r.read()
            if not data.startswith(MAGIC) and not (dst.endswith('.svg') and b'<svg' in data[:2000]):
                return "copie qui n'est ni une image, ni un SWF, ni un son (page d'erreur archivée)"
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, 'wb') as f:
                f.write(data)
            return None
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):  # archive.org n'a pas de copie lisible à cette adresse
                return 'pas de copie sur archive.org (HTTP %d)' % e.code
            error = "refus d'archive.org (%s), à relancer" % e
            time.sleep(20 * (attempt + 1))
        except Exception as e:  # archive.org surchargé ou connexions refusées un moment
            error = "refus d'archive.org (%s), à relancer" % e
            time.sleep(20 * (attempt + 1))
    return error


MEDIA = re.compile(r'\.(png|jpe?g|gif|bmp|ico|webp|svg|swf|mp3|wav|ogg)$', re.I)
TYPES = {'image/gif': '.gif', 'image/png': '.png', 'image/jpeg': '.jpg', 'image/bmp': '.bmp', 'image/x-icon': '.ico',
         'application/x-shockwave-flash': '.swf', 'audio/mpeg': '.mp3'}


def typed(rel, mime):
    """fichier servi sans extension de média (frutiparc.com/ad.php, support.motion-twin.com/file/1093.dat) :
    extension de son type MIME ajoutée au nom, pour que le catalogue le lise"""
    return rel if MEDIA.search(rel) or mime not in TYPES else rel + TYPES[mime]


def download(out, captures, place=local_path, workers=3):
    """captures [(adresse, horodatage, type)] -> fichiers sous `out` ; renvoie {chemin: {url, capture}} des
    fichiers présents. Échecs notés dans `out`/failed.json (adresse, capture, raison) : relancer la même commande
    les retente (un fichier présent n'est pas refait)"""
    from concurrent.futures import ThreadPoolExecutor
    sources = {}
    for url, stamp, mime, *path in captures:  # 4e champ : chemin d'une version suivante (relevé `versions`)
        sources.setdefault(typed(path[0] if path else place(url), mime), dict(url=url, capture=stamp))
    todo = [(o['url'], o['capture'], os.path.join(out, rel)) for rel, o in sources.items()
            if not os.path.exists(os.path.join(out, rel))]

    def one(job):
        why = fetch(*job)
        time.sleep(1)
        return job, why
    failed = []
    with ThreadPoolExecutor(workers) as pool:
        for k, ((url, stamp, _), why) in enumerate(pool.map(one, todo), 1):
            if why:
                print('  échec', url, flush=True)
                failed.append(dict(url=url, capture=stamp, raison=why))
            if k % 200 == 0:
                print('  %d / %d' % (k, len(todo)), flush=True)
    note = os.path.join(out, 'failed.json')
    if failed:
        with open(note, 'w', encoding='utf-8') as f:
            json.dump(sorted(failed, key=lambda x: x['url']), f, ensure_ascii=False, indent=0)
        print('  %d échecs notés dans %s' % (len(failed), os.path.relpath(note, ROOT)), flush=True)
    elif os.path.exists(note):
        os.remove(note)
    return {k: v for k, v in sorted(sources.items()) if os.path.exists(os.path.join(out, k))}


def swf_entries(game):
    """SWF d'un jeu de games.json ; pour un jeu `local`, tous ceux de son dossier (pas de liste à tenir à la main) ;
    une version suivante (<nom>@<date>.swf) ne rend que ses clips différents de <nom>.swf (`variant_of`) mais garde
    ses formes, bitmaps et sons (`version`)"""
    entries = list(game.get('swf', []))
    if game.get('local'):
        listed = {e['file'] for e in entries}
        base = os.path.join(ROOT, game['local'])
        for dirpath, _, files in os.walk(base):
            for fn in sorted(files):  # <nom>.swf avant <nom>@<date>.swf (« . » avant « @ »)
                rel = os.path.relpath(os.path.join(dirpath, fn), base).replace(os.sep, '/')
                if fn.lower().endswith('.swf') and rel not in listed:
                    entry = dict(file=rel, work='%s/%s' % (game['id'], re.sub(r'[^\w.-]+', '_', rel[:-4])))
                    first = re.sub(r'@\d{8,14}(?=\.swf$)', '', rel, flags=re.I)
                    if first != rel and os.path.basename(first) in files:
                        entry.update(variant_of=first, version=True)
                    entries.append(entry)
    return entries


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    failed = []
    for sid in args or SETS:
        out = os.path.join(EXTRA, sid)
        if '--discover' in sys.argv:  # un relevé déjà fait n'est refait qu'avec --force
            if ('--force' in sys.argv or not os.path.exists(os.path.join(out, 'captures.json'))) and not discover(sid):
                failed.append(sid)
            continue
        if not os.path.exists(os.path.join(out, 'captures.json')):
            failed.append(sid)
            continue
        if '--refilter' in sys.argv:
            refilter(sid)
            continue
        sources = download(out, json.load(open(os.path.join(out, 'captures.json'), encoding='utf-8')))
        with open(os.path.join(out, 'sources.json'), 'w', encoding='utf-8') as f:
            json.dump(sources, f, ensure_ascii=False, indent=0)
        print('%-14s %d fichiers' % (sid, len(sources)), flush=True)
    if failed:
        sys.exit('relevés à relancer (pas de captures.json) : %s' % ' '.join(failed))


if __name__ == '__main__':
    main()

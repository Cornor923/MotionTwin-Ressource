"""Icônes de Twinoid, de Muxxu et des jeux (récompenses, pictos, smileys des forums), absentes de l'archive Motion
Twin : copies que la Wayback Machine (archive.org) a gardées des fichiers servis par les sites de Motion Twin.

usage : python tools/twinoid_icons.py
Lit extra/twinoid/captures.json ([adresse d'origine, horodatage de la capture, type MIME], relevé avec l'API CDX
d'archive.org), télécharge chaque image (https://web.archive.org/web/<horodatage>id_/<adresse> : le fichier tel que
servi, sans la barre d'archive.org) dans extra/twinoid/<site>/<chemin>, puis écrit extra/twinoid/sources.json
(chemin -> adresse d'origine et date de capture) et extra/twinoid/names.json (nom et description de chaque
récompense, tirés des listes de succès `TwinoidGoals` de l'archive). Une image déjà téléchargée n'est pas refaite ;
téléchargement commun avec les jeux hors archive (wayback.py). `--versions` : relève d'abord (API CDX, un dossier à
la fois) les autres contenus servis aux mêmes adresses (icône redessinée), ajoutés à captures.json sous
<nom>@<date> ; ils gardent le nom de leur récompense. `--boxes` : relève d'abord les boîtes des jeux de la liste
de l'accueil de Twinoid (une capture de l'accueil par mois et par langue, pages gardées dans MT_WORK/twinoid_accueil),
écrit extra/twinoid/boxes.json et ajoute leurs images à captures.json.
"""
import html, json, os, re, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wayback  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'extra', 'twinoid')
ARCHIVE = os.path.join(ROOT, 'sources', 'WebGamesArchives')
# dossier des listes de succès -> site du jeu (chemin relatif d'une icône : sous /img/icons/)
GOALS = {'alphabounce': 'alphabounce.com', 'dinorpg': 'dinorpg.com', 'hordes': 'hordes.fr', 'kadokado': 'kadokado.com',
         'mush': 'mush.vg', 'muxxu_fever': 'fever.muxxu.com', 'muxxu_hotel': 'hotel.muxxu.com',
         'muxxu_intrusion': 'intrusion.muxxu.com', 'muxxu_kingdom': 'kingdom.muxxu.com', 'muxxu_kube': 'kube.muxxu.com',
         'muxxu_labrute': 'labrute.muxxu.com', 'muxxu_majority': 'majority.muxxu.com', 'muxxu_mb2': 'mb2.muxxu.com',
         'muxxu_odyssey': 'odyssey.muxxu.com', 'muxxu_quiz': 'quiz.muxxu.com', 'muxxu_snake': 'snake.muxxu.com',
         'naturalchimie2': 'naturalchimie.com', 'teacherstory': 'teacher-story.com'}


# jeu (dossier de extra/twinoid) de chaque site ; *.muxxu.com : d'après le sous-domaine (langues comprises)
SITES = {'twinoid.com': 'twinoid', 'data.twinoid.com': 'twinoid', 'muxxu.com': 'muxxu', 'data.muxxu.com': 'muxxu',
         'hordes.fr': 'hordes', 'data.hordes.fr': 'hordes', 'die2nite.com': 'hordes', 'zombinoia.com': 'hordes',
         'dieverdammten.de': 'hordes', 'dinorpg.com': 'dinorpg', 'es.dinorpg.com': 'dinorpg',
         'en.dinorpg.com': 'dinorpg', 'dinorpg.de': 'dinorpg', 'mush.vg': 'mush', 'mush.twinoid.com': 'mush',
         'mush.twinoid.es': 'mush', 'alphabounce.com': 'alphabounce', 'kadokado.com': 'kadokado',
         'naturalchimie.com': 'naturalchimie2', 'teacher-story.com': 'teacherstory', 'arkadeo.com': 'arkadeo',
         'minitroopers.com': 'minitroopers', 'minitroopers.es': 'minitroopers', 'minitroopers.fr': 'minitroopers',
         'minitroopers.net': 'minitroopers', 'braziball.com': 'braziball', 'uppercup-football.com': 'uppercup',
         'badass.motion-twin.com': 'motiontwin'}
MUXXU = {'hotel': 'croquemotel', 'mb2': 'motionball2', 'quiz': 'studioquiz', 'elbruto': 'labrute', 'mybrute': 'labrute',
         'meinbrutalo': 'labrute'}

def local_path(url):
    """adresse d'origine -> chemin dans extra/twinoid : <jeu>/<site>/<chemin> (voir wayback.host_path)"""
    host = wayback.host_path(url)[0]
    game = SITES.get(host) or (MUXXU.get(host.split('.')[0], host.split('.')[0]) if host.endswith('.muxxu.com')
                               else host)
    return '%s/%s' % (game, wayback.local_path(url))


def goals_files():
    """listes de succès de l'archive (git, sans extraction) : [(dossier, texte XML)], français en priorité"""
    names = subprocess.run(['git', '-C', ARCHIVE, 'ls-tree', '-r', '--name-only', 'HEAD', 'TwinoidGoals'],
                           capture_output=True, text=True).stdout.split()
    chosen = {}
    for n in names:
        if not n.endswith('.xml'):
            continue
        game = n.split('/')[1]
        rank = 0 if '/fr/' in n or n.endswith('.fr.xml') else 1 if '/' not in n[len('TwinoidGoals/' + game) + 1:] else 2
        if game not in chosen or rank < chosen[game][0]:
            chosen[game] = (rank, n)
    for game, (_, n) in sorted(chosen.items()):
        yield game, subprocess.run(['git', '-C', ARCHIVE, 'show', 'HEAD:' + n], capture_output=True).stdout


TAG = re.compile(r'<(goal|icon|image|i)\b([^>]*)>([^<]*)', re.S)
ATTR = re.compile(r'(\w+)="([^"]*)"')


def names():
    """chemin d'une icône -> {'n': nom, 'd': description} d'après les listes de succès, lues balise par balise
    (certaines ne sont pas du XML valide : commentaires mal formés, « & » nus) : <i img> (smileys des forums),
    <goal icon>, <icon file> et <image file> (paliers d'une récompense, nommés par la récompense)"""
    out = {}
    for game, data in goals_files():
        host = GOALS.get(game)
        if not host:
            continue
        goal = {}
        for tag, attrs, text in TAG.findall(data.decode('utf-8-sig', 'replace')):
            a = {k: html.unescape(v) for k, v in ATTR.findall(attrs)}
            if tag == 'i':
                if a.get('img') and not a['img'].endswith('.ico'):
                    out.setdefault(local_path('http://%s%s' % (host, a['img'])), dict(n=a.get('tag', '').strip(':')))
                continue
            if tag == 'goal':
                goal = a
            f = a.get('icon') if tag == 'goal' else a.get('file')
            if not f:
                continue
            path = f if f.startswith('/') else '/img/icons/' + f
            desc = ' '.join((html.unescape(text) if tag != 'goal' else '').split()) or goal.get('desc', '')
            out.setdefault(local_path('http://%s%s' % (host, path)),
                           dict(n=a.get('name') or goal.get('name') or os.path.splitext(os.path.basename(f))[0],
                                d=desc))
    return out


# Boîtes des jeux : la liste des jeux de l'accueil de Twinoid posait l'image de chaque jeu (twinoid.com/file/<n>_<clé>)
# sur une boîte vide (data.twinoid.com/img/design/gbox_bg.png), sous gbox_mask.png (logo Twinoid et reflet).
LANGS = {'fr': 'français', 'en': 'anglais', 'es': 'espagnol', 'de': 'allemand'}  # accueils : twinoid.com/<code>
BOXES = os.path.join(OUT, 'boxes.json')
WORK = os.environ.get('MT_WORK', os.path.join(os.path.expanduser('~'), 'motiontwin-assets-work'))
PAGES = os.path.join(WORK, 'twinoid_accueil')  # pages d'accueil archivées (cache, hors dépôt)
# boîte : `tid_gameBox` / `tid_boxArt` / `tid_chN` ; jusqu'à fin novembre 2011, `tidBox` / `tidArt` / `chN`
GAMEBOX = re.compile(r'<a class="(?:tid_gameBox|tidBox)[^"]*"(.*?)</a>', re.S)
MONTHS = ('janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre',
          'décembre')


def archived(url, tries=6):
    """réponse d'archive.org (API CDX ou copie), en réessayant quand il refuse un moment ; None si rien"""
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                return None
            error = e
        except Exception as e:  # archive.org surchargé ou connexions refusées un moment
            error = e
        print('  %s : %s, nouvel essai' % (url, error), flush=True)
        time.sleep(20 * (attempt + 1))
    return None


def home_pages():
    """une capture de l'accueil de Twinoid par mois et par langue (API CDX, `collapse=timestamp:6`), téléchargée dans
    PAGES (une page déjà là n'est pas refaite) : [(fichier, horodatage, langue)] ; None si archive.org a refusé"""
    rows = []
    for lang in LANGS:
        data = archived('https://web.archive.org/cdx/search/cdx?url=twinoid.com/%s&filter=statuscode:200'
                        '&filter=mimetype:text/html&collapse=timestamp:6&fl=timestamp,original&output=json' % lang)
        if data is None:
            return None
        rows += [(ts, url, lang) for ts, url in json.loads(data or b'[]')[1:]]
    os.makedirs(PAGES, exist_ok=True)

    def one(row):
        ts, url, lang = row
        dst = os.path.join(PAGES, '%s_%s.html' % (ts, lang))
        if not os.path.exists(dst):
            data = archived('https://web.archive.org/web/%sid_/%s' % (ts, url))
            time.sleep(1)
            if data is None:
                print('  accueil introuvable', ts, url, flush=True)
                return None
            with open(dst, 'wb') as f:
                f.write(data)
        return dst, ts, lang
    with ThreadPoolExecutor(3) as pool:
        return [r for r in pool.map(one, rows) if r]


def month(ts):
    return '%s %s' % (MONTHS[int(ts[4:6]) - 1], ts[:4])


def find_boxes(pages):
    """boîtes de la liste des jeux de chaque page : [{url, adresses, jeu, noms, ids, langues, vue}], une par image
    (servie par twinoid.com puis par data.twinoid.com : `url` = adresse twinoid.com, `adresses` = celles relevées) ;
    `jeu` = nom affiché sur l'accueil français (sinon le premier relevé), `ids` = numéro du jeu dans chaque langue,
    `vue` = première et dernière capture où elle figure"""
    found = {}
    for path, ts, lang in sorted(pages, key=lambda p: p[1]):
        text = open(path, encoding='utf-8', errors='replace').read()
        for block in GAMEBOX.findall(text):
            art = re.search(r"(?:tid_boxArt|tidArt)\"[^>]*url\('?([^')]+)", block)
            gid = re.search(r'showGameSheet\((\d+)\)', block)
            letters = re.findall(r'<span class="(?:tid_)?ch\d+">([^<]*)</span>', block)  # nom, une lettre par balise
            title = re.search(r'title="([^"]*)"', block)
            if not art:
                continue
            name = html.unescape(''.join(letters) if letters else title.group(1).split(':')[0]).strip()
            seen = urllib.parse.urljoin('http://twinoid.com/', art.group(1))
            url = re.sub(r'^https?://(www\.|data\.)?twinoid\.com(:80)?/', 'http://twinoid.com/', seen)
            box = found.setdefault(url, dict(url=url, adresses=set(), noms={}, ids={}, langues=set(), vue=[ts, ts]))
            box['adresses'].add(re.sub(r'^https://', 'http://', seen))
            box['noms'].setdefault(lang, name)
            if gid:
                box['ids'].setdefault(lang, int(gid.group(1)))
            box['langues'].add(lang)
            box['vue'] = [min(box['vue'][0], ts), max(box['vue'][1], ts)]
    out = []
    for box in found.values():
        names = box['noms']
        out.append(dict(url=box['url'], adresses=sorted(box['adresses']),
                        jeu=names.get('fr') or names[sorted(names)[0]], noms=sorted(set(names.values())),
                        ids=box['ids'], langues=sorted(box['langues']), vue=box['vue']))
    return sorted(out, key=lambda b: (b['jeu'].lower(), b['vue'][0], b['url']))


def elsewhere(url):
    """ensemble de wayback.py qui garde cette adresse, pour un jeu d'un autre ayant droit (Tower Quest, de Carpe
    Ludem : sous sa licence, pas parmi les icônes Twinoid), sinon None"""
    return 'towerquest' if any(d in url for d in wayback.SETS['towerquest']['domains']) else None


def box_captures(boxes):
    """première capture réussie de chaque image de boîte, à l'une de ses adresses : [[adresse, horodatage, type]] ;
    l'adresse de la copie est notée dans la boîte (`copie`) ; une boîte d'un autre ensemble est relevée par lui"""
    rows = []
    for box in boxes:
        if elsewhere(box['url']):
            continue
        both = [box['url'], box['url'].replace('://twinoid.com/', '://data.twinoid.com/')]
        for address in both + [a for a in box['adresses'] if a not in both]:
            data = archived('https://web.archive.org/cdx/search/cdx?url=%s&filter=statuscode:200&limit=1'
                            '&fl=original,timestamp,mimetype&output=json' % address)
            time.sleep(1)
            found = json.loads(data or b'[]')[1:]
            if found:
                rows.append(list(found[0][:3]))
                box['copie'] = found[0][0]
                break
        else:
            print('  pas de copie sur archive.org :', box['jeu'], box['url'], flush=True)
    return rows


def day(ts):
    return '%d %s' % (int(ts[6:8]), month(ts))


def of(word):
    """« de » élidé devant une voyelle"""
    return ("d'" if word[:1].lower() in 'aeiouyàâéèêîô' else 'de ') + word


def box_names():
    """nom et description de chaque image de boîte (boxes.json) : {ensemble : {chemin : {n, d}}} (`twinoid`, ou
    l'ensemble de wayback.py d'un autre ayant droit). Un jeu qui a eu plusieurs boîtes (nom comparé sans casse ;
    « MonsterHotel », CroqueMotel en allemand, n'est pas « Monster Hotel », le jeu de 2015) : langues de chacune si
    elles ne se recoupent pas (boîte propre à une langue), sinon date de la première capture où elle figure (boîte
    refaite ; le jour si deux tombent le même mois)"""
    if not os.path.exists(BOXES):
        return {}
    boxes = json.load(open(BOXES, encoding='utf-8'))
    per_game = {}
    for box in boxes:
        per_game.setdefault(box['jeu'].lower(), []).append(box)
    out = {}
    for same in per_game.values():
        months = [month(b['vue'][0]) for b in same]
        for box in same:
            first, last = box['vue']
            when = month(first) if month(first) == month(last) else '%s à %s' % (month(first), month(last))
            langs = ', '.join(LANGS[k] for k in LANGS if k in box['langues'])
            others = [n for n in box['noms'] if n != box['jeu']]
            name = 'Boîte %s' % of(box['jeu'])
            rest = [b for b in same if b is not box]
            if rest and all(not set(b['langues']) & set(box['langues']) for b in rest):
                name += ' (%s)' % langs
            elif rest:
                name += ' (%s)' % (day(first) if months.count(month(first)) > 1 else month(first))
            sid = elsewhere(box['url'])
            if not sid and not box.get('copie'):  # pas de copie sur archive.org : pas de fichier à nommer
                continue
            place = wayback.local_path if sid else local_path
            out.setdefault(sid or 'twinoid', {})[place(box.get('copie') or box['url'])] = dict(
                n=name, d="Boîte du jeu sur l'accueil de Twinoid (%s)%s, captures %s." % (
                    langs, ', aussi « %s »' % ' », « '.join(others) if others else '', of(when)))
    return out


def main():
    path = os.path.join(OUT, 'captures.json')
    captures = json.load(open(path, encoding='utf-8'))
    # éléments tiers (filtres de wayback.py) ; bannières et boîte de Tower Quest (de Carpe Ludem) : ensemble
    # towerquest de wayback.py, sous sa licence
    kept = [r for r in captures if not wayback.THIRD_PARTY.search(r[0]) and not elsewhere(r[0])]
    if len(kept) < len(captures):
        print('%d captures écartées' % (len(captures) - len(kept)))
        captures = kept
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(captures, f, ensure_ascii=False, indent=0)
    if '--boxes' in sys.argv:  # boîtes des jeux de l'accueil de Twinoid
        pages = home_pages()
        if pages is None:
            return "relevé des boîtes à relancer (archive.org a refusé l'API CDX)"
        boxes = find_boxes(pages)
        known = {local_path(r[0]) for r in captures}
        new = [r for r in box_captures(boxes) if local_path(r[0]) not in known]
        with open(BOXES, 'w', encoding='utf-8') as f:
            json.dump(boxes, f, ensure_ascii=False, indent=1)
        captures += new
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(captures, f, ensure_ascii=False, indent=0)
        print('%d boîtes relevées sur %d pages, %d nouvelles images' % (len(boxes), len(pages), len(new)))
    if '--versions' in sys.argv:  # autres contenus servis aux mêmes adresses (icône redessinée) : <nom>@<date>
        base = [r for r in captures if len(r) == 3]
        later = wayback.versions_of(base, local_path)
        if later is None:
            return 'relevé des versions à relancer'
        captures = base + later
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(captures, f, ensure_ascii=False, indent=0)
        print('%d versions suivantes' % len(later))
    sources = wayback.download(OUT, captures, local_path)
    json.dump(dict(sorted(sources.items())), open(os.path.join(OUT, 'sources.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=0)
    named = names()
    boxes = box_names()
    named.update(boxes.pop('twinoid', {}))
    for sid, more in boxes.items():  # boîte d'un autre ayant droit : nom écrit dans son ensemble
        other = os.path.join(wayback.EXTRA, sid, 'names.json')
        old = json.load(open(other, encoding='utf-8')) if os.path.exists(other) else {}
        with open(other, 'w', encoding='utf-8') as f:
            json.dump(dict(sorted(dict(old, **more).items())), f, ensure_ascii=False, indent=0)
    for rel in sources:  # une version suivante garde le nom de la récompense
        first = re.sub(r'@\d{8,14}(?=\.\w+$|$)', '', rel)
        if rel != first and first in named:
            named[rel] = named[first]
    json.dump(dict(sorted(named.items())), open(os.path.join(OUT, 'names.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=0)
    print('%d images' % len(sources))


if __name__ == '__main__':
    sys.exit(main())

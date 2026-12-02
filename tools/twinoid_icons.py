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
<nom>@<date> ; ils gardent le nom de leur récompense.
"""
import html, json, os, re, subprocess, sys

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


def main():
    path = os.path.join(OUT, 'captures.json')
    captures = json.load(open(path, encoding='utf-8'))
    # éléments tiers (filtres de wayback.py) ; bannières de Tower Quest (de Carpe Ludem) : ensemble towerquest de
    # wayback.py, sous sa licence
    kept = [r for r in captures if not wayback.THIRD_PARTY.search(r[0]) and '/img/games/towerquest/' not in r[0]]
    if len(kept) < len(captures):
        print('%d captures écartées' % (len(captures) - len(kept)))
        captures = kept
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(captures, f, ensure_ascii=False, indent=0)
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
    for rel in sources:  # une version suivante garde le nom de la récompense
        first = re.sub(r'@\d{8,14}(?=\.\w+$|$)', '', rel)
        if rel != first and first in named:
            named[rel] = named[first]
    json.dump(dict(sorted(named.items())), open(os.path.join(OUT, 'names.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=0)
    print('%d images' % len(sources))


if __name__ == '__main__':
    sys.exit(main())

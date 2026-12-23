"""Fichiers de Motion Twin qu'archive.org n'a pas gardés et que l'équipe d'Eternaltwin avait copiés depuis les sites
du jeu : reprise depuis ses dépôts GitLab publics, à un commit épinglé, avec contrôle de l'empreinte git.

usage : python tools/gitlab_mirror.py [id…]    extra/<id>/mirrors.json -> extra/<id>/<chemin>
mirrors.json (tenu à la main, versionné) :
  {"depots": {<clé>: {"projet": "eternaltwin/…", "commit": <sha>}},
   "preuves": {<clé>: <pourquoi le fichier est tenu pour officiel>},
   "fichiers": {<chemin>: {"depot": <clé>, "source": <chemin dans le dépôt>, "blob": <empreinte git>,
                           "preuve": <clé>, "url": <adresse d'origine, si elle est attestée>}}}
Un fichier déjà présent et conforme n'est pas repris ; un fichier non conforme est refusé.
"""
import hashlib, json, os, sys, time, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
EXTRA = os.path.join(os.path.dirname(HERE), 'extra')
SITE = 'https://gitlab.com'


def load(base):
    """mirrors.json d'un ensemble -> {chemin: {url, mirror, page, proof}} pour le catalogue ; {} s'il n'y en a pas"""
    path = os.path.join(base, 'mirrors.json')
    if not os.path.exists(path):
        return {}
    data = json.load(open(path, encoding='utf-8'))
    out = {}
    for rel, f in data['fichiers'].items():
        depot = data['depots'][f['depot']]
        out[rel] = dict(url=f.get('url'), mirror=depot['projet'], commit=depot['commit'][:8],
                        page=address(depot, f, 'blob'), proof=data['preuves'][f['preuve']])
    return out


def address(depot, f, kind='raw'):
    return '%s/%s/-/%s/%s/%s' % (SITE, depot['projet'], kind, depot['commit'], urllib.parse.quote(f['source']))


def blob(data):
    return hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()


def fetch(url):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read()
        except OSError as e:
            error = e
            time.sleep(5 * (attempt + 1))
    print('  échec %s (%s)' % (url, error), flush=True)
    return None


def copy(sid):
    """fichiers d'un ensemble ; renvoie le nombre d'échecs"""
    base = os.path.join(EXTRA, sid)
    data = json.load(open(os.path.join(base, 'mirrors.json'), encoding='utf-8'))
    new = failed = 0
    for rel, f in data['fichiers'].items():
        dst = os.path.join(base, rel)
        if os.path.exists(dst) and blob(open(dst, 'rb').read()) == f['blob']:
            continue
        content = fetch(address(data['depots'][f['depot']], f))
        if content is None or blob(content) != f['blob']:
            print('  refusé (empreinte différente ou absent) :', rel, flush=True)
            failed += 1
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, 'wb') as out:
            out.write(content)
        new += 1
    print('%-14s %d fichiers, %d repris, %d échecs' % (sid, len(data['fichiers']), new, failed), flush=True)
    return failed


def main():
    ids = sys.argv[1:] or [d for d in sorted(os.listdir(EXTRA))
                           if os.path.exists(os.path.join(EXTRA, d, 'mirrors.json'))]
    if sum(copy(sid) for sid in ids):
        sys.exit('fichiers à reprendre : relancer la même commande')


if __name__ == '__main__':
    main()

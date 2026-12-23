"""Fichiers du catalogue : catalog.js (jeux, licence, date) et catalog/<jeu>.js (fiches du jeu, une par ligne).

Un fichier par jeu : GitHub avertit au-delà de 50 Mo par fichier et refuse au-delà de 100, et une mise à jour ne change
que les fichiers des jeux touchés. La page les charge par des balises <script> (viewer/load.js) : elle marche en file://.
"""
import json, os

HEAD = 'window.MT_CATALOG = '
PART = 'window.MT_ITEMS = window.MT_ITEMS || {};\nwindow.MT_ITEMS[%s] = '


def dumps(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'))


def save(path, text):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def write(root, catalog):
    """écrit le catalogue complet (`games` et `items`), et retire les fichiers des jeux qui n'y sont plus"""
    by_game = {g['id']: [] for g in catalog['games']}
    for item in catalog['items']:
        by_game[item['g']].append(item)
    folder = os.path.join(root, 'catalog')
    os.makedirs(folder, exist_ok=True)
    for name in set(os.listdir(folder)) - {gid + '.js' for gid in by_game}:
        os.remove(os.path.join(folder, name))
    for gid, items in by_game.items():
        save(os.path.join(folder, gid + '.js'), PART % dumps(gid) + '[\n%s\n];\n' % ',\n'.join(map(dumps, items)))
    save(os.path.join(root, 'catalog.js'), HEAD + dumps({k: v for k, v in catalog.items() if k != 'items'}) + ';\n')


def read(root):
    """le catalogue complet, fiches dans l'ordre des jeux"""
    def load(path, head):
        with open(path, encoding='utf-8') as f:
            text = f.read()
        assert text.startswith(head) and text.endswith(';\n'), path
        return json.loads(text[len(head):-2])
    catalog = load(os.path.join(root, 'catalog.js'), HEAD)
    catalog['items'] = [item for g in catalog['games']
                        for item in load(os.path.join(root, 'catalog', g['id'] + '.js'), PART % dumps(g['id']))]
    return catalog

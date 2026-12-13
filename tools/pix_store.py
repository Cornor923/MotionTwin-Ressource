"""Découpes de planches lues dans un fichier Haxe qui remplit un `pix.Store` (Fever : clients/run/src/Gfx.hx).

`store.addIndex(nom)` puis `store.slice(x, y, l, h, nb_x, nb_y, flipX, flipY)`. Une découpe retournée (flipX, flipY)
ou déjà faite (même rectangle, même nombre de cases) redessine les mêmes pixels : pas de morceau en plus. Une
découpe faite avant tout `addIndex` prend le nom du store. Les boucles `for (i in a...b) { … }` sont déroulées et les
variables simples (`var noms = [...]`, `var nom = noms[i]`) évaluées ; les autres instructions (couleurs, animations,
décalages) sont ignorées.
"""
import os, re

LOOP = re.compile(r'for\s*\(\s*(\w+)\s+in\s+(\w+)\s*\.\.\.\s*(\w+)\s*\)\s*\{')


def unroll(src):
    while True:
        m = LOOP.search(src)
        if not m:
            return src
        depth, end = 1, m.end()
        while depth:
            depth += {'{': 1, '}': -1}.get(src[end], 0)
            end += 1
        body = src[m.end():end - 1]
        var, a, b = m.groups()
        copies = ''.join('var %s = %d;%s;' % (var, k, body) for k in range(int(a), int(b)))
        src = src[:m.start()] + copies + src[end:]


def value(expr, env):
    return eval(expr, {'__builtins__': {}}, env)


def slices(game_dir, path, store):
    src = open(os.path.join(game_dir, path), encoding='utf-8-sig').read()
    src = re.sub(r'/\*.*?\*/', '', src, flags=re.S)
    src = unroll(re.sub(r'//[^\n]*', '', src))
    env, name, out, seen = {'true': True, 'false': False}, store, [], set()
    for st in src.split(';'):
        st = re.split(r'[{}]', st)[-1].strip()
        m = re.match(r'var\s+(\w+)\s*=\s*(.+)$', st, re.S)
        if m:
            try:
                env[m.group(1)] = value(m.group(2), env)
            except Exception:
                env.pop(m.group(1), None)  # valeur calculée par le jeu (couleur, bitmap) : sans intérêt ici
            continue
        m = re.match(r'%s\.(addIndex|slice)\s*\((.*)\)$' % re.escape(store), st, re.S)
        if not m:
            continue
        args = value('[%s]' % m.group(2), env)
        if m.group(1) == 'addIndex':
            name = args[0]
            continue
        x, y, w, h, cols, rows, flip_x, flip_y = args + [1, 1, False, False][len(args) - 4:]
        if flip_x or flip_y or (x, y, w, h, cols, rows) in seen:
            continue
        seen.add((x, y, w, h, cols, rows))
        out.append(dict(name=name, rect=[x, y, w, h], cols=cols, rows=rows))
    return out

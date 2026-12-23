// Panneau d'informations de la fenêtre de détail.
MT.detailInfo = (item, $) => {
  const el = MT.el;
  const game = MT.catalog.games.find((g) => g.id === (item.of || item.g));  // ensemble d'origine : licence, origines
  const shown = MT.catalog.games.find((g) => g.id === item.g);
  $('d-name').textContent = item.n;
  $('d-badges').replaceChildren(
    el('span', { class: `badge t-${item.t}`, text: MT.TYPES[item.t].label }),
    el('span', { class: 'badge plain', text: MT.gameName(item.g, item.sg) + (shown.year ? ` (${shown.year})` : '') }));

  const rows = [['Collection', item.c]];
  if (item.of) rows.push(['Ensemble', game.name]);
  if (item.w) {
    const k = MT.renderScale(item);
    rows.push(['Dimensions', k > 1
      ? `${MT.dims(item)} px Flash (rendu ×${k} : ${item.w}×${item.h})`
      : `${MT.dims(item)} px${item.vec ? ' (vectoriel)' : ''}`]);
  }
  if (item.f > 1) {
    let anim = `${item.f}`;
    if (item.d) anim += ` · ${item.d.reduce((a, b) => a + b, 0)} ms au total`;
    if (item.fps) anim += ` · ${Math.round(item.fps * 100) / 100} img/s`;
    rows.push(['Images', anim]);
  }
  if (item.dur) rows.push(['Durée', MT.duration(item.dur)]);
  if (item.fmt) rows.push(['Format', item.fmt]);
  if (item.z && (!item.x || item.t === 'mdl' || item.t === 'lch')) rows.push(['Poids', MT.bytes(item.z)]);
  const x = item.x || {};
  const copy = x.origin !== undefined ? x : (game.origins || {})[x.swf || x.sheet || x.fla] || {}; // copie hors archive
  if (x.swf) {
    rows.push(['SWF', x.swf]);
    rows.push(['Caractère', `#${x.id}` + (item.t === 'clip' ? ` · timeline de ${x.timeline} image${x.timeline > 1 ? 's' : ''}` : '')]);
  }
  if (x.labels && x.labels.length) rows.push(['Étiquettes', x.labels.join(', ')]);
  if (x.owners && x.owners.length) {
    rows.push(['Utilisée par', el('span', {}, x.owners.map((name, i) => [i ? ', ' : '',
      el('a', { href: '#', text: name, onclick: (e) => { e.preventDefault(); MT.searchFor(name); } })]))]);
  }
  if (x.same && x.same.length) rows.push(['Formes identiques', x.same.map((id) => `#${id}`).join(', ')]);
  if (x.sheet) {
    rows.push(['Planche', x.sheet]);
    rows.push(['Position', `x ${x.rect[0]}, y ${x.rect[1]} · ${x.rect[2]}×${x.rect[3]} px`]);
    if (x.cell) rows.push(['Case', `${x.cell[0]},${x.cell[1]} (grille de 32 px)`]);
    if (x.slice) rows.push(['Découpe du jeu', x.slice]);
    if (x.blocks) rows.push(['Utilisée par', el('span', {}, x.blocks.map((b, i) => [i ? el('br') : '', b]))]);
    if (x.sheet_dup) rows.push(['Planche aussi dans', x.sheet_dup.join(', ')]);
  }
  if (x.layers) rows.push(['Calques GIMP', x.layers.join(', ')]);
  if (x.layer) {
    rows.push(['Calque GIMP', `${x.layer} · position ${x.offset.join(', ')} · opacité ${Math.round(x.opacity / 2.55)} %`
      + (x.visible ? '' : ' · masqué')]);
  }
  if (x.desc) rows.push(['Récompense', x.desc]);
  if (game.license) rows.push(['Licence', game.license.note || game.license.name]);
  if (copy.mirror) {
    rows.push(['Adresse d\'origine', copy.origin || 'inconnue']);
    rows.push(['Copie', copy.commit ? `GitLab d'Eternaltwin, ${copy.mirror} (${copy.commit})` : copy.mirror]);
    rows.push(['Fiabilité', copy.proof]);
  } else if (copy.origin) {
    const c = copy.capture;
    const date = `${c.slice(6, 8)}/${c.slice(4, 6)}/${c.slice(0, 4)}`;
    rows.push(['Adresse d\'origine', copy.origin]);
    rows.push(['Copie', `Wayback Machine (archive.org), capture du ${date}`]);
  }
  if (x.md5) {
    rows.push(['Banque d\'images', `${item.p.split('#')[0]} (CastleDB)`]);
    if (x.uses && x.uses.length) rows.push(['Utilisée par', x.uses.join(', ')]);
  }
  if (x.fla) {
    rows.push(['Fichier .fla', `${x.fla} (${x.kind})`]);
    if (x.symbol) rows.push(['Symbole', x.symbol]);
    if (item.t === 'svg') {
      rows.push(['Rendu', item.sh ? 'symbole assemblé, toutes ses images (interpolations classiques calculées)'
        : 'symbole assemblé, première image de chaque calque']);
    }
    if (x.same_swf) rows.push(['Même nom dans', x.same_swf.join(', ')]);
  }
  if (x.whole) {
    rows.push(['Planche entière', `découpée en ${x.pieces} morceaux ; ${x.whole.toLocaleString('fr-FR')} pixels dessinés `
      + 'hors des morceaux, d’où la planche telle quelle']);
  }
  if (item.t === 'mdl') {
    rows.push(['Objets', x.objects.join(', ')]);
    rows.push(['Triangles', x.tris.toLocaleString('fr-FR')]);
    rows.push(['Matériaux', x.mats.join(', ')]);
    rows.push(['Axe vertical', x.up.toUpperCase()]);
    if (x.texture) rows.push(['Texture', x.texture]);
  }
  if (item.t === 'lch') {
    rows.push(['En-tête', x.header]);
    if (x.snd_id) {
      rows.push(['Son du même nom', el('a', { href: `#res=${encodeURIComponent(x.snd_id)}`, text: x.snd_name })]);
    }
  }
  rows.push(['Archive', el('a', { href: item.u, target: '_blank', rel: 'noopener',
    text: copy.commit ? 'copie sur GitLab' : copy.mirror ? `copie sur ${copy.mirror.split(',')[0]}` : copy.origin ? 'copie sur archive.org' : x.swf || x.sheet || item.p })]);
  $('d-meta').replaceChildren(...rows.flatMap(([k, v]) => [el('dt', { text: k }), el('dd', {}, v)]));

  const ext = item.s.slice(item.s.lastIndexOf('.'));
  const actions = [];
  if (item.t === 'mdl') {
    const oext = item.o.slice(item.o.lastIndexOf('.'));
    actions.push(el('a', { class: 'primary', href: item.o, download: MT.fileName(item, oext), text: `Télécharger (${oext})` }));
    actions.push(el('a', { href: x.obj, download: MT.fileName(item, '.obj'), text: 'OBJ (converti)' }));
    actions.push(el('a', { href: item.s, download: MT.fileName(item, '_apercu.png'), text: 'Aperçu (PNG)' }));
  } else {
    actions.push(el('a', { class: 'primary', href: item.s, download: MT.fileName(item, ext),
      text: item.t === 'svg' ? (item.sh ? 'Télécharger le SVG (1re image)' : 'Télécharger le SVG')
        : item.f > 1 && item.sh ? 'Télécharger (PNG, 1re image)' : 'Télécharger' }));
    if (item.o) {
      const oext = item.o.slice(item.o.lastIndexOf('.'));
      actions.push(el('a', { href: item.o, download: MT.fileName(item, oext),
        text: x.sheet ? `Planche d'origine (${oext})` : `Fichier source (${oext})` }));
    }
  }
  if (item.sh) {
    const sext = item.sh.slice(item.sh.lastIndexOf('.'));
    actions.push(el('a', { href: item.sh, download: MT.fileName(item, `_planche${sext}`),
      text: `Planche d'animation (${sext.slice(1).toUpperCase()})` }));
    actions.push(el('button', { text: 'Image courante (PNG)', onclick: () => MT.saveFrame(item) }));
  }
  actions.push(el('a', { href: item.s, target: '_blank', rel: 'noopener', text: 'Ouvrir' }));
  actions.push(el('button', { text: 'Copier l\'attribution', onclick: () => MT.copy(MT.attribution(item), 'Attribution copiée') }));
  actions.push(el('button', { text: 'Copier le chemin', onclick: () => MT.copy(item.p, 'Chemin copié') }));
  $('d-actions').replaceChildren(...actions);

  const dups = item.dup || [];
  $('d-dups').replaceChildren(...(dups.length ? [
    el('h3', { text: `Aussi dans l'archive (${dups.length})` }),
    el('ul', {}, dups.map((p) => el('li', { text: p }))),
  ] : []), ...(x.script ? [el('details', { class: 'script' },
    el('summary', { text: 'Script de l’éditeur 3D (dans le fichier)' }), el('pre', { text: x.script }))] : []));
};

MT.saveFrame = (item) => {
  const canvas = document.querySelector('#stage canvas');
  try {
    canvas.toBlob((blob) => {
      const a = MT.el('a', { href: URL.createObjectURL(blob), download: MT.fileName(item, `_${+document.getElementById('a-frame').value + 1}.png`) });
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    });
  } catch {
    MT.toast('Indisponible en file:// : ouvrir la page via un serveur local');
  }
};

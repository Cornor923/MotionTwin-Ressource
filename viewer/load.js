// Chargement : catalog.js donne les jeux, catalog/<jeu>.js les fiches de chacun. Des balises <script> et non fetch :
// la page marche aussi ouverte en file://.
MT.load = (start) => {
  const catalog = window.MT_CATALOG;
  const note = document.getElementById('count');
  const missing = [];
  let done = 0;
  const step = () => {
    done += 1;
    note.textContent = `Chargement des fiches… ${done} / ${catalog.games.length}`;
    if (done < catalog.games.length) return;
    const parts = window.MT_ITEMS || {};
    catalog.items = catalog.games.flatMap((g) => parts[g.id] || []);
    window.MT_ITEMS = null;
    MT.catalog = catalog;
    start();
    if (missing.length) MT.toast(`Fiches non chargées : ${missing.join(', ')}. Recharger la page.`, 15000);
  };
  for (const game of catalog.games) {
    document.head.append(MT.el('script', { src: `catalog/${encodeURIComponent(game.id)}.js`, onload: step,
      onerror: () => { missing.push(game.name); step(); } }));
  }
};

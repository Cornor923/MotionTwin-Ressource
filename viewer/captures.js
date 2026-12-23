// Section « Captures de jeux » : les images qui montrent un jeu (écrans de ses sites, fiches officielles, presse)
// quittent la liste de leur ensemble et sont rangées par jeu. Rien n'est déplacé ni recopié : la fiche garde son
// ensemble d'origine (`of`), donc sa provenance et sa licence. Une nouvelle série de captures se déclare ici.
MT.CAPTURES = (() => {
  // captures de la presse, du blog et du portfolio de Motion Twin, une à une (le reste : logos, dessins, publicités)
  const presentation = 'motion-twin\\.com/gfx/screens/';
  const mt = (names, game) => [new RegExp(`^${presentation}(${names})$`), game];
  return {
    // ensemble : [[chemin (ou fonction), jeu], …] ; jeu absent = sous-jeu de la fiche (ensembles à `parts`)
    twinoid_site: [[(item) => item.c === 'Captures de la fiche officielle']],
    captures: [[/./]],
    alphabounce: [[/^design\/fla\/screen\.gif$/, 'Alphabounce']],
    arkadeo: [[/^arkadeo\.com\/img\/skin\/preview\.jpg$/, 'Arkadeo'],
      [(item) => item.p.startsWith('arkadeo.com/file/') && item.w >= 200, 'Arkadeo']],
    braziball: [[/\/img\/(puzzle|phone)\.png$/, 'Braziball']],
    cafejeux: [[/^games\/anticorps\/bmp\/screen\.jpg$/, 'CaféJeux']],
    conquisla: [[/\/img\/help\/complete_board\.jpg$/, 'Conquisla']],
    croquemonster: [[/\/gfx\/introducing\/(map|synd)_1\.jpg$/, 'CroqueMonster']],
    croquemotel: [[/^www\/img\/screenshots\//, 'CroqueMotel']],
    fever: [[/^www\/img\/screenshots\//, 'Fever']],
    frutiparc: [[/^img\.frutiparc\.com\/light\/screenshots\//, 'Frutiparc']],
    hammerfest_site: [[/\/multiscreen\d+\.jpg$/, 'Hammerfest']],
    hordes_site: [[/\/offline_screen\d+(_small)?\.jpg$/, 'Hordes'],
      [/\/gfx\/screen\/(bag|bigMaps|explo1|explo2|screen_ame)\.gif$/, 'Hordes']],
    hyperliner: [[/\/gfx\/screenshots\//, 'Hyperliner']],
    intrusion: [[/^www\/img\/screenshots\//, 'Intrusion']],
    kingdom: [[/^www\/img\/map_screen\.png$/, 'Kingdom']],
    monlapin: [[/\/img\/screens\//, 'Mon Lapin']],
    motionball2: [[/\/img\/(screens_mb2\.jpg|frutiscreen2?\.png)$/, 'MotionBall 2']],
    mush: [[/^www\/img\/(design\/screen_temp|social\/mush-screen)\.png$/, 'Mush']],
    popotamo: [[/\/gfx\/design\/screen[^/]*\.jpg$/, 'Popotamo']],
    rockfaller: [[/^www\/img\/screens\//, 'Rockfaller']],
    skywar: [[/\/gfx\/screens\/screenshot/, 'SkyWar']],
    snake: [[/^docs\/screenshots\//, 'Snake']],
    streetwriter: [[/\/img\/(screens\/|screen_(phone|tablet|web)\.png)/, 'Street Writer']],
    teacherstory: [[/^(client|www\/img)\/screenshots\//, 'Teacher Story']],
    uppercup: [[/^assets\/screenshots\//, 'Uppercup Football']],
    motiontwin: [
      mt('abds2\\.jpg|alphabounce[12]\\.gif', 'Alphabounce'), mt('antiville2\\.gif', 'Antiville'),
      mt('cafejeux[12]\\.gif', 'CaféJeux'), mt('carapass2\\.gif', 'Carapass'),
      mt('conquisla2(@20081114)?\\.jpg', 'Conquisla'), mt('croquemonster_[23]\\.jpg', 'CroqueMonster'),
      mt('dinocard2\\.gif', 'Dinocard'), mt('dinoparc2\\.gif', 'Dinoparc'), mt('dinorpg1\\.gif', 'DinoRPG'),
      mt('elbruto2\\.gif|labrute2\\.jpg|muxxubrute2\\.jpg', 'La Brute'), mt('fever2\\.jpg', 'Fever'),
      mt('frutiparc[12]\\.gif', 'Frutiparc'), mt('hammerfest2\\.gif', 'Hammerfest'),
      mt('hyperliner2\\.gif', 'Hyperliner'), mt('intrusion2\\.jpg', 'Intrusion'),
      mt('kadokado1\\.gif|kadokado2(@20081113)?\\.gif', 'KadoKado'), mt('miconejo1\\.gif|monlapin[12]\\.gif', 'Mon Lapin'),
      mt('miniville2\\.gif|myminicity1\\.gif', 'Miniville'), mt('naturalchimie2\\.gif', 'Naturalchimie'),
      mt('naturalchimie2_2@20101228\\.jpg', 'Naturalchimie 2'), mt('pioupiouz[12]\\.gif', 'Pioupiouz'),
      mt('popotamo2\\.gif', 'Popotamo'), mt('snake2\\.jpg', 'Snake'), mt('socratomancie[12]\\.gif', 'Socrate'),
      mt('studioquiz2\\.gif', 'Studio Quiz'), mt('wof_02\\.jpg', 'WoF'),
      [/^data\.motion-twin\.com\/screenshots\/dinorpg\.png$/, 'DinoRPG'],
      [/^data\.motion-twin\.com\/screenshots\/mm\.jpg$/, 'Miniville'],
      [/^data\.motion-twin\.com\/screenshots\/screenLycans\.jpg$/, 'Alphabounce'],
      [/^data\.motion-twin\.com\/blog\/he_preview\.jpg$/, 'Intrusion'],
      [/^data\.motion-twin\.com\/blog\/horde[12]\.gif$/, 'Hordes'],
      [/^data\.motion-twin\.com\/blog\/myminicity\.gif$/, 'Miniville'],
      [/^data\.motion-twin\.com\/blog\/(nc_beta2\.png|NC2_are_you_funky_enough\.jpg)$/, 'Naturalchimie 2'],
      [/^data\.motion-twin\.com\/news\/ESPAGNOL\/(final-TID2-1a|finalTID4)\.jpg$/, 'DinoRPG'],
      [/^data\.motion-twin\.com\/teasing\/Teasing-Fever-V2\.png$/, 'Fever'],
      [/^motion-twin\.com\/files\/2011\/09\/TWINOID_en\.jpg$/, 'Twinoid'],
      [/^motion-twin\.com\/files\/2011\/09\/dino-fight1\.jpg$/, 'Dino Fight'],
      [/^motion-twin\.com\/img\/projects\/badass\/screen\d\.png$/, 'BadAss Inc'],
      [/^motion-twin\.com\/img\/projects\/scarkrow\//, 'Scarkrow'],
      [/^motion-twin\.com\/img\/screens\/hero_0[34]\.jpg$|\/hero_02\.jpg$/, 'Jeu non identifié'],
      [/^motion-twin\.com\/img\/screens\/hfest_01\.jpg$/, 'Hammerfest'],
      [/^motion-twin\.com\/img\/screens\/pir_0[12]\.jpg$/, 'Piraaates'],
      [/^presse\.motion-twin\.com\/communiques\/mybrute(iphone|lite)\/img\/imgs\.jpg$/, 'La Brute'],
    ],
  };
})();

// même jeu sous deux noms : celui de son sous-jeu dans Twinoid, celui du catalogue
MT.CAPTURE_ALIASES = { rockfallerjourney: 'rockfaller' };

// déplace les captures dans des entrées « un jeu » de la section `captures`, avant le tri et les filtres
MT.groupCaptures = () => {
  const { games, items } = MT.catalog;
  const slug = (name) => MT.fold(name).replace(/[^a-z0-9]/g, '');
  const known = new Map(games.map((game) => [slug(game.name), game]));
  const sets = new Map(games.map((game) => [game.id, game]));
  const groups = new Map();
  for (const item of items) {
    const rule = (MT.CAPTURES[item.g] || []).find(([test]) => (test.test ? test.test(item.p) : test(item)));
    if (!rule) continue;
    const set = sets.get(item.g);
    const part = (set.parts || []).find((p) => p.id === item.sg);
    const name = rule[1] || (part || set).name;
    const key = MT.CAPTURE_ALIASES[slug(name)] || slug(name);
    if (!groups.has(key)) {
      const game = known.get(key);
      groups.set(key, { id: `captures-${key}`, name: game ? game.name : name, year: game && game.year,
        section: 'captures', summary: `Images qui montrent ${game ? game.name : name}.`, notes: [], capture: true });
    }
    Object.assign(item, { of: item.g, g: groups.get(key).id, sg: undefined, sgx: undefined });
  }
  // sous-jeux et ensembles vidés : sans ligne dans la liste, mais toujours comptés (licence, sources)
  const used = new Set(items.flatMap((i) => [i.g, `${i.g}|${i.sg}`, ...(i.sgx || []).map((s) => `${i.g}|${s}`)]));
  for (const game of games) {
    game.hidden = !used.has(game.id);
    if (game.parts) game.parts = game.parts.filter((p) => used.has(`${game.id}|${p.id}`));
  }
  games.push(...groups.values());
};

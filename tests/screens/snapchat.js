// The two spaces: TikTok and Snapchat, on a phone, inside the app and on a computer.
const { chromium, devices } = require('playwright');
const out = process.env.OUT || __dirname, base = 'http://127.0.0.1:8123/status.html';
const WV = 'Mozilla/5.0 (Linux; Android 14; Pixel 7; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/131.0 Mobile Safari/537.36';
(async () => {
  let bad = 0;
  const views = { phone: { ...devices['Pixel 7'], deviceScaleFactor: 1.5 }, small: { viewport: { width: 320, height: 640 }, isMobile: true, hasTouch: true }, app: { ...devices['Pixel 7'], deviceScaleFactor: 1, userAgent: WV }, computer: { viewport: { width: 1366, height: 900 } } };
  await Promise.all(Object.entries(views).filter(([n]) => new RegExp(process.argv[2] || '.').test(n)).map(async ([name, view]) => {
    const check = (what, ok, d = '') => { if (!ok) bad++; console.log(ok ? 'PASS' : 'FAIL', name + ': ' + what, ok ? '' : JSON.stringify(d)); };
    const browser = await chromium.launch(), ctx = await browser.newContext({ ...view, locale: 'fr-FR', timezoneId: 'Europe/Paris', serviceWorkers: 'block' });
    const p = await ctx.newPage(), errors = []; p.setDefaultTimeout(6000); let gone = false, snap = { setup: {}, accounts: [{ id: 'anime', title: 'Animé', icon: 'star', name: '' }, { id: 'foot', title: 'Football', icon: 'ball', name: '' }] };
    p.on('pageerror', e => errors.push(e.message));
    p.on('console', m => { if (m.type() === 'error' && !/api\.github\.com|403|429|404|ERR_|Failed to load/.test(m.text() + m.location().url)) errors.push(m.text()); });
    await p.route('https://api.github.com/**', r => r.fulfill({ status: 404, body: '' }));
    let stock = null; await p.route('**/data/snapstock.json*', r => stock ? r.fulfill({ contentType: 'application/json', body: JSON.stringify(stock) }) : r.fulfill({ status: 404, body: '' }));
    const went = []; await ctx.route('https://www.tiktok.com/**', r => { went.push(r.request().url()); return r.abort(); });
    await p.route('**/data/snap.json*', r => gone ? r.fulfill({ status: 404, body: '' }) : snap ? r.fulfill({ contentType: 'application/json', body: JSON.stringify(snap) }) : r.continue());
    if (name === 'app') await p.addInitScript(() => { const kept = k => JSON.parse(sessionStorage[k] || 'null'); window.AstraNative = { info: () => JSON.stringify({ version: 4, updates: true, update: 0, notifications: true, tiktok: true, synced: 1, items: {}, ...kept('info') }), publish: id => { sessionStorage.published = JSON.stringify([...kept('published') || [], id]); } }; });
    const state = () => p.evaluate(() => ({
      tab: document.documentElement.dataset.tab, hash: location.hash, space: [...document.querySelectorAll('.spaces button[aria-pressed=true]')].map(b => b.dataset.space).join(),
      nav: [...document.querySelectorAll('.tabs button')].filter(b => b.offsetParent || getComputedStyle(b).display !== 'none' && !b.hidden).map(b => b.dataset.tab).join(),
      panels: [...document.querySelectorAll('.panel')].filter(x => !x.hidden).map(x => x.id).join(), selected: [...document.querySelectorAll('.tabs [aria-selected=true]')].map(b => b.dataset.tab).join(),
      wide: document.documentElement.scrollWidth - innerWidth, top: scrollY,
    }));
    const text = async sel => (await p.locator(sel).allInnerTexts()).join(' | ').replace(/\s+/g, ' ').trim();
    await p.goto(base); await p.waitForTimeout(1200);
    let s = await state();
    check('opens on TikTok, with its 5 tabs only', s.tab === 'publier' && s.space === 'tiktok' && s.nav === 'publier,stats,avis,bot,archive' && s.wide <= 0, s);
    await p.screenshot({ path: `${out}/${name}-tiktok.png` });
    await p.click('[data-space=snap]'); await p.waitForTimeout(700); s = await state();
    check('Snapchat opens the anime account, with 2 tabs only', s.tab === 'anime' && s.hash === '#anime' && s.space === 'snap' && s.nav === 'anime,foot' && s.panels === 'panel-anime' && s.selected === 'anime' && s.wide <= 0, s);
    const steps = await text('#panel-anime .setup');
    check('7 steps, none done, only the first one open', /0 sur 7/.test(steps) && (await p.locator('#panel-anime .setup-steps li').count()) === 7 && (await p.locator('#panel-anime .setup-steps details').count()) === 6 && !/SNAP_KEYS/.test(steps) && /Écris-le dans notre conversation/.test(steps) && !/Storrito|STORRITO|\$/.test(await p.locator('#panel-anime').textContent()), steps);
    await p.screenshot({ path: `${out}/${name}-anime.png`, fullPage: true });
    const line = (panel, n) => p.locator(`#panel-${panel} .setup-steps li`).nth(n), tick = (panel, n) => line(panel, n).locator('button.tick');
    await line('anime', 3).locator('summary').click(); await p.waitForTimeout(150);
    check('you can look at a later step', /SNAP_KEYS/.test(await line('anime', 3).innerText()) && /secrets\/actions\/new$/.test(await line('anime', 3).locator('a').first().getAttribute('href')), await line('anime', 3).innerText());
    const v = new URL(await line('anime', 3).locator('a', { hasText: 'Vérifier' }).getAttribute('href'));
    check('"Vérifier" asks the bot', v.origin + v.pathname === 'https://github.com/Styrio45/repost-bot/issues/new' && v.searchParams.get('title') === 'Relier Snapchat : clés' && /appuie sur «\sVérifier\s»/.test(await line('anime', 3).innerText()), v.href);
    await p.screenshot({ path: `${out}/${name}-anime-open.png`, fullPage: true });
    check('the name is not for you to tick', !(await tick('anime', 0).count()));
    snap.accounts[0].name = 'animeeditmaster'; snap.accounts[1].name = 'foot2rue2026'; snap.accounts[1].followers = 31700; await p.reload(); await p.waitForTimeout(1000);
    check('the bot has the name: step 1 is done, the second one opens', /1 sur 7/.test(await text('#panel-anime .setup')) && /@animeeditmaster/.test(await text('#panel-anime')) && /aucune publicité/.test(await text('#panel-anime .setup')) && (await line('anime', 1).locator('a').getAttribute('href')) === 'https://ads.snapchat.com/', await text('#panel-anime'));
    await p.screenshot({ path: `${out}/${name}-anime-named.png`, fullPage: true });
    await tick('anime', 1).click(); await p.waitForTimeout(100);
    check('you tick the second one', /2 sur 7/.test(await text('#panel-anime .setup')) && /Je vérifie quand tu m'écris/.test(await text('#panel-anime .setup')), await text('#panel-anime .setup'));
    if (name !== 'app') await ctx.grantPermissions(['clipboard-read', 'clipboard-write']);
    const copied = async (n, label) => { if (name !== 'app') await p.evaluate(() => navigator.clipboard.writeText('')); await line('anime', n).locator('button', { hasText: label }).click(); if (name === 'app') return null; for (let k = 0; k < 30; k++) { const x = await p.evaluate(() => navigator.clipboard.readText()); if (x) return x; await p.waitForTimeout(50); } return ''; };
    const [c1, c2] = [await copied(2, 'Copier le nom'), await copied(2, "Copier l'adresse")];
    check('the name and the address are copied', name === 'app' || c1 === 'Astra Publisher' && c2 === 'https://styrio45.github.io/repost-bot/snapchat.html', [c1, c2]);
    await p.click('#tab-foot'); await p.waitForTimeout(700); s = await state();
    check('football: the common step is ticked too, not the one of the other account', s.tab === 'foot' && s.panels === 'panel-foot' && /2 sur 7/.test(await text('#panel-foot .setup')) && /@foot2rue2026 · 31.700 abonnés/.test(await text('#panel-foot')) && s.wide <= 0, [s, await text('#panel-foot .setup')]);
    await p.screenshot({ path: `${out}/${name}-foot.png`, fullPage: true });
    await p.focus('#tab-foot'); await p.keyboard.press('ArrowRight'); await p.waitForTimeout(200);
    check('arrow keys stay in Snapchat', (await state()).tab === 'anime', await state());
    await p.goBack(); await p.waitForTimeout(400);
    check('the back button returns to TikTok', (await state()).tab === 'publier' && (await state()).space === 'tiktok', await state());
    await p.click('#tab-stats'); await p.waitForTimeout(500); await p.click('[data-space=snap]'); await p.waitForTimeout(300); s = await state();
    check('Snapchat reopens the account you left', s.tab === 'anime', s);
    await p.click('[data-space=tiktok]'); await p.waitForTimeout(500); s = await state();
    check('TikTok reopens the tab you left', s.tab === 'stats' && s.nav === 'publier,stats,avis,bot,archive', s);
    await p.click('.brand'); await p.waitForTimeout(300); check('the logo opens Publier', (await state()).tab === 'publier', await state());
    // what the bot ticks later
    const go = async (setup, more = {}, accounts = null, keep = false) => { snap = { client_id: '7eacd8be-d6ac-41df-9129-c0f75a2c642d', accounts: accounts || [{ id: 'anime', title: 'Animé', icon: 'star', name: '@anime.zone', followers: 38211, linked: false }, { id: 'foot', title: 'Football', icon: 'ball', name: 'foot.zone', linked: false }], setup, ...more }; if (!keep) await p.evaluate(() => localStorage.clear()); await p.goto(base + '#anime'); await p.reload(); await p.waitForTimeout(900); return text('#panel-anime'); };
    let a = await go({ pro: true, app: true, given: false, problem: 'given' }, { client_id: '', stopped: "il faut le Client ID et la clé secrète dans SNAP_KEYS, l'un sous l'autre" }); s = await state();
    check('a direct link opens the account; what I checked is ticked, the problem is told', s.tab === 'anime' && /@anime\.zone · 38.211 abonnés/.test(a) && /3 sur 7/.test(a) && /Il faut le Client ID/.test(a) && /SNAP_KEYS$/.test(await line('anime', 3).locator('a').first().getAttribute('href')), [s, a.slice(0, 600)]);
    await p.screenshot({ path: `${out}/${name}-anime-problem.png`, fullPage: true });
    a = await go({ pro: true, app: true, given: true });
    check('the keys are there: the message is ready', /4 sur 7/.test(a) && /Copier le message/.test(a) && (await line('anime', 4).locator('a').nth(1).getAttribute('href')) === 'https://businesshelp.snapchat.com/s/contactsupport', a.slice(0, 700));
    const mail = await line('anime', 4).locator('a').nth(0).getAttribute('href'), m = new URL(mail), field = k => decodeURIComponent(m.search.slice(1).split('&').find(x => x.startsWith(k + '=')).slice(k.length + 1));
    check('the e-mail is written, to the right team', m.protocol === 'mailto:' && m.pathname === 'profile-api-dev-support@snapchat.com' && field('subject') === 'Public Profile API: allowlist request for Astra Publisher' && /^Hello,\r\n\r\nPlease allowlist/.test(field('body')) && /- @anime\.zone \(38,211 subscribers\)\r\n- @foot\.zone\r\n/.test(field('body')) && !m.search.includes('+') && (await line('anime', 4).locator('a').nth(0).getAttribute('target')) === null && mail.length < 1900, [mail.length, mail.slice(0, 200)]);
    await line('anime', 5).locator('summary').click(); check('while you wait: their own site', /à la main/.test(await line('anime', 5).innerText()) && (await line('anime', 5).locator('a').getAttribute('href')) === 'https://my.snapchat.com/', await line('anime', 5).innerText());
    await p.screenshot({ path: `${out}/${name}-anime-ask.png`, fullPage: true });
    const message = await copied(4, 'Copier le message');
    check('the message has the ID and both accounts, and says the truth', name === 'app' || /OAuth client ID: 7eacd8be-/.test(message) && /- @anime\.zone \(38,211 subscribers\)\n- @foot\.zone\n/.test(message) && /made by another creator/.test(message) && !/undefined|null/.test(message), message);
    if (name === 'computer') require('fs').writeFileSync(out + '/message.txt', message);
    check('no "Relier" button before their yes', !(await line('anime', 6).locator('a').count()));
    await tick('anime', 5).click(); await p.waitForTimeout(150);
    check('you tick their yes: "Relier" appears', new URL(await line('anime', 6).locator('a').getAttribute('href')).searchParams.get('state') === 'anime' && /5 sur 7/.test(await text('#panel-anime .setup')), await text('#panel-anime .setup'));
    await tick('anime', 5).click(); await p.waitForTimeout(150); check('...ticked by mistake: it goes away', !(await line('anime', 6).locator('a').count()));
    a = await go({ pro: true, app: true, given: true, asked: true, approved: true });
    const u = new URL(await line('anime', 6).locator('a').getAttribute('href'));
    check('allowed: one button links the account', u.origin + u.pathname === 'https://accounts.snapchat.com/login/oauth2/authorize' && u.searchParams.get('client_id') === '7eacd8be-d6ac-41df-9129-c0f75a2c642d' && u.searchParams.get('redirect_uri') === 'https://styrio45.github.io/repost-bot/snapchat.html' && u.searchParams.get('scope') === 'snapchat-profile-api' && u.searchParams.get('state') === 'anime' && u.searchParams.get('response_type') === 'code', u.href);
    const three = [{ id: 'anime', title: 'Animé', icon: 'star', name: 'anime.zone', linked: true, followers: 38211 }, { id: 'foot', title: 'Football', icon: 'ball', name: 'foot.zone', linked: false, problem: "Snapchat a coupé l'accès à ce compte : relie-le de nouveau" }, { id: 'cars', title: 'Voitures', icon: 'bolt', name: '', linked: false }, { id: 'stats', title: 'Piège' }, { id: 'X"><b>', title: 'x' }];
    a = await go({ pro: true, app: true, given: true, asked: true, approved: true }, {}, three, true); s = await state();
    check('all done: it says so', /Tout est fait/.test(a) && /Relié/.test(a), a.slice(0, 300));
    check('a new account: its tab appears by itself', s.nav === 'anime,foot,cars' && s.wide <= 0 && /3 comptes|4 comptes/.test(await text('[data-space=snap]')), [s, await text('[data-space=snap]')]);
    await p.click('#tab-cars'); await p.waitForTimeout(500); s = await state();
    check('...and its page: only its own two steps are left', s.tab === 'cars' && s.panels === 'panel-cars' && /5 sur 7/.test(await text('#panel-cars .setup')), [s, await text('#panel-cars .setup')]);
    await p.screenshot({ path: `${out}/${name}-cars.png`, fullPage: true });
    await p.reload(); await p.waitForTimeout(900); check('...a direct link opens it', (await state()).tab === 'cars', await state());
    await p.click('#tab-foot'); await p.waitForTimeout(300); check('an account that was cut says so', /coupé l'accès/.test(await text('#panel-foot .setup')) && await line('foot', 6).locator('a').count() === 1, await text('#panel-foot .setup'));
    await p.click('#tab-anime'); await p.waitForTimeout(300);
    await p.locator('#panel-anime .setup button', { hasText: 'OK' }).click(); check('"OK" hides the card', await p.locator('#panel-anime .setup').isHidden());
    gone = true; await p.reload(); await p.waitForTimeout(900);
    check('without the file, the steps are still there', /sur 7/.test(await text('#panel-anime .setup')), await text('#panel-anime'));
    // what your own videos say, and the creators to ask
    const study = { on: '2026-12-22', videos: 32, middle: 72, full: [2, 30], batch: 10, best: [{ views: 476, title: 'Dragon Ball <b>x</b>' }, { views: 434, title: 'La chute de Sukuna' }, { views: 5 }], good: ['Un héros connu,', 'qui se transforme.'], bad: ['Les combats sans héros :', '140 vues au mieux.'] };
    const who = [{ name: 'ooomin', about: 'Goku en figurines', link: 'https://www.tiktok.com/@ooomin/video/1', state: 'new' }, { name: 'notl.86', about: '', link: 'javascript:alert(1)', state: 'yes' }, { name: 'said_no', link: '', state: 'no' }, { name: '<img>', state: 'new' }];
    gone = false;
    a = await go({}, {}, [{ id: 'anime', title: 'Animé', icon: 'star', name: 'anime.zone', study: { ...study, videos: 1454, counted: 32, full: [12, 1454], side: 36 }, creators: who }]); s = await state();
    check('all the videos were watched, only some have public views', /1\s?454 vidéos, toutes regardées/i.test(a) && /n'affiche les vues que de tes 32 dernières Spotlight : la moitié en ont 72 ou moins/.test(a) && /1442 vidéos sur 1454 ne remplissent pas l'écran, dont 36 couchées sur le côté :/.test(a) && s.wide <= 0, [a.slice(300, 1300), s]);
    gone = false; a = await go({}, {}, [{ id: 'anime', title: 'Animé', icon: 'star', name: 'anime.zone', study, creators: who }, { id: 'foot', title: 'Football', icon: 'ball', name: 'foot.zone', study: { best: [] }, creators: [] }]); s = await state();
    check('what works on the account', /32 dernières vidéos/i.test(a) && /1 Dragon Ball <b>x<\/b> 476 vues 2 La chute de Sukuna 434 vues La moitié de tes vidéos ont 72 vues ou moins/.test(a) && /28 vidéos sur 30 ne remplissent pas l'écran :/.test(a) && /Jusqu'à 10 vidéos d'un coup/.test(a) && /mardi 22 décembre 2026/.test(a) && s.wide <= 0, [a.slice(300, 1500), s]);
    const rows = p.locator('#panel-anime .asks li'), at = (n, label) => rows.nth(n).locator('a', { hasText: label });
    check('the creators to ask: not those who said no', (await rows.count()) === 2 && /@ooomin Goku en figurines Voir Lui écrire Il a dit oui @notl\.86 Voir D'accord/.test(a) && /1 d'accord/.test(a) && (await at(0, 'Voir').getAttribute('href')) === 'https://www.tiktok.com/@ooomin/video/1' && (await at(1, 'Voir').getAttribute('href')) === 'https://www.tiktok.com/@notl.86', await text('#panel-anime .asks'));
    const y = new URL(await at(0, 'Il a dit oui').getAttribute('href'));
    check('"Il a dit oui" tells the bot, without writing to a stranger', y.origin + y.pathname === 'https://github.com/Styrio45/repost-bot/issues/new' && y.searchParams.get('title') === 'Relier Snapchat : accord anime ooomin' && !/@/.test(y.searchParams.get('body')), y.href);
    if (name !== 'app') { await p.evaluate(() => navigator.clipboard.writeText('')); const [tab] = await Promise.all([ctx.waitForEvent('page'), at(0, 'Lui écrire').click()]); await p.waitForTimeout(300); await p.bringToFront(); let c = ''; for (let k = 0; k < 30 && !c; k++) { c = await p.evaluate(() => navigator.clipboard.readText()); await p.waitForTimeout(50); } check('one tap copies the message and opens the creator', /^Hi! I run an anime page on Snapchat \(@anime\.zone\)/.test(c) && /answer yes/.test(c) && c.length < 400 && went.join() === 'https://www.tiktok.com/@ooomin', [c, went]); await tab.close(); }
    await p.screenshot({ path: `${out}/${name}-anime-study.png`, fullPage: true });
    await p.click('#tab-foot'); await p.waitForTimeout(400); check('nothing known: no empty card', (await p.locator('#panel-foot .snap-card:not([hidden])').count()) === 0 && (await p.locator('#panel-foot > .card:not([hidden])').count()) === 3, await text('#panel-foot'));
    // the videos that wait, then those that went out
    const vid = (id, creator = '') => ({ id, kind: 'x', title: `<i>Titre</i> ${id}`, creator, caption: `Texte ${id} #quiz`, video: `http://127.0.0.1:8123/v/${id}.mp4`, thumb: '', duration: 33 });
    stock = { accounts: { anime: ['q1', 'q2', 'q3'].map(i => vid('anime-' + i)).concat(vid('anime-r1', 'ooomin'), vid('anime-r2', 'fyemaj'), vid('anime-r3', 'ooomin'), { id: '../x', video: 'javascript:1' }), foot: 5, cars: [] } };
    const acc = more => [{ id: 'anime', title: 'Animé', icon: 'star', name: 'anime.zone', creators: [], ...more }, { id: 'foot', title: 'Football', icon: 'ball', name: 'foot.zone' }];
    a = await go({ pro: true, app: true, given: true, asked: true }, {}, acc({})); s = await state(); const reels = () => p.locator('#panel-anime .reels li').allInnerTexts().then(x => x.map(y => y.replace(/\s+/g, ' ').trim()));
    let r1 = await reels(); check('the videos that wait: two reposts, then a quiz', r1.map(x => /r\d|q\d/.exec(x)[0]).join() === 'r1,r2,q1,r3,q2,q3' && /Repost · @ooomin/.test(r1[0]) && /Quiz$/.test(r1[2]) && /<i>Titre<\/i>/.test(r1[0]) && /6 prêtes/.test(a) && /ton téléphone te prévient et ouvre Snapchat/.test(a) && /Snapchat réfléchit/.test(a) && s.wide <= 0, [r1, s, a.slice(0, 300)]);
    await p.screenshot({ path: `${out}/${name}-reels.png` });
    await p.locator('#panel-anime .reels .thumb').nth(2).click(); await p.waitForTimeout(500); let d = await text('dialog[open]'); const la = n => p.locator('dialog[open] a', { hasText: n }).getAttribute('href');
    check('one opens: its text, and what you can do with it', /Titre<\/i> anime-q1 Quiz · pour @anime\.zone Texte anime-q1 #quiz Télécharger Copier le texte Je l'ai postée/.test(d) && (await la('Télécharger')) === 'http://127.0.0.1:8123/v/anime-q1.mp4' && new URL(await la("Je l'ai postée")).searchParams.get('title') === 'Relier Snapchat : postée anime anime-q1' && (await state()).wide <= 0, d);
    if (name !== 'app') { await p.evaluate(() => navigator.clipboard.writeText('')); await p.locator('dialog[open] button', { hasText: 'Copier le texte' }).click(); let c = ''; for (let k = 0; k < 30 && !c; k++) { c = await p.evaluate(() => navigator.clipboard.readText()); await p.waitForTimeout(50); } check('its text is copied', c === 'Texte anime-q1 #quiz', c); }
    await p.goBack(); await p.waitForTimeout(400); check('the back button closes it, and stays there', !(await p.locator('dialog[open]').count()) && (await state()).tab === 'anime', await state());
    const at_ = h => new Date(Date.now() + h * 36e5).toISOString();
    a = await go({ pro: true, app: true, given: true, asked: true, approved: true }, {}, acc({ linked: true, items: [{ ...vid('anime-r1', 'ooomin'), state: 'live', at: at_(-9), link: 'https://www.snapchat.com/spotlight/W7', views: 4321 }, { ...vid('anime-q1'), state: 'refused', at: at_(-6), why: 'refusée par Snapchat' }, { ...vid('anime-r2', 'fyemaj'), state: 'given', at: at_(3) }, { ...vid('old'), state: 'posted', at: at_(-30) }] })); s = await state(); r1 = await reels();
    const l1 = (await p.locator('#panel-anime .top-list li').allInnerTexts()).map(x => x.replace(/\s+/g, ' ').trim());
    check('those that went out are no longer in the row', r1.map(x => /r\d|q\d/.exec(x)[0]).join() === 'r3,q2,q3' && /3 prêtes/.test(a) && /Elles partent toutes seules/.test(a) && s.wide <= 0, [r1, s]);
    check('what became of them, the newest first', l1.length === 4 && /anime-r2 .*Repost · @fyemaj Programmée/.test(l1[0]) && /anime-q1 .*refusée par Snapchat Refusée/.test(l1[1]) && /anime-r1 .*4\s?321 vues/.test(l1[2]) && /Postée par toi/.test(l1[3]) && (await p.locator('#panel-anime .top-list a').first().getAttribute('href')) === 'https://www.snapchat.com/spotlight/W7', l1);
    await p.screenshot({ path: `${out}/${name}-sent.png`, fullPage: true }); stock = null;
    // posted from your phone, as long as Snapchat has not said yes
    const hand = (id, h) => ({ ...vid(id), state: 'hand', at: at_(h) }), day = items => go({ pro: true, app: true, given: true, asked: true }, {}, acc({ items: items.map(([id, h]) => hand(id, h)) }));
    const card = p.locator('#panel-anime .snap-card').first(), lines = async () => (await card.locator('.top-list li').allInnerTexts()).map(x => x.replace(/\s+/g, ' ').trim()), inApp = name === 'app';
    const phone = info => p.evaluate(i => sessionStorage.setItem('info', JSON.stringify(i)), info), asked = () => p.evaluate(() => JSON.parse(sessionStorage.published || '[]'));
    if (inApp) await phone({ version: 5 });
    stock = { accounts: { anime: ['q1', 'q2', 'q3'].map(i => vid('anime-' + i)) } }; a = await day([['anime-old', -60], ['anime-q0', -26], ['anime-q1', -2], ['anime-q2', 1]]); s = await state(); let c0 = await text('#panel-anime .snap-card >> nth=0');
    check('to post by hand: the latest one that is due is on top', /Sur @anime\.zone À poster Maintenant/i.test(c0) && /anime-q1$/.test((await card.locator('h3').innerText()).trim()) && !/anime-old/.test(a) && /Depuis ton téléphone/.test(a) && s.wide <= 0, [c0, s]);
    r1 = await reels(); check('...those are not in the row of the next ones', r1.length === 1 && /q3/.test(r1[0]) && /1 prête/.test(a) && !/Tes publications/.test(a), r1);
    const l2 = await lines(); check('...the others below, the oldest first, with their time', l2.length === 2 && /anime-q0 .*· \d\d:\d\d/.test(l2[0]) && /anime-q2 .*· \d\d:\d\d/.test(l2[1]), l2);
    await p.screenshot({ path: `${out}/${name}-hand${inApp ? '-old' : ''}.png` });
    check(inApp ? 'an app that is not up to date: it says that it will come' : 'without the app: it says where to do it', (inApp ? /se met à jour toute seule/ : /Ouvre l'application sur ton téléphone/).test(c0) && !/Poster/.test(c0) && /Voir la vidéo/.test(c0), c0);
    await card.locator('.btn.big').click(); await p.waitForTimeout(400); d = await text('dialog[open]');
    check('...and the video opens, to download it with its text', /anime-q1 Quiz · pour @anime\.zone Texte anime-q1 #quiz Télécharger Copier le texte$/.test(d), d); await p.goBack(); await p.waitForTimeout(300);
    if (inApp) {
      await phone({ version: 6, items: { 'anime-q0': { state: 'handed' } } }); a = await day([['anime-q0', -26], ['anime-q1', -2], ['anime-q2', 1]]); c0 = await text('#panel-anime .snap-card >> nth=0');
      check('the app opens Snapchat: one big button, and what is left to do there', /Vérifie que c'est le compte anime\.zone\. Choisis Spotlight, colle le texte \(déjà copié\) et envoie\. Poster sur Snapchat/.test(c0) && /anime-q0 Ouverte dans Snapchat Recommencer/.test(c0) && (await state()).wide <= 0, c0);
      await p.screenshot({ path: `${out}/${name}-hand.png` });
      await card.locator('.btn.big').click(); await card.locator('button', { hasText: 'Recommencer' }).click(); await card.locator('.top-list .btn', { hasText: 'Poster' }).click();
      check('...each button gives its own video to the app', (await asked()).join() === 'anime-q1,anime-q0,anime-q2', await asked());
      await phone({ version: 6, items: Object.fromEntries(['q0', 'q1', 'q2'].map(i => ['anime-' + i, { state: 'handed' }])) }); await p.evaluate(() => window.onAstra()); await p.waitForTimeout(300); c0 = await text('#panel-anime .snap-card >> nth=0');
      check('...all opened: it says so at once', /Tout est posté Fait/.test(c0) && !/Poster|undefined|null/.test(c0) && (await lines()).length === 3, c0);
      await p.screenshot({ path: `${out}/${name}-hand-done.png` }); await p.evaluate(() => sessionStorage.clear());
    }
    a = await day([['anime-q1', 20]]); c0 = await text('#panel-anime .snap-card >> nth=0'); check('the next one is for later: its day and time', /À poster (Aujourd'hui|Demain) · \d\d:\d\d/.test(c0) && !/undefined|null/.test(c0) && !(await lines()).length, c0); stock = null;
    const link = base.replace('status.html', 'snapchat.html'), see = async q => { await p.goto(link + q); await p.waitForTimeout(300); return [await text('main:not([hidden])'), await p.evaluate(() => [location.search, document.documentElement.scrollWidth - innerWidth, document.documentElement.lang])]; };
    let [t1, i1] = await see(''); check('the page for Snap: what the tool is, in English', /private tool/.test(t1) && /No scraping/.test(t1) && !/Dernière/.test(t1) && i1[1] <= 0 && i1[2] === 'en', [t1.slice(0, 200), i1]);
    await p.screenshot({ path: `${out}/${name}-about.png`, fullPage: true });
    [t1, i1] = await see('?code=9-fpi16xIN8JNZCv2ZeAxR95jE94YTqvdJ8kqmXCJTc&state=anime');
    const g = new URL(await p.locator('#link a').getAttribute('href'));
    check('back from Snapchat: one button gives the code to the bot', /Dernière touche/.test(t1) && i1[0] === '' && i1[2] === 'fr' && g.origin + g.pathname === 'https://github.com/Styrio45/repost-bot/issues/new' && g.searchParams.get('title') === 'Relier Snapchat : anime' && /```\n9-fpi16xIN8JNZCv2ZeAxR95jE94YTqvdJ8kqmXCJTc\n```/.test(g.searchParams.get('body')), [t1, i1, g.href]);
    if (name === 'computer') require('fs').writeFileSync(out + '/issue.json', JSON.stringify({ title: g.searchParams.get('title'), body: g.searchParams.get('body') }));
    await p.screenshot({ path: `${out}/${name}-link.png` });
    [t1] = await see('?error=access_denied&state=foot'); check('you said no', /Rien n'est relié/.test(t1) && (await p.locator('#link a').getAttribute('href')) === 'status.html#foot', t1);
    [t1] = await see('?error=invalid_scope%3Cimg%3E&state=foot'); check('Snapchat has not opened the access', /Pas encore ouvert/.test(t1) && /invalid_scopeimg/.test(t1) && !(await p.locator('#link img').count()), t1);
    check('no error', !errors.length, errors);
    await ctx.close();
  }));
  process.exit(bad ? 1 : 0);
})();

// A made-up account for the tests of « Ma croissance »: what came and what left each day, up to today (Paris).
const DAY = 864e5, zone = t => new Date(t).toLocaleString('en-US', { timeZone: 'Europe/Paris', timeZoneName: 'longOffset' }).match(/GMT([+-]\d\d:\d\d)/)[1];
const key = t => new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Paris' }).format(t), midnight = k => Date.parse(`${k}T00:00:00${zone(Date.parse(k + 'T00:00:00Z'))}`);
/** days: [[up, down, posts], ...] the last one is today; base: the followers before the first of them. */
module.exports = function account(base, days, { hours = 10, old = false, now = Date.now() } = {}) {
  const noon = Date.parse(key(now) + 'T12:00:00Z'), history = [], readings = [], videos = []; let n = base, likes = 1000, views = 20000;
  days.forEach(([up, down, posts], i) => {
    const back = days.length - 1 - i, d = key(noon - back * DAY), start = midnight(d), end = Math.min(now, start + DAY - 9e5), at = share => new Date(start + (end - start) * share).toISOString();
    const read = share => { if (back < hours) readings.push({ t: at(share), followers: n }); };
    if (!i) read(0.02); n -= down; if (down) read(0.3); n += Math.floor(up / 2); read(0.55); n += Math.ceil(up / 2); read(0.97);
    likes += up * 9 + 3; views += up * 120 + 200; history.push({ d, followers: n, likes, views, videos: i, ...(old ? {} : { up, down }) });
    for (let k = 0; k < posts; k++) videos.push({ id: `${i}${k}`, t: at((k + 1) / (posts + 1)), title: `Clip ${i}-${k}`, views: 100 + k, likes: 9, comments: 1, shares: 2, saves: 1, duration: 20, link: 'https://www.tiktok.com/@x/video/1', bot: true });
  });
  return { updated: new Date(now - 12 * 6e4).toISOString(), account: { username: 'astraquantinutum40k', followers: n, following: 0, likes, videos: videos.length }, history, ...(old ? {} : { readings }), videos };
};

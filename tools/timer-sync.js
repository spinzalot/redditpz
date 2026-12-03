// "Timer sync" bookmarklet: tap it on members.onepeloton.com during a class and it opens Sean's timer
// for that class, already at the point you've reached: sourdoughrides.com/ride/<class id>/timer#at=<seconds>.
// Build with tools/build-timer-sync.sh (writes tools/timer-sync.txt and tools/timer-sync-staging.txt).
//
// "Seconds" is your pedaling time from Peloton's performance graph (seconds_since_pedaling_start), which
// matched the bike's elapsed time within a second in testing, pauses included. LAG adds the seconds that pass
// between reading it and the timer page starting (about 2 on an iPhone, measured on staging, Dec 3).
//
// No percent signs and no line breaks inside strings: Safari decodes % in a javascript: bookmark, and
// bookmarks drop line breaks.
(() => {
  const SITE = 'https://sourdoughrides.com';   // the build swaps this for staging in the staging copy
  const LAG = 2;   // seconds: the lookup and the timer page loading
  const box = document.createElement('div');
  box.style.cssText = 'position:fixed;z-index:2147483647;top:12px;left:12px;right:12px;margin:0 auto;max-width:440px;padding:14px 16px;' +
    'background:#fff;color:#111;font:15px/1.45 -apple-system,system-ui,sans-serif;border:2px solid #0d9488;border-radius:12px;' +
    'box-shadow:0 6px 24px rgba(0,0,0,.3);white-space:pre-wrap';
  box.onclick = () => box.remove();
  document.body.appendChild(box);
  const say = t => { box.textContent = 'Timer sync: ' + t; };
  if (!/(^|\.)onepeloton\.com$/.test(location.hostname)) {
    say('Open members.onepeloton.com during your class, then tap this bookmark there. (Tap to close.)');
    return;
  }
  let token = '';
  const look = v => { try { const j = JSON.parse(v); const b = j && (j.body || j);
    return (b && (b.access_token || (b.token && b.token.access_token))) || ''; } catch (e) { return ''; } };
  [localStorage, sessionStorage].forEach(st => { for (let i = 0; i < st.length && !token; i++) token = look(st.getItem(st.key(i))); });
  const api = p => {
    const c = new AbortController(); setTimeout(() => c.abort(), 10000);
    return fetch('https://api.onepeloton.com' + p, { credentials: 'include', headers: token ? { Authorization: 'Bearer ' + token } : {}, signal: c.signal })
      .then(r => { if (!r.ok) throw new Error(r.status === 401 ? 'Peloton says you are signed out. Sign in on this page and try again.' : 'Peloton answered ' + r.status); return r.json(); });
  };
  const mmss = s => { s = Math.max(0, Math.round(s)); const m = Math.floor(s / 60); return m + ':' + String(s - 60 * m).padStart(2, '0'); };
  (async () => {
    try {
      say('Finding your class…');
      const me = await api('/api/me');
      const list = await api('/api/user/' + me.id + '/workouts?limit=1&joins=peloton.ride');
      const w = list.data && list.data[0];
      const ride = (w && (w.ride || (w.peloton && w.peloton.ride))) || {};
      if (!w || w.status !== 'IN_PROGRESS') throw new Error('No class in progress. Start your class, then tap this again.');
      if (!ride.id || !/^[0-9a-f]{32}$/.test(ride.id)) throw new Error('This workout isn\'t a class (Just Ride or a scenic ride?), so there is no timer for it.');
      const g = await api('/api/workout/' + w.id + '/performance_graph?every_n=1');
      const ped = g.seconds_since_pedaling_start || [];
      const ridden = ped.length ? ped[ped.length - 1] : 0;
      if (!ridden) throw new Error('Peloton has no ride time yet. Pedal for a few seconds, then tap again.');
      const at = Math.floor(ridden) + LAG;
      if (ride.duration && at >= ride.duration) throw new Error('This class is already over.');
      say((ride.title || 'Your class') + ' at ' + mmss(at) + '. Opening the timer…');
      location.href = SITE + '/ride/' + ride.id + '/timer#at=' + at;
    } catch (e) {
      say((e.name === 'AbortError' ? 'Peloton didn\'t answer in time. Try again.' : e.message) + ' (Tap to close.)');
    }
  })();
})();

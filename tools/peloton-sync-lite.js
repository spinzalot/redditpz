// Rides Sync "lite": the same sync as tools/peloton-sync.js (v7), shortened to fit a bookmark on an Android phone.
// Chrome on Android keeps only the first 5,000 characters of a bookmark's address (FEEDBACK.md #1 and #4: the
// full build, ~7,300, came through cut at exactly 5,000). Built by `sh tools/build-bookmarklet.sh lite` into
// tools/rides-sync-bookmark-lite.txt; tests/bm_power_lite.py runs every bookmark check on it.
// Same handoff as the full build: the #pz= CSV, &f, &from, &u, &pid, &pw (saved power), &mhr and &v=7, and the same
// localStorage keys, so it and the full build can be used side by side. Left out to save space: the Shortcut's
// completion() (bookmark only), the uncompressed fallback (Chrome has CompressionStream), the 4-pages-at-once
// full read (one page at a time), and longer wording. Kept: token search, retries, reading around a workout
// Peloton can't return, saved power.
(() => {
  const SITE = 'https://sourdoughrides.com', L = localStorage, enc = encodeURIComponent, R = Math.round;
  const box = document.createElement('div');
  box.style.cssText = 'position:fixed;z-index:99999;inset:9px 9px auto;padding:12px;background:#fff;color:#000;font:16px sans-serif';
  box.onclick = () => box.remove();
  document.body.appendChild(box);
  const say = t => { box.textContent = 'RPZ: ' + t; };
  if (!/(^|\.)onepeloton\.com$/.test(location.hostname)) return say('Run this on members.onepeloton.com.');
  const isId = s => /^[0-9a-f]{32}$/.test(s);
  const cyc = w => w.fitness_discipline == 'cycling';
  const rideOf = w => w.ride || (w.peloton && w.peloton.ride) || {};
  // Every token in the page's storage; a 401 tries the next one.
  const found = [];
  [L, sessionStorage].forEach(st => { for (let i = 0; i < st.length; i++) try {
    const j = JSON.parse(st.getItem(st.key(i))), b = j.body || j, t = b.access_token || b.token.access_token;
    t && !found.some(f => f[0] == t) && found.push([t]);
  } catch (x) {} });
  let token = found.length ? found[0][0] : '', doing = 'your account';
  const call = p => fetch('https://api.onepeloton.com' + p, { credentials: 'include', headers: token ? { Authorization: 'Bearer ' + token } : {}, signal: AbortSignal.timeout(15e3) });
  // Peloton's 5xx and 429 get two more tries (1 s, then 3 s) unless quick.
  const api = async (p, quick) => {
    let r;
    for (let n = 0; ; n++) {
      r = await call(p);
      for (let i = 1; r.status == 401 && found[i]; i++) { token = found[i][0]; r = await call(p); }
      if ((r.status < 500 && r.status != 429) || n > 1 || quick) break;
      await new Promise(ok => setTimeout(ok, n ? 3e3 : 1e3));
    }
    if (r.status == 401) throw Error('Peloton says you are signed out: sign in, then try again.');
    if (!r.ok) throw Error('Peloton answered ' + r.status + ' while reading ' + doing + (r.status > 499 ? '; try again in a few minutes.' : '.'));
    return r.json();
  };
  const stamp = s => new Date(s * 1e3).toISOString().slice(0, 16).replace('T', ' ') + ' (+00:00)';
  const pack = async text => {
    const cs = new CompressionStream('deflate-raw'), w = cs.writable.getWriter();
    w.write(new TextEncoder().encode(text)); w.close();
    const a = new Uint8Array(await new Response(cs.readable).arrayBuffer());
    let s = ''; for (const c of a) s += String.fromCharCode(c);
    return '1.' + btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  };
  // A ride's power, heart rate and cadence as 5 s averages, with the FTP it was ridden at (as v7).
  const powerOf = async (w, ride, meFtp) => {
    const [g, d] = await Promise.all([api('/api/workout/' + w.id + '/performance_graph?every_n=1'), api('/api/workout/' + w.id).catch(() => ({}))]);
    const secs = g.seconds_since_pedaling_start || [], n = secs.length ? ((secs[secs.length - 1] - 1) / 5 | 0) + 1 : 0;
    const series = slug => {
      const m = (g.metrics || []).find(x => x.slug == slug), v = (m && m.values) || [], sum = Array(n).fill(0), cnt = Array(n).fill(0);
      secs.forEach((t, i) => { const k = (t - 1) / 5 | 0; if (k >= 0 && k < n && v[i] != null) { sum[k] += v[i]; cnt[k]++; } });
      return v.length ? sum.map((x, k) => cnt[k] ? R(x / cnt[k]) : 0) : [];
    };
    return { w: w.id, c: ride.id, t: ride.title || '', m: R((ride.duration || 0) / 60), at: w.start_time,
      ftp: R((d.ftp_info && d.ftp_info.ftp) || meFtp || 0), s: 5, p: series('output'), h: series('heart_rate'), r: series('cadence') };
  };
  (async () => {
    try {
      say('Reading Peloton...');
      const me = await api('/api/me'), KEY = 'rpzSyncedTo:' + me.id, SENT = 'rpzPowerSent6:' + me.id, pid = isId(me.id) ? '&pid=' + me.id : '';
      let saved = 0, skipped = 0;
      try { saved = +L.getItem(KEY) || 0; } catch (x) {}
      const full = /rpzfull/.test(location.hash) || !saved, cutoff = full ? 0 : saved - 604800;
      const at = (lim, pg) => '/api/user/' + me.id + '/workouts?joins=peloton.ride,peloton.ride.instructor&limit=' + lim + '&sort_by=-created&page=' + pg;
      // A page Peloton can't return (a broken workout in it): its 100 workouts one at a time, skipping the broken ones.
      const page = async q => { try { return (await api(at(100, q))); } catch (e) {
        if (!/answered 5/.test(e.message)) throw e;
        let data = [];
        for (let i = 0; i < 100; i++) try { data = data.concat((await api(at(1, q * 100 + i), 1)).data); } catch (x) { if (++skipped > 20) throw x; }
        return { data };
      } };
      doing = 'your newest rides';
      const first = await page(0), pages = Math.min(first.page_count || 1, 200);
      let all = first.data || [];
      doing = 'older rides';
      // A full sync reads every page; otherwise pages until one reaches back past the last sync (less a week).
      for (let p = 1, d = all; p < pages && (full || d.length && d[d.length - 1].start_time >= cutoff); p++) {
        say('Page ' + (p + 1) + '/' + pages);
        all = all.concat(d = (await page(p)).data || []);
      }
      if (!full) all = all.filter(w => w.start_time >= cutoff);
      const rows = [['Workout Timestamp', 'Instructor Name', 'Length (minutes)', 'Fitness Discipline', 'Title', 'Class Timestamp']];
      let newest = 0;
      all.forEach(w => { const r = rideOf(w);
        if (!cyc(w)) return;
        newest = Math.max(newest, w.start_time || 0);
        r.original_air_time && r.duration && w.start_time &&
          rows.push([stamp(w.start_time), (r.instructor && r.instructor.name) || '', R(r.duration / 60), 'Cycling', r.title || '', stamp(r.original_air_time)]); });
      if (!rows[1] && full) throw Error('No cycling classes found.');
      const data = await pack(rows.map(r => r.map(v => '"' + String(v).replace(/"/g, '""') + '"').join()).join(JSON.parse('"\\n"')));
      // Saved power: only if the rider turned it on (the site says); the newest 5 qualifying classes not sent yet.
      let on, known, fresh, sent = [], pw = '';
      try {
        const a = await (await fetch(SITE + '/rpz/api/power-on?u=' + enc(me.username || '') + pid, { signal: AbortSignal.timeout(5e3) })).json();
        on = a.on === true; fresh = a.fresh === true; known = 1;
      } catch (x) {}
      try { if (known && !on || fresh) L.removeItem(SENT); sent = JSON.parse(L.getItem(SENT) || '[]'); } catch (x) {}
      if (on) {
        const seen = new Set(), todo = [], got = [];
        let n = 0;
        first.data.concat(all).forEach(w => { const r = rideOf(w);
          if (seen.has(w.id) || n > 4) return;
          seen.add(w.id);
          cyc(w) && w.status == 'COMPLETE' && isId(r.id) && w.total_work > 0 && (n++, sent.includes(w.id) || todo.push([w, r])); });
        for (let i = 0; i < todo.length; i++) {
          say('Power ' + (i + 1) + '/' + todo.length);
          try { got.push(await powerOf(todo[i][0], todo[i][1], me.cycling_ftp || me.cycling_workout_ftp)); } catch (x) {}
        }
        pw = got[0] ? await pack(JSON.stringify(got)) : '-';
        try { L.setItem(SENT, JSON.stringify(got.map(g => g.w).concat(sent).slice(0, 20))); } catch (x) {}
      }
      say((rows.length - 1) + ' rides. Opening RPZ...');
      try { newest > saved && L.setItem(KEY, newest); } catch (x) {}
      const mhr = R(+me.customized_max_heart_rate || +me.default_max_heart_rate || 0);
      location.href = SITE + '/programs#pz=' + data + '&f=' + (full ? 1 : 0) + '&from=' + cutoff + '&u=' + enc(me.username || '') +
        pid + (pw ? '&pw=' + pw : '') + (mhr > 119 && mhr < 231 ? '&mhr=' + mhr : '') + '&v=7';
    } catch (e) {
      say(e.name == 'TimeoutError' ? 'Peloton didn\'t answer. Try again.' : e.message);
    }
  })();
})();

// "Sync from Peloton" bookmarklet. Source for PELOTON_BOOKMARKLET in index.html: build with
// tools/build-bookmarklet.sh, which minifies this and writes it into index.html.
//
// Run on members.onepeloton.com while signed in. It reads your cycling workouts through Peloton's
// own API with the sign-in token Peloton keeps on that page (the token never leaves the page), keeps
// the six columns the app's file sync sends (Workout Timestamp, Instructor Name, Length (minutes),
// Fitness Discipline, Title, Class Timestamp), and opens RPZ Challenges with them packed into the
// link's #fragment, which browsers never send to any server. The app then syncs them exactly as it
// would a downloaded workouts file.
//
// Only what's new: it remembers the newest ride it handed over (rpzSyncedTo, in Peloton's own storage
// in this browser) and next time reads newest-first only back to a week before that. It reads the
// whole history the first time, or when the page address has #rpzfull (the app's "full sync" button
// opens Peloton that way when a changed challenge means older rides may now count).
//
// Saved power (only for riders who turn it on in the app's Settings, off by default): this asks the app's server
// whether Saved power is on for your Peloton username (a yes or no, nothing else). While on, each sync also reads the
// power, cadence and heart rate (one reading per 5 seconds of pedaling time) and the FTP of your newest 5 classes it
// hasn't handed over yet (rpzPowerSent, in Peloton's own storage in this browser), and adds them to the link as &pw=.
// While off it reads none. When the server has none saved for you ("fresh": just turned on, or off and on again),
// it forgets what it sent and sends your newest 5 again.
//
// No percent signs anywhere in this file: Safari decodes them in a javascript: bookmark.
//
// The same code also runs as the "Rides Sync" Apple Shortcut (tools/build-shortcut.sh), the shortcut's only action
// being "Run JavaScript on Webpage". There iOS defines completion() and stops a script that hasn't called it within a
// few seconds, far less than a sync takes. So the code calls completion() at once, which lets the shortcut finish,
// and carries on in the page exactly as the bookmarklet does: progress and problems in the box, then it opens the app.
(() => {
  const SC = typeof completion === 'function';
  const APP = 'https://spinzalot.github.io/redditpz/';
  const POWER_ON = 'https://rpz-worker.spinzalot88.workers.dev/rpz/api/power-on?u=';
  const VERSION = 7;   // sent as &v= so the app can tell an older bookmark (none: before Dec 4; 4: saved rides carry the class title;
                       // 5: &mhr=, the max heart rate Peloton uses for your zones; 6: saved power is true 5 s averages;
                       // 7: &pid=, your Peloton user id: the blue check "synced from this Peloton account", and
                       // /power-on finds you by it)
  const box = document.createElement('div');
  box.style.cssText = 'position:fixed;z-index:2147483647;top:12px;left:12px;right:12px;margin:0 auto;max-width:440px;padding:14px 16px;' +
    'background:#fff;color:#111;font:15px/1.45 -apple-system,system-ui,sans-serif;border:2px solid #0d9488;border-radius:12px;' +
    'box-shadow:0 6px 24px rgba(0,0,0,.3);white-space:pre-wrap';
  box.onclick = () => box.remove();
  document.body.appendChild(box);
  const say = t => { box.textContent = 'RPZ: ' + t; };
  // The end of a run: a problem to show, or the app's link to open.
  const fail = t => say(t + ' (Tap to close.)');
  const open = url => { location.href = url; };
  if (SC) completion();
  if (!/(^|\.)onepeloton\.com$/.test(location.hostname)) {
    fail('Open members.onepeloton.com, sign in, then run this ' + (SC ? 'shortcut' : 'bookmark') + ' there.');
    return;
  }
  // Peloton signs its API calls with a token kept in this page's storage; use it only for calls to Peloton.
  // Peloton keeps its sign-in token in this page's storage, sometimes more than one (an old one can linger next to
  // the current one, as on a Windows Chrome). Collect them all, unexpired and newest first, and use the first one
  // Peloton accepts. Tokens are only ever sent to Peloton.
  const expOf = (j, t) => {
    if (j && j.expiresAt) return Number(j.expiresAt);
    try { return JSON.parse(atob(t.split('.')[1].replace(/-/g, '+').replace(/_/g, '/'))).exp || 0; } catch (e) { return 0; }
  };
  const found = [];
  [localStorage, sessionStorage].forEach(st => { for (let i = 0; i < st.length; i++) { try {
    const j = JSON.parse(st.getItem(st.key(i))), b = j && (j.body || j);
    const t = b && (b.access_token || (b.token && b.token.access_token));
    if (t && !found.some(f => f.t === t)) found.push({ t: t, exp: expOf(j, t) });
  } catch (e) {} } });
  const nowS = Date.now() / 1000;
  found.sort((a, b) => ((b.exp > nowS) - (a.exp > nowS)) || (b.exp - a.exp));
  let token = found.length ? found[0].t : '';
  const call = (p, t) => {
    const c = new AbortController(); setTimeout(() => c.abort(), 15000);
    return fetch('https://api.onepeloton.com' + p, { credentials: 'include', headers: t ? { Authorization: 'Bearer ' + t } : {}, signal: c.signal });
  };
  // Peloton's servers sometimes answer 500 (or 502, 503, 429) for a moment: wait and ask again, twice, before
  // giving up, and then say what was being read so a blip can be told from a real problem.
  const wait = ms => new Promise(ok => setTimeout(ok, ms));
  let doing = 'your Peloton account';
  const api = async (p, quick) => {   // quick: no waiting and asking again (used when reading around a broken ride)
    let r = null;
    for (let tries = 0; ; tries++) {
      r = await call(p, token);
      for (let i = 1; r.status === 401 && i < found.length; i++) { token = found[i].t; r = await call(p, token); }   // try the next token
      if (!(r.status >= 500 || r.status === 429) || tries >= 2 || quick) break;
      await wait(tries ? 3000 : 1000);
    }
    if (r.status === 401) throw new Error('Peloton says you are signed out. Sign in on this page and try again.');
    if (!r.ok) throw new Error('Peloton answered ' + r.status + ' while reading ' + doing + (r.status >= 500 ?
      '. That\'s a problem on Peloton\'s side: try again in a few minutes, or sync with your workouts file.' : '.'));
    return r.json();
  };
  const two = n => String(n).padStart(2, '0');
  // "2026-12-01 18:30 (+00:00)": the app and its server read this like the file's own timestamps.
  const stamp = s => { const d = new Date(s * 1000); return d.getUTCFullYear() + '-' + two(d.getUTCMonth() + 1) + '-' + two(d.getUTCDate()) + ' ' +
    two(d.getUTCHours()) + ':' + two(d.getUTCMinutes()) + ' (+00:00)'; };
  const cell = v => '"' + String(v == null ? '' : v).replace(/"/g, '""') + '"';
  const b64url = bytes => { let s = ''; for (let i = 0; i < bytes.length; i += 32768) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 32768));
    return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, ''); };
  // "1." + deflated, or "0." + plain where the browser can't compress. The bytes are written straight into the
  // compressor rather than piped from a Blob: in the Apple Shortcut, the Blob's chunks come from the page's own copy of
  // JavaScript and the compressor rejects them ("Invalid type should be ArrayBuffer").
  const pack = async text => {
    const bytes = new TextEncoder().encode(text);
    if (window.CompressionStream) try {
      const cs = new CompressionStream('deflate-raw'), w = cs.writable.getWriter();
      w.write(bytes); w.close();
      return '1.' + b64url(new Uint8Array(await new Response(cs.readable).arrayBuffer()));
    } catch (e) {}
    return '0.' + b64url(bytes);
  };
  const STEP = 5;
  // One class's power, cadence and heart rate, one reading per STEP seconds of pedaling time, and the FTP used.
  // Each reading is the average of that STEP's one-second readings. (Peloton's own every_n=5 graph is not an average:
  // on one 45-minute ride it read 258 W against Peloton's 246 W, 696 kJ against 663 kJ, Dec 7. Version 6 fixes this.)
  const powerOf = async (w, ride, meFtp) => {
    const [g, d] = await Promise.all([api('/api/workout/' + w.id + '/performance_graph?every_n=1'),
      api('/api/workout/' + w.id).catch(() => ({}))]);
    const secs = g.seconds_since_pedaling_start || [], n = secs.length ? Math.floor((secs[secs.length - 1] - 1) / STEP) + 1 : 0;
    const series = slug => {   // second t (1, 2, 3…) goes in reading floor((t - 1) / STEP)
      const m = (g.metrics || []).find(x => x.slug === slug), v = (m && m.values) || [];
      if (!v.length) return [];
      const sum = new Array(n).fill(0), cnt = new Array(n).fill(0);
      secs.forEach((t, i) => { const k = Math.floor((t - 1) / STEP); if (k >= 0 && k < n && v[i] != null) { sum[k] += v[i]; cnt[k]++; } });
      return sum.map((x, k) => cnt[k] ? Math.round(x / cnt[k]) : 0);
    };
    const ftp = (d.ftp_info && d.ftp_info.ftp) || meFtp || 0;
    return { w: w.id, c: ride.id, t: ride.title || '', m: Math.round((ride.duration || 0) / 60), at: w.start_time, ftp: Math.round(ftp), s: STEP,
      p: series('output'), h: series('heart_rate'), r: series('cadence') };
  };

  (async () => {
    try {
      say('Reading your Peloton account…');
      const me = await api('/api/me');
      const KEY = 'rpzSyncedTo:' + me.id;
      let saved = 0;
      try { saved = Number(localStorage.getItem(KEY)) || 0; } catch (e) {}
      const full = /rpzfull/.test(location.hash) || !saved;
      const cutoff = full ? 0 : saved - 7 * 86400;
      const at = (limit, page) => '/api/user/' + me.id + '/workouts?joins=peloton.ride,peloton.ride.instructor&limit=' + limit +
        '&sort_by=-created&page=' + page;
      // A page Peloton can't return (it answers 500 every time, seen around one rider's 2,100th workout) is read again
      // in pieces of 10, then 1, and only the workouts Peloton still can't return are skipped and counted.
      let skipped = 0;
      const rescue = async (offset, size) => {
        const step = size > 10 ? 10 : 1;
        let out = [];
        for (let i = 0; i < size; i += step) {
          try { out = out.concat((await api(at(step, (offset + i) / step), true)).data || []); }
          catch (e) {
            if (!/answered 5/.test(e.message)) throw e;
            if (step > 1) out = out.concat(await rescue(offset + i, step));
            else if (++skipped > 20) throw e;   // not one broken ride: Peloton is down
          }
        }
        return out;
      };
      const page = async q => {
        try { return await api(at(100, q)); }
        catch (e) {
          if (!/answered 5/.test(e.message)) throw e;
          say('Peloton has trouble with some of your rides around number ' + (q * 100 + 1) + '. Reading around them…');
          return { data: await rescue(q * 100, 100) };
        }
      };
      doing = 'your newest rides';
      const first = await page(0);
      const pages = Math.min(first.page_count || 1, 200)   // up to 20,000 workouts;
      let all = first.data || [];
      const older = r => { const d = r.data || []; return !d.length || d[d.length - 1].start_time < cutoff; };
      if (full) {
        for (let p = 1; p < pages; p += 4) {   // the whole history, four pages at a time
          say('Reading all your rides… ' + Math.min(p * 100, first.total || 0) + ' of ' + (first.total || '?'));
          doing = 'your rides (pages ' + (p + 1) + ' to ' + Math.min(p + 4, pages) + ' of ' + pages + ')';
          const batch = [];
          for (let q = p; q < Math.min(p + 4, pages); q++) batch.push(page(q));
          (await Promise.all(batch)).forEach(r => { all = all.concat(r.data || []); });
        }
      } else {
        for (let p = 1, last = first; p < pages && !older(last); p++) {   // newest first, until past the cutoff
          say('Reading your newest rides… page ' + (p + 1));
          doing = 'your newest rides (page ' + (p + 1) + ')';
          last = await page(p);
          all = all.concat(last.data || []);
        }
        all = all.filter(w => w.start_time >= cutoff);
      }
      const rows = [['Workout Timestamp', 'Instructor Name', 'Length (minutes)', 'Fitness Discipline', 'Title', 'Class Timestamp']];
      all.forEach(w => {
        const ride = w.ride || (w.peloton && w.peloton.ride) || {};
        if (w.fitness_discipline !== 'cycling' || !ride.original_air_time || !ride.duration || !w.start_time) return;
        rows.push([stamp(w.start_time), (ride.instructor && ride.instructor.name) || '', Math.round(ride.duration / 60), 'Cycling',
          ride.title || '', stamp(ride.original_air_time)]);
      });
      if (rows.length === 1 && full) throw new Error('No cycling classes found in your Peloton workouts.');
      const newest = all.reduce((m, w) => w.fitness_discipline === 'cycling' ? Math.max(m, w.start_time || 0) : m, 0);
      const csv = rows.map(r => r.map(cell).join(',')).join(JSON.parse('"\\n"'));   // a line break made at run time: the minifier would put a real one here, and bookmarks drop those
      const data = await pack(csv);   // compressed: about a sixth the size

      // Saved power, when the rider has turned it on (see the top of this file).
      const SENT = 'rpzPowerSent6:' + me.id;   // new name in version 6: resends your newest 5 once, replacing their old readings
      let powerOn = false, known = false, fresh = false, sent = [];
      try {
        const c = new AbortController(); setTimeout(() => c.abort(), 5000);
        // The Peloton user id finds my account even after a Peloton rename (the username is for accounts not synced yet).
        const ans = await (await fetch(POWER_ON + encodeURIComponent(me.username || '') +
          (/^[0-9a-f]{32}$/.test(me.id || '') ? '&pid=' + me.id : ''), { signal: c.signal })).json();
        powerOn = ans.on === true; fresh = ans.fresh === true;
        known = true;
      } catch (e) {}   // can't tell: don't read power this time
      try {
        if ((known && !powerOn) || fresh) localStorage.removeItem(SENT);   // off, or nothing saved: start over
        sent = JSON.parse(localStorage.getItem(SENT) || '[]');
      } catch (e) {}
      let pw = '';
      if (powerOn) {
        const seen = new Set(), picks = [];
        (first.data || []).concat(all).forEach(w => {
          const ride = w.ride || (w.peloton && w.peloton.ride) || {};
          if (seen.has(w.id) || picks.length >= 5) return;
          seen.add(w.id);
          if (w.fitness_discipline !== 'cycling' || w.status !== 'COMPLETE' || !/^[0-9a-f]{32}$/.test(ride.id || '') || !(w.total_work > 0)) return;
          picks.push({ w: w, id: ride.id, ride: ride });
        });
        const todo = picks.filter(p => sent.indexOf(p.w.id) < 0);
        const got = [];
        for (let i = 0; i < todo.length; i++) {
          say('Saving the power from your newest rides… ' + (i + 1) + ' of ' + todo.length);
          try { got.push(await powerOf(todo[i].w, todo[i].ride, me.cycling_ftp || me.cycling_workout_ftp)); } catch (e) {}
        }
        pw = got.length ? await pack(JSON.stringify(got)) : '-';
        try { localStorage.setItem(SENT, JSON.stringify(got.map(g => g.w).concat(sent).slice(0, 20))); } catch (e) {}
      }
      say((full ? 'Found ' + (rows.length - 1) + ' cycling classes.' : (rows.length - 1) + ' recent cycling classes.') +
        (skipped ? ' (Skipped ' + skipped + ' workout' + (skipped === 1 ? '' : 's') + ' Peloton couldn\'t read.)' : '') + ' Opening RPZ Challenges…');
      try { if (newest > saved) localStorage.setItem(KEY, String(newest)); } catch (e) {}
      // The max heart rate Peloton uses for your heart-rate zones: yours if you set one, else its estimate from your
      // birthday. The app shades the zones on your graphs with it (kept on that device only).
      const mhr = Math.round(Number(me.customized_max_heart_rate) || Number(me.default_max_heart_rate) || 0);
      // Your Peloton user id (from /api/me, the account signed in here): the app verifies your name with it, and
      // knows it's still you after you rename your Peloton account.
      const pid = /^[0-9a-f]{32}$/.test(me.id || '') ? me.id : '';
      open(APP + '#pz=' + data + '&f=' + (full ? 1 : 0) + '&from=' + cutoff + '&u=' + encodeURIComponent(me.username || '') +
        (pid ? '&pid=' + pid : '') + (pw ? '&pw=' + pw : '') + (mhr >= 120 && mhr <= 230 ? '&mhr=' + mhr : '') + '&v=' + VERSION);
    } catch (e) {
      fail(e.name === 'AbortError' ? 'Peloton didn\'t answer in time. Try again.' : e.message);
    }
  })();
})();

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
// No percent signs anywhere in this file: Safari decodes them in a javascript: bookmark.
(() => {
  const APP = 'https://spinzalot.github.io/redditpz/';
  const box = document.createElement('div');
  box.style.cssText = 'position:fixed;z-index:2147483647;top:12px;left:12px;right:12px;margin:0 auto;max-width:440px;padding:14px 16px;' +
    'background:#fff;color:#111;font:15px/1.45 -apple-system,system-ui,sans-serif;border:2px solid #0d9488;border-radius:12px;' +
    'box-shadow:0 6px 24px rgba(0,0,0,.3);white-space:pre-wrap';
  box.onclick = () => box.remove();
  document.body.appendChild(box);
  const say = t => { box.textContent = 'RPZ: ' + t; };
  if (!/(^|\.)onepeloton\.com$/.test(location.hostname)) {
    say('Open members.onepeloton.com, sign in, then tap this bookmark there. (Tap to close.)');
    return;
  }
  // Peloton signs its API calls with a token kept in this page's storage; use it only for calls to Peloton.
  let token = '';
  const look = v => { try { const j = JSON.parse(v); const b = j && (j.body || j);
    return (b && (b.access_token || (b.token && b.token.access_token))) || ''; } catch (e) { return ''; } };
  [localStorage, sessionStorage].forEach(st => { for (let i = 0; i < st.length && !token; i++) token = look(st.getItem(st.key(i))); });
  const api = p => {
    const c = new AbortController(); setTimeout(() => c.abort(), 15000);
    return fetch('https://api.onepeloton.com' + p, { credentials: 'include', headers: token ? { Authorization: 'Bearer ' + token } : {}, signal: c.signal })
      .then(r => { if (!r.ok) throw new Error(r.status === 401 ? 'Peloton says you are signed out. Sign in on this page and try again.' : 'Peloton answered ' + r.status); return r.json(); });
  };
  const two = n => String(n).padStart(2, '0');
  // "2026-12-01 18:30 (+00:00)": the app and its server read this like the file's own timestamps.
  const stamp = s => { const d = new Date(s * 1000); return d.getUTCFullYear() + '-' + two(d.getUTCMonth() + 1) + '-' + two(d.getUTCDate()) + ' ' +
    two(d.getUTCHours()) + ':' + two(d.getUTCMinutes()) + ' (+00:00)'; };
  const cell = v => '"' + String(v == null ? '' : v).replace(/"/g, '""') + '"';
  const b64url = bytes => { let s = ''; for (let i = 0; i < bytes.length; i += 32768) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 32768));
    return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, ''); };

  (async () => {
    try {
      say('Reading your Peloton account…');
      const me = await api('/api/me');
      const base = '/api/user/' + me.id + '/workouts?joins=peloton.ride,peloton.ride.instructor&limit=100&sort_by=-created&page=';
      const first = await api(base + 0);
      const pages = Math.min(first.page_count || 1, 60);
      let all = first.data || [];
      for (let p = 1; p < pages; p += 4) {   // four pages at a time
        say('Reading your rides… ' + Math.min(p * 100, first.total || 0) + ' of ' + (first.total || '?'));
        const batch = [];
        for (let q = p; q < Math.min(p + 4, pages); q++) batch.push(api(base + q));
        (await Promise.all(batch)).forEach(r => { all = all.concat(r.data || []); });
      }
      const rows = [['Workout Timestamp', 'Instructor Name', 'Length (minutes)', 'Fitness Discipline', 'Title', 'Class Timestamp']];
      all.forEach(w => {
        const ride = w.ride || (w.peloton && w.peloton.ride) || {};
        if (w.fitness_discipline !== 'cycling' || !ride.original_air_time || !ride.duration || !w.start_time) return;
        rows.push([stamp(w.start_time), (ride.instructor && ride.instructor.name) || '', Math.round(ride.duration / 60), 'Cycling',
          ride.title || '', stamp(ride.original_air_time)]);
      });
      if (rows.length === 1) throw new Error('No cycling classes found in your Peloton workouts.');
      const csv = rows.map(r => r.map(cell).join(',')).join(JSON.parse('"\\n"'));   // a line break made at run time: the minifier would put a real one here, and bookmarks drop those
      let data = '0.' + b64url(new TextEncoder().encode(csv));
      if (window.CompressionStream) {   // about a sixth the size
        const z = new Uint8Array(await new Response(new Blob([csv]).stream().pipeThrough(new CompressionStream('deflate-raw'))).arrayBuffer());
        data = '1.' + b64url(z);
      }
      say('Found ' + (rows.length - 1) + ' cycling classes. Opening RPZ Challenges…');
      location.href = APP + '#pz=' + data + '&u=' + encodeURIComponent(me.username || '');
    } catch (e) {
      say((e.name === 'AbortError' ? 'Peloton didn\'t answer in time. Try again.' : e.message) + ' (Tap to close.)');
    }
  })();
})();

/* Link between the copter on the TV (host) and phone remotes when the page is hosted off claude.ai.
   Same design and relays as the knob sketcher and Rubens Tube: BroadcastChannel for windows in the
   same browser plus the relay WebSocket, messages de-duplicated by id, a second relay tried when the
   first does not answer, reconnect with backoff up to 15 seconds. ?relay=wss://host/ws overrides the
   relay address and is remembered. */
(function () {
  const DEFAULT_RELAY = 'wss://marktheartist-rubens-tube-relay.hf.space/ws';
  const FALLBACK_RELAY = 'wss://marktheartist-boxsmith-relay.hf.space/ws';
  const KEY = 'orbit-relay';
  const relayOverride = () => {
    const q = new URLSearchParams(location.search).get('relay');
    if (q) { try { localStorage.setItem(KEY, q); } catch (e) {} return q; }
    try { return localStorage.getItem(KEY) || ''; } catch (e) { return ''; }
  };

  function Link(room, role, onMessage, onStatus) {
    const seen = [], me = Math.random().toString(36).slice(2);
    let bc = null, ws = null, closed = false, retry = 0, timer = null, state = 'connecting', n = 0, lookedElsewhere = false;
    const ov = relayOverride(), urls = ov ? [ov] : [DEFAULT_RELAY, FALLBACK_RELAY];
    let ui = 0;
    try { const last = localStorage.getItem(KEY + '-last'); if (urls.includes(last)) ui = urls.indexOf(last); } catch (e) {}
    const status = s => { state = s; if (onStatus) onStatus(s); };
    const deliver = m => {
      if (!m || m.from === role || m.src === me) return;
      if (m.mid) { if (seen.includes(m.mid)) return; seen.push(m.mid); if (seen.length > 500) seen.shift(); }
      onMessage(m);
    };
    try { bc = new BroadcastChannel('orbit-remote-' + room); bc.onmessage = e => deliver(e.data); } catch (e) {}
    function open() {
      if (closed) return;
      clearTimeout(timer);
      let sock, joined = false, switching = false;
      try { sock = new WebSocket(urls[ui]); } catch (e) { status('offline'); return; }
      ws = sock;
      sock.onopen = () => { retry = 0; sock.send(JSON.stringify({ t: 'join', room, role })); };
      sock.onmessage = e => {
        let m; try { m = JSON.parse(e.data); } catch (err) { return; }
        if (m.t === 'joined') {
          joined = true; lookedElsewhere = false;
          try { localStorage.setItem(KEY + '-last', urls[ui]); } catch (err) {}
          status('relay'); if (role === 'host') onMessage({ t: 'peers', remotes: m.remotes || 0 }); return;
        }
        if (m.t === 'nohost') {
          if (urls.length > 1 && !lookedElsewhere) { lookedElsewhere = true; switching = true; ui = (ui + 1) % urls.length; return; }
          status('nohost'); return;
        }
        if (m.t === 'error' && m.code) return;
        if (m.t === 'error') { status('error:' + m.msg); closed = role === 'host'; return; }
        if (m.t === 'hostgone' || m.t === 'hostback' || m.t === 'peers') { onMessage(m); return; }
        deliver(m);
      };
      sock.onclose = () => {
        if (ws === sock) ws = null;
        if (closed) return;
        if (switching) { timer = setTimeout(open, 200); return; }
        if (!joined) ui = (ui + 1) % urls.length;
        if (state !== 'nohost') status('offline');
        timer = setTimeout(open, Math.min(15000, 1500 * 2 ** retry++));
      };
      sock.onerror = () => {};
    }
    open();
    const reconnectNow = () => { if (closed || (ws && ws.readyState <= 1)) return; retry = 0; open(); };
    const onVisible = () => { if (document.visibilityState === 'visible') reconnectNow(); };
    document.addEventListener('visibilitychange', onVisible); addEventListener('online', reconnectNow); addEventListener('pageshow', reconnectNow);
    return {
      send(obj) {
        const m = Object.assign({}, obj, { mid: me + '.' + (n++), src: me, from: role });
        if (bc) bc.postMessage(m);
        if (ws && ws.readyState === 1 && state === 'relay') ws.send(JSON.stringify(m));
      },
      close() {
        closed = true; clearTimeout(timer);
        document.removeEventListener('visibilitychange', onVisible); removeEventListener('online', reconnectNow); removeEventListener('pageshow', reconnectNow);
        if (bc) bc.close(); if (ws) ws.close();
      },
      get connected() { return state === 'relay' && !!ws && ws.readyState === 1; },
      get relay() { return state; }
    };
  }
  window.OCLink = Link;
})();

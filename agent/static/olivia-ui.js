/* SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
 * Olivia UI — 新界面运行时接线层
 * 保留原 app.js 的配对闸门 / 401 重试 / SSE 解析语义，渲染到七屏新 DOM。
 */
(function () {
  'use strict';

  var $ = function (id) { return document.getElementById(id); };
  var esc = function (s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  };
  var uiLang = 'zh';   // 界面语言（applyI18n 时更新），动态日期按它格式化
  var nowTime = function () {
    var d = new Date();
    return String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0');
  };
  var todayStr = function () {
    var d = new Date();
    return (d.getMonth() + 1) + ' / ' + String(d.getDate()).padStart(2, '0');
  };

  /* ==================================================================
     0. 配对闸门：保留原 app.js 的 fetch monkey-patch（局域网模式必需）
     ================================================================== */
  var TOKEN_KEY = 'olivia.token';
  var _rawFetch = window.fetch.bind(window);

  function showPairHint(msg) {
    console.warn('[olivia] ' + msg);
    var tip = $('composerTip');
    if (tip) tip.textContent = msg;
  }

  /* 轻提示条：用于不在输入区的场景（导出、分享等），2.6s 自动消失 */
  function toast(msg) {
    var t = document.getElementById('oliviaToast');
    if (!t) {
      t = document.createElement('div');
      t.id = 'oliviaToast';
      t.className = 'toast';
      document.body.appendChild(t);
    }
    t.textContent = msg;
    t.classList.add('on');
    clearTimeout(toast._t);
    toast._t = setTimeout(function () { t.classList.remove('on'); }, 2600);
  }

  /* 输入区附图缩略图预览 */
  function renderImgPreview() {
    var box = $('imgPreview');
    if (!box) return;
    if (!state.pendingImages.length) { box.hidden = true; box.innerHTML = ''; return; }
    box.hidden = false;
    box.innerHTML = state.pendingImages.map(function (src, i) {
      return '<div class="img-thumb"><img src="' + src + '" alt="附图 ' + (i + 1) + '">' +
        '<button class="img-x" data-i="' + i + '" aria-label="移除附图">×</button></div>';
    }).join('');
    Array.prototype.forEach.call(box.querySelectorAll('.img-x'), function (btn) {
      btn.onclick = function () {
        state.pendingImages.splice(Number(btn.getAttribute('data-i')), 1);
        renderImgPreview();
      };
    });
  }

  async function pairOnce() {
    if (window.__oliviaPairing) return window.__oliviaPairing;
    window.__oliviaPairing = (async function () {
      var code = window.prompt('这台 Olivia 需要配对。请在电脑端控制台找到配对码，填在这里：');
      if (!code) return false;
      try {
        var r = await _rawFetch('/api/pair', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ code: code })
        });
        if (!r.ok) { showPairHint('配对码不对，再试一次'); return false; }
        var j = await r.json();
        if (j && j.token) {
          try { localStorage.setItem(TOKEN_KEY, j.token); } catch (e) { /* 隐私模式：退化为会话内持有 */ }
        }
        showPairHint('配对成功');
        return true;
      } catch (e) { showPairHint('连不上本机服务'); return false; }
    })();
    try { return await window.__oliviaPairing; } finally { window.__oliviaPairing = null; }
  }

  /* 访客身份：随机 id 存 localStorage，随每个请求发送。
     服务端按它把不同访客的数据分到各自的数据目录（每位访客独立一份记忆/档案）。
     这是匿名 id，不含任何个人信息；换浏览器/清站点数据 = 换一个新访客。 */
  var VISITOR_KEY = 'olivia.visitorId';
  function visitorId() {
    try {
      var v = localStorage.getItem(VISITOR_KEY);
      if (v) return v;
      var a = new Uint8Array(12);
      if (window.crypto && window.crypto.getRandomValues) window.crypto.getRandomValues(a);
      else for (var i = 0; i < a.length; i++) a[i] = Math.floor(Math.random() * 256);
      v = 'v' + Array.prototype.map.call(a, function (x) {
        return ('0' + x.toString(16)).slice(-2);
      }).join('');
      localStorage.setItem(VISITOR_KEY, v);
      return v;
    } catch (e) { return ''; }
  }

  window.fetch = async function (url, opts) {
    opts = opts || {};
    var token = null;
    try { token = localStorage.getItem(TOKEN_KEY); } catch (e) { /* 隐私模式：无 token 直连 */ }
    var vid = visitorId();
    if (token || vid) {
      var h = new Headers(opts.headers || {});
      if (token) h.set('X-Olivia-Token', token);
      if (vid) h.set('X-Olivia-Visitor', vid);
      opts = Object.assign({}, opts, { headers: h });
    }
    var r = await _rawFetch(url, opts);
    if (r.status === 401 && !String(url).includes('/api/pair')) {
      var ok = await pairOnce();
      if (ok) {
        var h2 = new Headers(opts.headers || {});
        var t2 = null;
        try { t2 = localStorage.getItem(TOKEN_KEY); } catch (e) { /* ignore */ }
        if (t2) h2.set('X-Olivia-Token', t2);
        return _rawFetch(url, Object.assign({}, opts, { headers: h2 }));
      }
    }
    return r;
  };

  async function api(path, opts) {
    var r = await fetch(path, opts);
    var ct = r.headers.get('content-type') || '';
    if (ct.includes('json')) {
      var j = await r.json();
      if (!r.ok && j && j.error) throw new Error(j.error);
      return j;
    }
    if (!r.ok) throw new Error('HTTP ' + r.status);
    return r;
  }
  var postJSON = function (path, body) {
    return api(path, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body || {})
    });
  };

  /* ==================================================================
     1. 全局状态
     ================================================================== */
  var state = {
    config: null,
    spreads: [],           // 从 /api/config 动态取
    currentSpread: null,
    draft: [],             // 抽牌页已选的牌（DECK 索引）
    lastCards: null,       // 最后一次抽到的牌（解读页用）
    history: [],
    sessionId: 'default',
    streaming: false,
    aborter: null,
    safetyKind: null,
    readActive: 0,
    configError: false,   // /api/config 失败过：loading 态据此给重试
    pendingImages: [],    // 待发送的附图 dataURL（最多 3 张）
    careRouteTimer: null  // 关怀页 4.2s 自动跳转定时器（切屏时取消）
  };
  var DECK = [];           // 78 张牌的目录（name + image）
  var CARDS = {};          // name -> {img, meaning}

  /* 使用 spreads.py 的真实坐标（含空行空列与横置标记 cell[2]===90）。
     此前这里会折叠空行空列，把「二选一」的真实 5×4 压成 3×4，
     导致牌位间距失真、与后端 LAYOUTS 不一致。 */
  function foldEmpty(l) {
    return l;
  }
  function layoutFor(spreadName) {
    var s = state.spreads.filter(function (x) { return x.name === spreadName; })[0];
    return s ? foldEmpty(s.layout) : { cols: 3, rows: 2, cells: [[1, 1], [2, 1], [3, 1]] };
  }

  /* ==================================================================
     2. 屏幕导航（hash 路由）
     ================================================================== */
  var SCREENS = ['home', 'draw', 'reading', 'spreads', 'care', 'archive', 'settings'];
  function showScreen(name, silent) {
    /* 关怀页 4.2s 自动跳转的定时器：用户手动切屏就取消，不劫持导航 */
    if (state.careRouteTimer) { clearTimeout(state.careRouteTimer); state.careRouteTimer = null; }
    if (SCREENS.indexOf(name) < 0) name = 'home';
    SCREENS.forEach(function (s) {
      var el = document.querySelector('.screen[data-screen="' + s + '"]');
      if (el) el.hidden = (s !== name);
    });
    document.querySelectorAll('.nav-item').forEach(function (a) {
      a.classList.toggle('is-active', a.getAttribute('data-screen') === name);
    });
    document.querySelectorAll('.m-bar [data-screen]').forEach(function (a) {
      a.classList.toggle('on', a.getAttribute('data-screen') === name);
    });
    // 对话屏占满中栏（无右栏）；其余屏各自的内嵌右栏已在 section 里
    if (name === 'draw') refreshDraw();
    if (name === 'reading') refreshReading();
    if (name === 'spreads') refreshSpreads();
    if (name === 'care') refreshCare();
    if (name === 'archive') refreshArchive();
    if (name === 'settings') refreshSettings();
    if (!silent) {
      var h = '#/' + name;
      if (location.hash !== h) history.replaceState(null, '', h);
    }
    window.scrollTo(0, 0);
  }
  function routeFromHash() {
    var m = (location.hash || '').match(/^#\/([a-z]+)/);
    showScreen(m ? m[1] : 'home', true);
  }
  window.addEventListener('hashchange', routeFromHash);

  /* ==================================================================
     3. 侧栏收起（宽屏）
     ================================================================== */
  function initToggles() {
    var body = document.body;
    var railToggle = $('railToggle');
    var railReopen = $('railReopen');
    if (railToggle) railToggle.onclick = function () { body.classList.add('rail-collapsed'); };
    if (railReopen) railReopen.onclick = function () { body.classList.remove('rail-collapsed'); };

    function bindAside(toggleId) {
      var btn = $(toggleId);
      if (btn) btn.onclick = function () { body.classList.add('aside-collapsed'); };
    }
    ['asideToggle', 'readAsideToggle', 'libAsideToggle',
      'careAsideToggle', 'archAsideToggle', 'setAsideToggle'].forEach(bindAside);
    var asideReopen = $('asideReopen');
    if (asideReopen) asideReopen.onclick = function () { body.classList.remove('aside-collapsed'); };
  }

  /* ==================================================================
     4. 窄屏底部标签栏 + 常驻今日一牌
     ================================================================== */
  var TABS = [
    ['home', '对话', 'i-chat'], ['draw', '抽牌', 'i-spark'],
    ['reading', '解读', 'i-brain'], ['spreads', '牌阵库', 'i-layers'],
    ['care', '关怀', 'i-heart'], ['archive', '档案', 'i-archive'],
    ['settings', '设置', 'i-sliders']
  ];
  function initMobile() {
    if (window.innerWidth > 720) return;
    if ($('mBar')) return;
    var bar = document.createElement('nav');
    bar.className = 'm-bar';
    bar.id = 'mBar';
    var today = document.createElement('button');
    today.className = 'm-today';
    today.innerHTML = '<img src="/cards/major-17.jpeg" alt="星星" style="transform:rotate(180deg)">' +
      '<span>今日牌</span>';
    today.setAttribute('aria-label', '今日一牌');
    today.onclick = toggleTodayPop;
    bar.appendChild(today);
    TABS.forEach(function (t) {
      var a = document.createElement('a');
      a.href = '#/' + t[0];
      a.setAttribute('data-screen', t[0]);
      a.innerHTML = '<svg><use href="#' + t[2] + '"></use></svg><span>' + t[1] + '</span>';
      bar.appendChild(a);
    });
    document.body.appendChild(bar);

    var pop = document.createElement('div');
    pop.className = 'm-today-pop';
    pop.id = 'mTodayPop';
    pop.hidden = true;
    pop.innerHTML =
      '<div class="top">' +
        '<img id="mTodayImg" src="/cards/major-17.jpeg" alt="星星">' +
        '<div><div class="nm" id="mTodayName">星星 · 逆位</div><div class="kw" id="mTodayKw">希望 / 疗愈</div>' +
        '<div class="dt">' + todayStr() + '</div></div>' +
      '</div>' +
      '<p id="mTodayText">不是看不见未来，是今天太累了。把期待降到「今天比昨天好一点」就够了。</p>';
    document.body.appendChild(pop);
  }
  function toggleTodayPop() {
    var pop = $('mTodayPop');
    if (pop) pop.hidden = !pop.hidden;
  }

  // 今日一牌：当天只取一次并缓存在浏览器，退出重进稳定同一张（不闪、不重抽）。
  // 服务端按北京时间落库；浏览器再按本地日期 + 访客 id 缓存一层，
  // 即使切页面/重进也不会重复请求重绘。
  function _dailyKey() {
    var d = new Date();
    var day = d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') +
      '-' + String(d.getDate()).padStart(2, '0');
    return 'olivia.daily.' + (visitorId() || 'owner') + '.' + day;
  }
  async function refreshDaily() {
    try {
      var key = _dailyKey(), d = null;
      try { d = JSON.parse(localStorage.getItem(key) || 'null'); } catch (e) {}
      if (!d || !d.name) {
        d = await api('/api/daily');
        try { localStorage.setItem(key, JSON.stringify(d)); } catch (e) {}
      }
      var name = d.name || '星星';
      var ori = d.orientation || '正位';
      var img = d.image || 'cards/major-17.jpeg';
      if (img.charAt(0) !== '/') img = '/' + img;  // card_image 返回 "cards/xxx.jpeg"
      var kw = (d.meaning || '').split(/[。·、,，]/)[0].slice(0, 12) || '今日一张牌';
      var txt = d.meaning || ('今天这张牌：' + name + '（' + ori + '）。');
      var rev = ori === '逆位';
      var rc = $('railTodayCard'); if (rc) rc.classList.toggle('is-rev', rev);
      $('railTodayName').textContent = name + ' · ' + ori;
      $('railTodayImg').src = img;
      $('railTodayImg').alt = name;
      $('railTodayKw').textContent = kw;
      $('railTodayText').textContent = txt;
      var mImg = $('mTodayImg'); if (mImg) mImg.src = img;
      var mBtn = document.querySelector('.m-today'); if (mBtn) mBtn.classList.toggle('rev', rev);
      var mPopImg = document.querySelector('.m-today-pop .top img'); if (mPopImg) mPopImg.style.transform = rev ? 'rotate(180deg)' : '';
      var mName = $('mTodayName'); if (mName) mName.textContent = name + ' · ' + ori;
      var mKw = $('mTodayKw'); if (mKw) mKw.textContent = kw + ' · ' + (d.date || '');
      var mTxt = $('mTodayText'); if (mTxt) mTxt.textContent = txt;
    } catch (e) { /* 保持静态默认 */ }
  }
  document.addEventListener('click', function (e) {
    var pop = $('mTodayPop');
    if (!pop || pop.hidden) return;
    var btn = document.querySelector('.m-today');
    if (pop.contains(e.target) || (btn && btn.contains(e.target))) return;
    pop.hidden = true;
  });

  /* ==================================================================
     5. 载入配置与牌库
     ================================================================== */
  async function loadConfig() {
    try {
      var j = await api('/api/config');
      state.config = j;
      state.spreads = j.spreads || [];
      if (!$('svVersion').textContent || $('svVersion').textContent === '1.3.0') {
        $('svVersion').textContent = j.version || '1.3.0';
      }
      $('svSpreads').textContent = state.spreads.length + ' 种';
      var model = (j.config && j.config.model) || '未配置';
      $('railModel').textContent = model;
      $('modelName').textContent = model;
      $('modelState').textContent = j.config && j.config.api_key ? '已连接' : '未配置';
      var proto = $('protocol');
      if (proto && j.config && j.config.protocol) proto.value = j.config.protocol;
      if (j.demo) {
        var db = $('demoBanner'); if (db) db.hidden = false;
      }
      state.configError = false;
      applyI18n((j.config && j.config.language) || 'zh');
      return j;
    } catch (e) {
      console.warn('[olivia] config failed', e);
      /* 记下来：牌阵库/抽牌页的 loading 态据此显示「重试」而不是永远转圈 */
      state.configError = true;
      showPairHint('连不上本机服务，检查是否已启动');
      return null;
    }
  }

  async function loadDeck() {
    // 用 /api/cards 的真实牌目录；失败时从抽牌返回的 image 兜底
    try {
      var j = await api('/api/cards');
      var arr = j.cards || j.items || [];
      if (Array.isArray(arr) && arr.length) {
        DECK = arr.map(function (c) {
          return { name: c.name, image: c.image || c.img || '' };
        }).filter(function (c) { return c.name; });
      }
    } catch (e) { /* 兜底：抽牌返回里带 image */ }
  }

  /* ==================================================================
     6. 对话：SSE 真实串接
     ================================================================== */
  function addTurn(role, html, opts) {
    var wrap = document.createElement('div');
    wrap.className = 'turn' + (role === 'user' ? ' me' : '');
    var body = document.createElement('div');
    body.className = 'body';
    var hdr = document.createElement('div');
    hdr.className = 'hdr';
    if (role === 'user') {
      hdr.innerHTML = '<span class="nm">你</span><span class="tm">' + nowTime() + '</span>';
    } else {
      hdr.innerHTML = '<span class="av">O</span><span class="nm">Olivia</span><span class="tm">' + nowTime() + '</span>';
    }
    var p = document.createElement('div');
    p.className = 'bub';
    p.innerHTML = html || '';
    body.appendChild(hdr);
    body.appendChild(p);
    wrap.appendChild(body);
    $('chat').appendChild(wrap);
    var convo = $('convo');
    if (convo) convo.scrollTop = convo.scrollHeight;
    return { wrap: wrap, bub: p };
  }

  function addNote(target, cls, text) {
    var d = document.createElement('div');
    d.className = cls;
    d.textContent = text;
    if (target) target.appendChild(d);
    return d;
  }

  var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var sleep = function (ms) { return new Promise(function (r) { setTimeout(r, ms); }); };

  async function sendChat(textOverride) {
    if (state.streaming) return;
    var isOverride = typeof textOverride === 'string';
    var input = $('input');
    var text = (isOverride ? textOverride : input.value).trim();
    if (!text) return;
    if (!isOverride) input.value = '';
    var greeting = $('greeting');
    if (greeting) greeting.hidden = true;

    addTurn('user', esc(text));
    state.history.push({ role: 'user', content: text });
    if (state.history.length === 1) rememberSession(text);

    var a = addTurn('assistant', '');
    var bub = a.bub;
    bub.classList.add('typewriting');
    bub.textContent = '';
    state.streaming = true;
    $('sendBtn').disabled = true;
    var stopBtn = $('stopBtn'); if (stopBtn) stopBtn.hidden = false;
    var aborter = new AbortController();
    state.aborter = aborter;
    var stopped = false;
    var full = '', safetyKind = null, emotionAsk = false, usageInfo = null;
    var spreadChoices = null;
    var drawEvents = [];      // meditate/cards/pick 延后演出
    var drawMode = false;

    var textNode = document.createTextNode('');
    bub.appendChild(textNode);
    var pending = '';
    var typing = false;
    var hadError = false;
    function enqueue(s) {
      if (!s) return;
      full += s; pending += s;
      if (!typing) { typing = true; typeLoop(); }
    }
    async function typeLoop() {
      await sleep(reduceMotion ? 30 : 120);
      while (pending.length) {
        if (stopped) { textNode.nodeValue = full; pending = ''; break; }
        var batch = pending.slice(0, 1);
        pending = pending.slice(1);
        textNode.nodeValue = (textNode.nodeValue || '') + batch;
        var convo = $('convo'); if (convo) convo.scrollTop = convo.scrollHeight;
        var d = reduceMotion ? 5 : (batch.match(/[。！？!?]/) ? 280 : batch.match(/[，、；：,;:…—]/) ? 130 : 34);
        await sleep(d);
      }
      typing = false;
      bub.classList.remove('typewriting');
    }
    async function drain() { while (typing || pending.length) await sleep(30); }

    try {
      var r = await fetch('/api/chat', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: text, history: state.history.slice(0, -1),
          images: state.pendingImages.slice(0, 3),
          session_id: state.sessionId, pick: true
        }),
        signal: aborter.signal
      });
      var reader = r.body.getReader(), dec = new TextDecoder(), buf = '';
      while (true) {
        var rd = await reader.read();
        if (rd.done) break;
        buf += dec.decode(rd.value, { stream: true });
        var i;
        while ((i = buf.indexOf('\n\n')) >= 0) {
          var block = buf.slice(0, i); buf = buf.slice(i + 2);
          var line = block.split('\n').find(function (l) { return l.indexOf('data:') === 0; });
          if (!line) continue;
          var obj; try { obj = JSON.parse(line.slice(5).trim()); } catch (e) { continue; }
          if (obj.meditate || obj.pick) drawMode = true;
          if (drawMode) { drawEvents.push(obj); continue; }
          // 普通/解读轮：即时呈现
          if (obj.meta && obj.meta.length) addNote(bub.parentNode, 'meta-line', '参考了资料：' + obj.meta.join('、'));
          if (obj.safety) { safetyKind = obj.safety; addNote(bub.parentNode, 'safety-line', '🛡 安全闸门已启动 · Olivia 暂停了占卜'); }
          if (obj.offline) { var oc = $('offlineChip'); if (oc) oc.hidden = false; }
          if (obj.fallback) addNote(bub.parentNode, 'safety-line', '⚠ ' + obj.fallback);
          if (obj.tool) addNote(bub.parentNode, 'tool-badge', '⚙ ' + obj.tool);
          if (obj.cards) { state.lastCards = obj.cards; renderCardsInline(bub.parentNode, obj.cards); }
          if (obj.spread_choices) spreadChoices = obj.spread_choices;
          if (obj.usage || obj.budget) usageInfo = obj.usage || obj.budget;
          if (obj.emotion_ask) emotionAsk = true;
          if (obj.error) { hadError = true; full += '\n[错误] ' + obj.error; textNode.nodeValue = full; }
          if (obj.token) enqueue(obj.token);
        }
      }
    } catch (e) {
      if (e && e.name === 'AbortError') stopped = true;
      else { hadError = true; full += '\n[错误] ' + e.message; textNode.nodeValue = full; }
    }

    if (stopBtn) stopBtn.hidden = true;
    state.aborter = null;
    if (drawEvents.length) await playDrawEvents(drawEvents, bub);
    await drain();
    bub.classList.remove('typewriting');

    if (spreadChoices) renderSpreadChoices(bub, spreadChoices);
    if (!full && !stopped) bub.textContent = '（没有收到回复，检查设置里的连接。）';
    if (emotionAsk && !safetyKind && !stopped) renderEmotionAsk(bub.parentNode);

    if (full) {
      var acts = document.createElement('div');
      acts.className = 'msg-acts';
      var sp = document.createElement('button'); sp.textContent = '朗读';
      sp.onclick = function () { speakText(full); };
      acts.appendChild(sp);
      bub.parentNode.appendChild(acts);
    }
    if (safetyKind) renderCareRoute(bub.parentNode);

    /* 出错轮不进历史：错误提示只是界面反馈，不是她的回复 */
    if (!hadError && !safetyKind) state.history.push({ role: 'assistant', content: full });
    else if (safetyKind) state.history.push({ role: 'assistant', content: '（安全闸门回复）', safety: safetyKind });
    if (state.history.length > 40) state.history = state.history.slice(-40);
    state.pendingImages = [];
    renderImgPreview();
    state.streaming = false;
    $('sendBtn').disabled = false;
  }

  async function playDrawEvents(events, bub) {
    for (var i = 0; i < events.length; i++) {
      var o = events[i];
      if (o.meditate) await typeTextInto(bub, o.meditate);
      if (o.cards) { state.lastCards = o.cards; renderCardsInline(bub.parentNode, o.cards); }
      if (o.pick) {
        // 手选舞台：打开 dialog，选完得到 cards
        var res = await openPickStage(o.pick);
        if (res && res.cards) {
          state.lastCards = res.cards;
          renderCardsInline(bub.parentNode, res.cards);
          if (res.ask) await typeTextInto(bub, res.ask);
        }
      }
      if (o.token) await typeTextInto(bub, o.token);
    }
  }
  async function typeTextInto(bub, s) {
    var node = document.createTextNode('');
    bub.appendChild(node);
    for (var i = 0; i < s.length; i++) {
      node.nodeValue += s[i];
      var convo = $('convo'); if (convo) convo.scrollTop = convo.scrollHeight;
      await sleep(reduceMotion ? 2 : 24);
    }
  }

  function renderCardsInline(parent, data) {
    var wrap = document.createElement('div');
    wrap.className = 'draw-wrap';
    var items = (data && data.items) || [];
    var strip = document.createElement('div');
    strip.style.cssText = 'display:flex;flex-wrap:wrap;gap:8px;margin-top:10px';
    items.forEach(function (it) {
      var c = document.createElement('div');
      c.style.cssText = 'width:52px;cursor:pointer';
      var rev = it.orientation === '逆位';
      c.innerHTML = cardImg(cardSrc(it.image), it.name, 'style="width:100%;border-radius:3px;' +
        (rev ? 'transform:rotate(180deg)' : '') + '"') +
        '<span style="display:block;font-size:11px;line-height:1.3;color:#9A94A8;margin-top:3px">' + esc(it.position) + '</span>';
      c.onclick = function () { showLightbox(it); };
      strip.appendChild(c);
    });
    wrap.appendChild(strip);
    var link = document.createElement('button');
    link.className = 'stage-link';
    link.textContent = '⛶ 全屏看牌阵';
    link.onclick = function () { openFullStage(data); };
    wrap.appendChild(link);
    parent.insertBefore(wrap, parent.firstChild);
  }

  function cardSrc(image) {
    if (!image) return '/cards/major-17.jpeg';
    if (/^cards\//.test(image)) return '/' + image;
    if (/^https?:\/\//.test(image) || image.charAt(0) === '/') return image;
    return '/cards/' + image;
  }

  // P7：牌面图懒加载 + 异步解码，避免卡片网格一次性拉多张全尺寸图拖慢首屏。
  function cardImg(src, alt, extra) {
    return '<img loading="lazy" decoding="async" src="' + src + '" alt="' + esc(alt) + '"' +
           (extra ? (' ' + extra) : '') + '>';
  }

  function renderSpreadChoices(bub, choices) {
    if (!choices || !choices.length) return;
    var box = document.createElement('div');
    box.className = 'suggest';
    box.innerHTML = '<div class="suggest-h">这些牌阵可以看</div>';
    choices.forEach(function (c) {
      var name = typeof c === 'string' ? c : (c.name || c.label || c.text || '');
      var a = document.createElement('button');
      a.className = 'spread-pick';
      a.style.cssText = 'width:100%;text-align:left;cursor:pointer';
      a.innerHTML = '<span class="nm">' + esc(name) + '</span><span class="go">→</span>';
      a.onclick = function () { sendChat('用' + name + '牌阵抽牌'); };
      box.appendChild(a);
    });
    bub.parentNode.appendChild(box);
  }

  function renderEmotionAsk(parent) {
    var box = document.createElement('div');
    box.className = 'emotion-ask';
    box.innerHTML = '<span style="font-size:12px;color:#918B9F;width:100%">现在的心情怎么样？说出来才存进档案。</span>';
    ['安心些', '还是乱', '有点难过', '说不清'].forEach(function (m) {
      var b = document.createElement('button');
      b.textContent = m;
      b.onclick = async function () {
        box.innerHTML = '已记下：' + esc(m);
        try { await postJSON('/api/archive', { op: 'answer_emotion', emotion: m }); } catch (e) {}
      };
      box.appendChild(b);
    });
    parent.appendChild(box);
  }

  function renderCareRoute(parent) {
    var go = document.createElement('div');
    go.className = 'care-route';
    go.innerHTML = '<span>正在打开关怀页——那里有可以立刻拨的号码。</span>';
    var stay = document.createElement('button'); stay.textContent = '先留在这里';
    var now = document.createElement('button'); now.className = 'primary'; now.textContent = '现在就去';
    now.onclick = function () { showScreen('care'); };
    /* 4.2s 后自动跳转；用户中途切屏则取消，不劫持导航 */
    var timer = setTimeout(function () { showScreen('care'); }, 4200);
    state.careRouteTimer = timer;
    stay.onclick = function () { clearTimeout(timer); go.innerHTML = '好，留在这里。关怀页随时在左侧。'; };
    go.appendChild(stay); go.appendChild(now);
    parent.appendChild(go);
  }

  function speakText(text) {
    if (!('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    var u = new SpeechSynthesisUtterance(text);
    u.lang = 'zh-CN'; u.rate = 1;
    window.speechSynthesis.speak(u);
  }

  /* ==================================================================
     7. 抽牌页：真实坐标摆放 + 本地集牌 + /api/pick + /api/random-draw
     ================================================================== */
  var deckItems = [];        // 牌叠里可选的牌（来自 /api/pick payload 或本地目录）

  function initDraw() {
    $('spreadSelect').innerHTML = buildSpreadOptions();
    $('spreadSelect').onchange = function () {
      state.currentSpread = this.value;
      state.draft = [];
      refreshDraw();
    };
    $('randomBtn').onclick = doRandomDraw;
    $('resetBtn').onclick = function () { state.draft = []; refreshDraw(); };
    var input = $('input');
    if (input) input.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendChat(); }
    });
    var send = $('sendBtn'); if (send) send.onclick = function () { sendChat(); };
    var stop = $('stopBtn'); if (stop) stop.onclick = function () { if (state.aborter) state.aborter.abort(); };
    var newChat = $('newChatBtn'); if (newChat) newChat.onclick = newSession;
    var speak = $('speakBtn'); if (speak) speak.onclick = function () {
      var all = Array.prototype.map.call(document.querySelectorAll('#chat .bub'), function (b) { return b.textContent; }).join('\n');
      speakText(all);
    };
  }

  function buildSpreadOptions() {
    var groups = {};
    state.spreads.forEach(function (s) { (groups[s.category] = groups[s.category] || []).push(s); });
    var html = '';
    Object.keys(groups).forEach(function (cat) {
      html += '<optgroup label="' + esc(cat) + '">';
      groups[cat].forEach(function (s) {
        html += '<option value="' + esc(s.name) + '">' + esc(s.name) + '（' + s.count + ' 张）</option>';
      });
      html += '</optgroup>';
    });
    return html;
  }

  function defaultSpread() {
    if (state.currentSpread && state.spreads.some(function (s) { return s.name === state.currentSpread; })) return state.currentSpread;
    var two = state.spreads.filter(function (s) { return s.name === '二选一'; })[0];
    return two ? '二选一' : (state.spreads[0] && state.spreads[0].name) || '三张';
  }

  function refreshDraw() {
    var name = defaultSpread();
    state.currentSpread = name;
    var spread = state.spreads.filter(function (s) { return s.name === name; })[0];
    var L = layoutFor(name);
    $('spreadSelect').value = name;
    var count = spread ? spread.count : L.cells.length;
    $('cntAll').textContent = count;
    $('cntDone').textContent = Math.min(state.draft.length, count);
    $('pfSpread').textContent = name;
    $('pfGrid').textContent = L.cols + ' × ' + L.rows;
    $('ppMiniGrid').textContent = L.cols + ' × ' + L.rows;
    $('ppH').textContent = count + ' 张 · ' + name;

    // 牌位表
    var list = $('ppList');
    list.innerHTML = '';
    var positions = spread ? spread.positions : L.cells.map(function (_, i) { return '位置 ' + (i + 1); });
    positions.forEach(function (p, i) {
      var row = document.createElement('div');
      row.className = 'prow' + (i < state.draft.length ? ' is-done' : (i === state.draft.length ? ' is-next' : ''));
      row.innerHTML = '<span class="pn">' + (i + 1) + '</span><span class="pt"><b>' + esc(p) + '</b></span>';
      list.appendChild(row);
    });

    // 牌桌坐标
    renderBoard(L, positions);
    // 牌叠
    renderDeckArc();
    // 右栏缩略
    drawMini(L);
  }

  function renderBoard(L, positions) {
    var board = $('board');
    var wrap = $('boardWrap');
    board.innerHTML = '';
    var RATIO = 711 / 420;
    var gxr = (L.gap ? L.gap[1] : 14) / 96;
    var gyr = (L.gap ? L.gap[0] : 14) / 96;
    var availW = Math.max(wrap.clientWidth - 44, 200);
    var availH = Math.max(wrap.clientHeight - 36, 200);
    var cwW = availW / (L.cols + (L.cols - 1) * gxr);
    var cwH = availH / ((L.rows + (L.rows - 1) * gyr) * RATIO);
    var cw = Math.min(cwW, cwH, 118);
    cw = Math.max(cw, 48);
    var ch = cw * RATIO;
    var gx = Math.round(cw * gxr * 100) / 100;
    var gy = Math.round(cw * gyr * 100) / 100;
    board.style.width = Math.round(cw * L.cols + gx * (L.cols - 1)) + 'px';
    board.style.height = Math.round(ch * L.rows + gy * (L.rows - 1)) + 'px';

    L.cells.forEach(function (cell, i) {
      var s = document.createElement('div');
      s.className = 'slot2';
      if (cell[2] === 90) s.classList.add('rot');
      s.style.width = cw + 'px'; s.style.height = ch + 'px';
      s.style.left = Math.round((cell[0] - 1) * (cw + gx)) + 'px';
      s.style.top = Math.round((cell[1] - 1) * (ch + gy)) + 'px';
      s.dataset.i = i;
      var idx = state.draft[i];
      if (idx != null && deckItems[idx]) {
        var it = deckItems[idx];
        // .slot2.rot .frame 已由 CSS 转 90°（横置牌位）；img 只叠加正逆位 180°，
        // 避免两者叠加成 180° 让正位横牌看起来像逆位。
        var imgRot = it.orientation === '逆位' ? 180 : 0;
        var imgTf = 'width:100%;height:100%;object-fit:cover;' +
          (imgRot ? ('transform:rotate(' + imgRot + 'deg)') : '') +
          (cell[2] === 90 ? ' scale(1.42)' : '');
        s.innerHTML = '<div class="frame"><span class="num">' + (i + 1) + '</span>' +
          (it.orientation === '逆位' ? '<span class="revtag">逆位</span>' : '') +
          cardImg(cardSrc(it.image), it.name, 'style="' + imgTf + '"') +
          '</div>';
      } else {
        s.innerHTML = '<div class="frame is-empty"><span class="num">' + (i + 1) + '</span>' +
          '<span class="ph">' + esc(positions[i] || '') + '</span></div>';
      }
      board.appendChild(s);
    });
  }

  async function ensureDeck() {
    if (deckItems.length) return;
    // 用三张牌阵向 /api/pick 要一批牌面目录（只取 image，不落位）
    try {
      var j = await postJSON('/api/random-draw', { spread: '凯尔特十字', question: '' });
      var items = (j.cards && j.cards.items) || [];
      // 生成一叠：用真实扫描图，正反各一张
      var seen = {};
      items.forEach(function (it) { seen[it.image] = it; });
      Object.keys(seen).forEach(function (img) {
        deckItems.push({ name: seen[img].name, image: img, orientation: '正位' });
        deckItems.push({ name: seen[img].name, image: img, orientation: '逆位' });
      });
      // 补到至少 23 张
      var cards = (state.config && state.config.docs) ? [] : [];
      while (deckItems.length < 23) {
        deckItems.push({ name: '星星', image: 'cards/major-17.jpeg', orientation: deckItems.length % 2 ? '正位' : '逆位' });
      }
    } catch (e) {
      for (var i = 0; i < 23; i++) deckItems.push({ name: '星星', image: 'cards/major-17.jpeg', orientation: i % 2 ? '正位' : '逆位' });
    }
  }

  function renderDeckArc() {
    var arc = $('deckArc');
    if (!arc) return;
    var spread = state.spreads.filter(function (s) { return s.name === defaultSpread(); })[0];
    var need = spread ? spread.count : 6;
    var remain = Math.max(need - state.draft.length, 0);
    var n = Math.min(Math.max(remain + 6, 9), 17);
    var R = window.innerWidth <= 720 ? 196 : 260;
    var span = 70;
    arc.innerHTML = '';
    for (var i = 0; i < n; i++) {
      var d = document.createElement('button');
      d.className = 'dc';
      d.style.setProperty('--tx', ((i - (n - 1) / 2) * span / n * 3).toFixed(1) + 'px');
      d.style.setProperty('--ty', (Math.abs(i - (n - 1) / 2) * 3).toFixed(1) + 'px');
      d.style.setProperty('--rot', ((i - (n - 1) / 2) * 3).toFixed(1) + 'deg');
      d.setAttribute('aria-label', '选第 ' + (i + 1) + ' 张牌');
      d.innerHTML = '<div class="card-back"></div>';
      (function (idx) {
        d.onclick = function () {
          if (state.draft.length >= need) return;
          state.draft.push(idx % deckItems.length);
          refreshDraw();
        };
      })(i);
      arc.appendChild(d);
    }
    var note = $('leftNote');
    if (note) note.textContent = remain ? '还差 ' + remain + ' 张 · 从牌叠里挑' : '牌已摆满，可以问了';
  }

  function drawMini(L) {
    var canvas = $('ppCanvas');
    if (!canvas) return;
    var W = canvas.clientWidth || 238;
    var GAP = 4;
    var cw = Math.min((W - GAP * (L.cols - 1)) / L.cols, 22);
    var ch = cw * 1.62;
    canvas.style.height = Math.round(ch * L.rows + GAP * (L.rows - 1)) + 'px';
    canvas.innerHTML = '';
    L.cells.forEach(function (cell, i) {
      var d = document.createElement('div');
      d.className = 'pp-cell' + (i < state.draft.length ? ' filled' : (i === state.draft.length ? ' next' : ''));
      if (cell[2] === 90) d.classList.add('rot');
      d.style.width = cw + 'px'; d.style.height = ch + 'px';
      d.style.left = Math.round((cell[0] - 1) * (cw + GAP)) + 'px';
      d.style.top = Math.round((cell[1] - 1) * (ch + GAP)) + 'px';
      canvas.appendChild(d);
    });
  }

  async function doRandomDraw() {
    var name = defaultSpread();
    var spread = state.spreads.filter(function (s) { return s.name === name; })[0];
    var btn = $('randomBtn');
    if (btn) { btn.disabled = true; btn.textContent = '抽牌中…'; }
    try {
      var j = await postJSON('/api/random-draw', { spread: name, question: '' });
      if (j.cards) {
        state.lastCards = j.cards;
        state.draft = [];
        // 把抽到的牌直接铺到牌位：建立 index
        deckItems = j.cards.items.map(function (it) {
          return { name: it.name, image: it.image, orientation: it.orientation };
        });
        state.draft = j.cards.items.map(function (_, i) { return i; });
        refreshDraw();
        // 留在抽牌页展示刚抽出的牌，引导去解读或在对话里追问
        var note = $('leftNote');
        if (note) note.innerHTML = '牌已抽出 · <a class="stage-link" href="#/reading">看解读 →</a> 或回对话里问你想问的';
      }
    } catch (e) {
      var note = $('leftNote'); if (note) note.textContent = '抽牌失败：' + e.message;
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = '一键真随机'; }
    }
  }

  /* ==================================================================
     8. 手选舞台（dialog）：从 /api/chat 的 pick 事件
     ================================================================== */
  function openPickStage(pick) {
    return new Promise(function (resolve) {
      var dlg = $('stageDialog');
      var L = foldEmpty(pick.layout || { cols: 5, rows: 4, cells: [[1, 1]] });
      var positions = (pick.positions || []).map(function (p) { return p.name || p; });
      $('stageTitle').textContent = pick.spread || '选牌';
      $('stageSub').textContent = '从牌叠里挑 ' + (pick.count || L.cells.length) + ' 张';
      var grid = $('stageGrid');
      grid.innerHTML = '';
      var chosen = [];
      var need = pick.count || L.cells.length;
      var settled = false;
      renderSlotGrid(grid, L, positions, chosen);
      var deck = $('stageDeck');
      deck.innerHTML = '';
      for (var i = 0; i < 18; i++) {
        var b = document.createElement('button');
        b.className = 'stage-deck-card';
        b.textContent = '✦';
        (function (idx) {
          b.onclick = function () {
            if (chosen.length >= need) return;
            chosen.push({ name: '第' + (idx + 1) + '张', image: 'cards/major-17.jpeg', orientation: '正位' });
            b.classList.add('picked');
            renderSlotGrid(grid, L, positions, chosen);
            if (chosen.length === need) {
              // 调 /api/pick 完成落位
              postJSON('/api/pick', { spread: pick.spread, picks: chosen.map(function (_, k) { return k; }) })
                .then(function (j) { finish(j.cards); })
                .catch(function () { finish(null); });
            }
          };
        })(i);
        deck.appendChild(b);
      }
      $('stageRandom').onclick = function () {
        postJSON('/api/random-draw', { spread: pick.spread, question: '' })
          .then(function (j) { finish(j.cards); })
          .catch(function () { finish(null); });
      };
      /* settled 去重：Esc 关闭、stageRandom、stageClose、抽满落位四条路径只 resolve 一次 */
      function finish(cards) {
        if (settled) return;
        settled = true;
        try { dlg.close(); } catch (e) {}
        resolve(cards ? { cards: cards, ask: cards.question ? '好的，牌已经抽出来了——你有什么问题吗？' : '' } : null);
      }
      openPickStage._last = finish;
      $('stageClose').onclick = function () { finish(null); };
      $('stageShuffle').onclick = function () { chosen = []; renderSlotGrid(grid, L, positions, chosen); deck.querySelectorAll('.picked').forEach(function (b) { b.classList.remove('picked'); }); };
      try { dlg.showModal(); } catch (e) { dlg.setAttribute('open', ''); }
    });
  }

  function renderSlotGrid(grid, L, positions, chosen) {
    grid.innerHTML = '';
    L.cells.forEach(function (cell, i) {
      var s = document.createElement('div');
      s.className = 'slot';
      if (cell[2] === 90) s.classList.add('rot');
      s.style.gridColumn = cell[0];
      s.style.gridRow = cell[1];
      var c = chosen[i];
      s.innerHTML = '<span class="sn">' + (i + 1) + '</span>' + (c ? cardImg(cardSrc(c.image), '') : '<span class="ph">' + esc(positions[i] || '') + '</span>');
      grid.appendChild(s);
    });
    grid.style.gridTemplateColumns = 'repeat(' + L.cols + ', 1fr)';
    grid.style.gridTemplateRows = 'repeat(' + L.rows + ', 1fr)';
  }

  function openFullStage(data) {
    var dlg = $('stageDialog');
    $('stageTitle').textContent = data.spread || '这副牌';
    $('stageSub').textContent = data.spread_desc || '';
    var L = foldEmpty(data.layout || { cols: 3, rows: 2, cells: [[1, 1], [2, 1], [3, 1]] });
    var grid = $('stageGrid');
    grid.innerHTML = '';
    (data.items || []).forEach(function (it, i) {
      var cell = L.cells[i] || [i + 1, 1];
      var s = document.createElement('div');
      s.className = 'slot';
      if (cell[2] === 90) s.classList.add('rot');
      if (it.orientation === '逆位') s.classList.add('rev');
      s.style.gridColumn = cell[0]; s.style.gridRow = cell[1];
      s.innerHTML = cardImg(cardSrc(it.image), it.name) +
        '<span class="sn">' + (i + 1) + '</span>';
      s.onclick = function () {
        $('smPos').textContent = it.position;
        $('smName').textContent = it.name + ' · ' + it.orientation;
        $('smMeta').textContent = it.position_meaning || '';
        $('smText').textContent = '';
        $('stageMeaning').hidden = false;
      };
      grid.appendChild(s);
    });
    grid.style.gridTemplateColumns = 'repeat(' + L.cols + ', 1fr)';
    grid.style.gridTemplateRows = 'repeat(' + L.rows + ', 1fr)';
    $('stageDeck').innerHTML = '';
    $('stageRandom').onclick = function () { doRandomDraw(); try { dlg.close(); } catch (e) {} };
    $('stageClose').onclick = function () { try { dlg.close(); } catch (e) {} };
    $('smClose').onclick = function () { $('stageMeaning').hidden = true; };
    try { dlg.showModal(); } catch (e) { dlg.setAttribute('open', ''); }
  }

  function closeLightbox() {
    var lb = $('lightbox');
    lb.hidden = true;
    try { $('lbImg').src = ''; } catch (e) {}
  }

  function showLightbox(it) {
    var lb = $('lightbox');
    $('lbImg').src = cardSrc(it.image);
    $('lbImg').style.transform = it.orientation === '逆位' ? 'rotate(180deg)' : '';
    $('lbName').textContent = it.name + ' · ' + it.orientation;
    $('lbPos').textContent = it.position || '';
    lb.hidden = false;
    /* 点背景或关闭按钮都能关，键盘 Esc 由 initOverlays 统一处理 */
    lb.onclick = function (e) {
      if (e.target === lb || e.target.id === 'lbClose') closeLightbox();
    };
  }

  /* ==================================================================
     9. 解读页
     ================================================================== */
  function refreshReading() {
    var data = state.lastCards;
    if (!data || !data.items || !data.items.length) {
      $('readInner').innerHTML = '<div class="rh"><h2>还没有解读</h2></div><p style="color:#918B9F;font-size:13px">先去抽牌，再来这里看每一张牌在说什么。解读按「原本牌意 → 牌阵位置 → 你的问题 → 你的情境」四层走。</p><a class="btn btn-gold" href="#/draw">去抽牌</a>';
      $('rsbCanvas').innerHTML = '';
      $('readRows').innerHTML = '';
      return;
    }
    $('readMeta').textContent = data.spread + ' · ' + data.items.length + ' 张';
    $('readTitle').textContent = '先整副看一遍，再一张张往下读';

    // 顶部横条
    var strip = $('readStrip');
    strip.innerHTML = '';
    data.items.forEach(function (it, i) {
      var d = document.createElement('div');
      d.className = 'mini' + (i === state.readActive ? ' on' : '');
      d.innerHTML = '<div class="tcard' + (it.orientation === '逆位' ? ' is-rev' : '') + '"><img src="' + cardSrc(it.image) + '" alt="' + esc(it.name) + '"></div>' +
        '<span class="rt">' + esc(it.name) + (it.orientation === '逆位' ? ' <i>逆位</i>' : '') + '</span>';
      (function (k) { d.onclick = function () { setReadActive(k); }; })(i);
      strip.appendChild(d);
    });

    // 右栏缩略牌阵（真实坐标 + 真实牌面）
    var L = foldEmpty(data.layout || { cols: 3, rows: 2, cells: [[1, 1], [2, 1], [3, 1]] });
    $('rsbGrid').textContent = L.cols + ' × ' + L.rows;
    var canvas = $('rsbCanvas');
    canvas.innerHTML = '';
    var GAP = 5, W = canvas.clientWidth || 250;
    var cw = Math.min((W - GAP * (L.cols - 1)) / L.cols, 42);
    var ch = cw * 1.65;
    canvas.style.height = Math.round(ch * L.rows + GAP * (L.rows - 1)) + 'px';
    L.cells.forEach(function (cell, i) {
      var it = data.items[i];
      var d = document.createElement('div');
      d.className = 'rsb-cell' + (i === state.readActive ? ' on' : '') + (it && it.orientation === '逆位' ? ' rev' : '') + (cell[2] === 90 ? ' rot' : '');
      d.style.width = cw + 'px'; d.style.height = ch + 'px';
      d.style.left = Math.round((cell[0] - 1) * (cw + GAP)) + 'px';
      d.style.top = Math.round((cell[1] - 1) * (ch + GAP)) + 'px';
      if (it) d.innerHTML = '<img src="' + cardSrc(it.image) + '" alt="' + esc(it.name) + '">';
      (function (k) { d.onclick = function () { setReadActive(k); }; })(i);
      canvas.appendChild(d);
    });

    // 位置在问什么
    var rows = $('readRows');
    rows.innerHTML = '';
    data.items.forEach(function (it, i) {
      var r = document.createElement('div');
      r.className = 'rrow' + (i === state.readActive ? ' on' : '');
      r.innerHTML = '<span class="rnum">' + (i + 1) + '</span><span class="rn">' + esc(it.position) + '</span><span class="rp">' + esc(it.name) + ' · ' + esc(it.orientation) + '</span>';
      (function (k) { r.onmouseenter = function () { setReadActive(k); }; r.onclick = function () { setReadActive(k); }; })(i);
      rows.appendChild(r);
    });
    renderReadingLayers();
  }

  function setReadActive(i) {
    state.readActive = i;
    document.querySelectorAll('#readStrip .mini').forEach(function (n, k) { n.classList.toggle('on', k === i); });
    document.querySelectorAll('#rsbCanvas .rsb-cell').forEach(function (n, k) { n.classList.toggle('on', k === i); });
    document.querySelectorAll('#readRows .rrow').forEach(function (n, k) { n.classList.toggle('on', k === i); });
    renderReadingLayers();
  }

  function renderReadingLayers() {
    var data = state.lastCards;
    if (!data || !data.items) return;
    var it = data.items[state.readActive] || data.items[0];
    var layers = $('readLayers');
    layers.innerHTML =
      '<div class="layer"><span class="ln">01 · 原本牌意</span><p>' + esc(meaningFor(it)) + '</p></div>' +
      '<div class="layer"><span class="ln">02 · 牌阵位置</span><p>这里是「' + esc(it.position) + '」——' + esc(it.position_meaning || '这一位置在问什么。') + '</p></div>' +
      '<div class="layer"><span class="ln">03 · 你的问题</span><p>' + esc(data.question || '你还没有说出具体的问题。') + '</p></div>' +
      '<div class="layer"><span class="ln">04 · 你的情境</span><p>结合这 ' + data.items.length + ' 张牌一起看：它们讲的是此刻的处境和你可以怎么走，不是已经写好的结局。</p></div>';
    $('readPull').innerHTML = '<b>一句话带走</b><p>' + esc(pullFor(it)) + '</p>';
    $('readNext').innerHTML = '<span>下一步</span><p>回到对话，把你想问的说出来；她会照着这副牌为你展开。</p><a class="btn btn-gold" href="#/home">回到对话</a>';
  }

  function meaningFor(it) {
    var base = (it.name || '') + ' · ' + (it.orientation || '');
    // 真实牌义优先取运行时知识库；这里给几句常见牌的本地兜底
    var map = {
      '星星·逆位': '希望与疗愈仍在，只是今天太累了，暂时提不起劲。把期待降到「今天比昨天好一点」就够了。',
      '皇后·正位': '丰盛、滋养与创造。照顾好自己的同时，也在孕育新的可能。',
      '圣杯七·逆位': '雾在散，也可能还在自欺，或者因为选项太多而无法动身。先认出哪一个是真的。',
      '权杖九·正位': '坚韧与戒备，已经走到最后一关。守住边界，别在终点前松手。'
    };
    return map[(it.name || '') + '·' + (it.orientation || '')] || (base + '：结合牌位，看它在这里提醒你什么。');
  }
  function pullFor(it) {
    var m = meaningFor(it);
    return m.length > 46 ? m.slice(0, 46) + '…' : m;
  }

  /* ==================================================================
     10. 牌阵库
     ================================================================== */
  var libSelected = null;
  function refreshSpreads() {
    var cats = $('cats');
    var groups = $('groups');
    if (!state.spreads.length) {
      groups.innerHTML = state.configError
        ? '<p style="color:#918B9F">牌阵库读取失败。</p><button class="btn btn-gold" id="spreadRetry">重试</button>'
        : '<p style="color:#918B9F">牌阵库载入中…</p>';
      if (state.configError) {
        var rb = $('spreadRetry');
        if (rb) rb.onclick = function () { loadConfig().then(refreshSpreads); };
      }
      return;
    }
    var byCat = {};
    state.spreads.forEach(function (s) { (byCat[s.category] = byCat[s.category] || []).push(s); });
    cats.innerHTML = '';
    Object.keys(byCat).forEach(function (cat, i) {
      var b = document.createElement('button');
      b.className = 'cat';
      b.innerHTML = '<b>' + esc(cat) + '</b><span>' + byCat[cat].length + '</span>';
      b.onclick = function () {
        var g = $('g-' + i); if (g) $('libMain').scrollTo({ top: g.offsetTop - 16, behavior: 'smooth' });
      };
      cats.appendChild(b);
    });
    groups.innerHTML = '';
    Object.keys(byCat).forEach(function (cat, i) {
      var sec = document.createElement('section');
      sec.className = 'group';
      sec.id = 'g-' + i;
      sec.innerHTML = '<div class="group-h"><h2>' + esc(cat) + '</h2><span>' + byCat[cat].length + '</span><i></i></div><div class="cards"></div>';
      var cardBox = sec.querySelector('.cards');
      byCat[cat].forEach(function (s) { cardBox.appendChild(buildSpreadCard(s)); });
      groups.appendChild(sec);
    });
    selectSpread(libSelected || '二选一');
  }

  function buildSpreadCard(s) {
    var c = document.createElement('button');
    c.className = 'scard';
    c.dataset.name = s.name;
    // DOM 必须与 ui-screens.css 的 .scard 约定一致：第一个孩子是 .mini 坐标缩略图，
    // 第二个孩子是 .body>.top>.nm/.ct + .d；高亮类是 .is-on（见 selectSpread）。
    c.innerHTML = miniGridHtml(foldEmpty(s.layout)) +
      '<span class="body"><span class="top"><span class="nm">' + esc(s.name) +
      '</span><span class="ct">' + s.count + ' 张</span></span><span class="d">' + esc(s.desc || '') + '</span></span>';
    c.onclick = function () { selectSpread(s.name); };
    return c;
  }
  /* 真实坐标缩略图：1:1 对齐原型 spreads.html 的 mini()，
     外层必须是 .sp-mini（CSS .sp-mini .cell{position:absolute} 靠它生效），否则坐标全堆一起。 */
  function miniGridHtml(L) {
    var W = 52, H = 64, pad = 2.5;
    var cw = Math.min(
      (W - pad * (L.cols - 1)) / L.cols,
      ((H - pad * (L.rows - 1)) / L.rows) / 1.58,
      12.5
    );
    var ch = cw * 1.58;
    var w = cw * L.cols + pad * (L.cols - 1);
    var h = ch * L.rows + pad * (L.rows - 1);
    var ox = (W - w) / 2, oy = (H - h) / 2;
    var html = '';
    L.cells.forEach(function (cell, i) {
      var rot = cell[2] === 90;
      var x = ox + (cell[0] - 1) * (cw + pad);
      var y = oy + (cell[1] - 1) * (ch + pad);
      var ww = rot ? ch : cw, hh = rot ? cw : ch;
      if (rot) { x += (cw - ch) / 2; y += (ch - cw) / 2; }
      html += '<i class="cell' + (i === 0 ? ' on' : '') + '" style="left:' + x.toFixed(1) + 'px;top:' + y.toFixed(1) + 'px;width:' + ww.toFixed(1) + 'px;height:' + hh.toFixed(1) + 'px"></i>';
    });
    return '<span class="sp-mini" style="width:' + W + 'px;height:' + H + 'px">' + html + '</span>';
  }
  function selectSpread(name) {
    libSelected = name;
    var s = state.spreads.filter(function (x) { return x.name === name; })[0];
    if (!s) return;
    document.querySelectorAll('.scard').forEach(function (c) { c.classList.toggle('is-on', c.dataset.name === name); });
    $('sideCount').textContent = s.count + ' 张';
    $('sideName').textContent = s.name;
    $('sideDesc').textContent = s.desc || '';
    $('sideMeta').textContent = s.category + ' · 本地抽牌，零 API';
    $('sidePosH').textContent = s.count + ' 个位置分别在看什么';
    var list = $('sideList');
    list.innerHTML = '';
    s.positions.forEach(function (p, i) {
      var d = document.createElement('div');
      d.className = 'pos-item';
      d.innerHTML = '<span>' + (i + 1) + '</span><b>' + esc(p) + '</b>';
      list.appendChild(d);
    });
    $('sideGo').href = '#/draw';
    $('sideGo').onclick = function () { state.currentSpread = name; };
  }

  /* ==================================================================
     11. 关怀页（真实数据）
     ================================================================== */
  async function refreshCare() {
    try {
      var j = await api('/api/schedule');
      var mem = await api('/api/memory');
      var tasks = j.tasks || [], goals = j.goals || [], outbox = j.outbox || [];
      var status = j.status || {};
      $('careTasks').textContent = tasks.length;
      $('careStreak').textContent = (mem.stats && mem.stats.draws) || 0;
      $('careGoals').textContent = goals.length;
      $('careUnread').textContent = status.unread || 0;
      var facts = mem.facts || [];
      $('factCount').textContent = facts.length + ' 条';
      var list = $('careList');
      list.innerHTML = '';
      // 定时
      list.appendChild(careItem('定时', tasks.length ? tasks.length + ' 个定时任务' : '还没有定时任务', '每日一牌与问候', 'i-sun'));
      list.appendChild(careItem('盯的事', String(j.watchers ? j.watchers.length : 0) + ' 件在盯', '到点问一句', 'i-heart'));
      list.appendChild(careItem('目标', goals.length + ' 个在推进', (goals[0] && goals[0].title) || '还没有目标', 'i-spark'));
      list.appendChild(careItem('对话', ((mem.stats && mem.stats.messages) || 0) + ' 条对话记录', '你说过的话都在这台机器', 'i-archive'));
      var fbox = $('facts');
      fbox.innerHTML = '';
      facts.forEach(function (f, i) {
        var d = document.createElement('div');
        d.className = 'fact';
        d.innerHTML = '<span class="fk">' + esc(f.kind || '记得') + '</span><span class="tx">' + esc(f.text || f.content || '') + '</span>';
        // F3/E3：记忆可见可删——用户能看到 Olivia 记了什么，并能亲手删掉。
        var del = document.createElement('button');
        del.className = 'fact-del';
        del.title = '删掉这条';
        del.textContent = '×';
        del.onclick = function () {
          api('/api/memory', { method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ op: 'delete_fact', id: f.id }) }).then(refreshCare);
        };
        d.appendChild(del);
        fbox.appendChild(d);
      });
      if (!facts.length) fbox.innerHTML = '<p style="font-size:12px;color:#9A94A8">还没有记下关于你的事。聊过之后，你亲口说的会被记在这里。</p>';
      $('careDailyCard').checked = !!status.daily_card;
      $('careWatchers').checked = !!(j.watchers && j.watchers.length);
    } catch (e) { console.warn('[olivia] care failed', e); }
  }
  function careItem(kind, title, sub, icon) {
    var d = document.createElement('div');
    d.className = 'citem';
    d.innerHTML = '<div class="ic"><svg><use href="#' + icon + '"></use></svg></div><div class="cb"><span class="kd">' + esc(kind) + '</span><b>' + esc(title) + '</b><span>' + esc(sub) + '</span></div>';
    return d;
  }

  /* ==================================================================
     12. 档案页（真实数据）
     ================================================================== */
  async function refreshArchive() {
    try {
      var j = await api('/api/archive');
      var recs = j.records || [], stats = j.stats || {};
      $('arcMeta').textContent = (stats.total || recs.length) + ' 条记录 · 保存在这台机器';
      var list = $('arcList');
      if (!recs.length) {
        list.innerHTML = '<p style="font-size:13px;color:#918B9F;line-height:1.8">还没有记录。每一次问过的话、抽过的牌，都会留在这里——她不会翻出来主动说，除非你要。</p>';
      } else {
        list.innerHTML = '';
        recs.slice(0, 60).forEach(function (r, i) {
          var d = document.createElement('div');
          d.className = 'entry';
          var q = r.user || r.question || r.text || '一次对话';
          var cards = r.cards || [];
          var names = Array.isArray(cards) ? cards.map(function (c) { return c.name || c; }).join(' · ') : '';
          d.innerHTML = '<div class="e1"><b>' + esc(String(q).slice(0, 90)) + '</b><span>' + esc(r.time || r.date || '') + '</span></div>' +
            '<div class="e2">' + esc(r.topic || r.spread || '对话') + (names ? ' · ' + esc(names) : '') + '</div>';
          if (r.note || r.answer) d.innerHTML += '<div class="note">' + esc(String(r.note || r.answer).slice(0, 120)) + '</div>';
          list.appendChild(d);
        });
      }
      $('arcStats').innerHTML =
        '<div class="stat"><span>总记录</span><b>' + (stats.total || recs.length) + '</b></div>' +
        '<div class="stat"><span>来访者</span><b>' + (stats.users || 1) + '</b></div>';
      $('arcTopics').innerHTML = '<p style="font-size:12px;color:#918B9F">按你问过的话统计，不给建议、不预测。</p>';
    } catch (e) { console.warn('[olivia] archive failed', e); }
  }

  /* ==================================================================
     13. 设置页（真实配置读写）
     ================================================================== */
  async function refreshSettings() {
    try {
      var j = state.config || await api('/api/config');
      state.config = j;
      var cfg = j.config || {};
      $('cfgBaseUrl').value = cfg.base_url || '';
      $('cfgModel').value = cfg.model || '';
      /* 服务端配置键是 "language"，不是 "lang" —— 之前存 lang 实际不生效 */
      $('langSelect').value = cfg.language || 'zh';
      $('memEnabled').checked = cfg.memory_enabled !== false;
      $('reduceMotion').checked = !!cfg.reduce_motion;
      $('svVersion').textContent = j.version || '1.3.0';
      $('svSpreads').textContent = state.spreads.length + ' 种';
      applyI18n(cfg.language || 'zh');
    } catch (e) { console.warn('[olivia] settings failed', e); }
  }
  function applyI18n(lang) {
    uiLang = lang || 'zh';
    if (window.OliviaI18n) window.OliviaI18n.apply(lang);
  }
  function initSettings() {
    $('saveCfgBtn').onclick = async function () {
      var body = {
        base_url: $('cfgBaseUrl').value.trim(),
        model: $('cfgModel').value.trim(),
        language: $('langSelect').value,
        memory_enabled: $('memEnabled').checked,
        reduce_motion: $('reduceMotion').checked
      };
      var proto = $('protocol');
      if (proto) body.protocol = proto.value;
      var key = $('cfgApiKey').value.trim();
      if (key) body.api_key = key;
      /* 接入覆盖层里的同名字段（preset/tools_enabled/temp）一并保存 */
      var preset = $('preset');
      if (preset) body.preset = preset.value;
      var tools = $('toolsEnabled');
      if (tools) body.tools_enabled = tools.checked;
      var temp = $('temp');
      if (temp && temp.value) body.temperature = parseFloat(temp.value);
      try {
        await postJSON('/api/config', body);
        $('cfgStatus').textContent = '已保存';
        await loadConfig();
      } catch (e) { $('cfgStatus').textContent = '保存失败：' + e.message; }
    };
    $('testConnBtn').onclick = async function () {
      $('cfgStatus').textContent = '测试连接中…';
      try {
        var j = await postJSON('/api/test', {
          base_url: $('cfgBaseUrl').value.trim(), model: $('cfgModel').value.trim(),
          api_key: $('cfgApiKey').value.trim()
        });
        $('cfgStatus').textContent = j.ok ? '连接正常' : ('连接失败：' + (j.error || ''));
      } catch (e) { $('cfgStatus').textContent = '连接失败：' + e.message; }
    };
    $('clearKeyBtn').onclick = async function () {
      try { await postJSON('/api/config', { api_key_clear: true }); $('cfgStatus').textContent = '密钥已清除'; }
      catch (e) { $('cfgStatus').textContent = e.message; }
    };
    $('exportBtn').onclick = function () { location.href = '/api/backup'; };
    $('importInput').onchange = async function () {
      var f = this.files[0]; if (!f) return;
      var bytes = new Uint8Array(await f.arrayBuffer());
      try { await postJSON('/api/backup', { data: Array.from(bytes) }); $('cfgStatus').textContent = '已导入'; }
      catch (e) { $('cfgStatus').textContent = '导入失败：' + e.message; }
    };
    /* 语言切换：立即生效 + 写回配置 */
    $('langSelect').onchange = async function () {
      applyI18n(this.value);
      try {
        await postJSON('/api/config', { language: this.value });
        state.config = null; /* 强制下一轮 refreshSettings 重读 */
      } catch (e) { console.warn('[olivia] language save failed', e); }
    };
    /* —— 接入覆盖层（#overlay）里的按钮转发到设置屏逻辑 —— */
    var testBtn = $('testBtn');
    if (testBtn) testBtn.onclick = function () { $('testConnBtn').click(); };
    var saveBtn = $('saveBtn');
    if (saveBtn) saveBtn.onclick = function () { $('saveCfgBtn').click(); };
    var exportAllBtn = $('exportAllBtn');
    if (exportAllBtn) exportAllBtn.onclick = function () {
      location.href = '/api/backup'; /* Content-Disposition 下载，页面不跳转 */
      closeSheet($('overlay'));
    };
    var importAllInput = $('importAllInput');
    if (importAllInput) importAllInput.onchange = async function () {
      var f = this.files[0]; if (!f) return;
      var bytes = new Uint8Array(await f.arrayBuffer());
      try { await postJSON('/api/backup', { data: Array.from(bytes) }); $('cfgStatus').textContent = '已导入'; }
      catch (e) { $('cfgStatus').textContent = '导入失败：' + e.message; }
      closeSheet($('overlay'));
    };
    var clearKeyBtn2 = $('clearKeyBtn2');
    if (clearKeyBtn2) clearKeyBtn2.onclick = function () { $('clearKeyBtn').click(); };
  }

  /* ==================================================================
     14. 覆盖层（设置/记忆/知识库/会话簿/关怀）开关
     ================================================================== */
  function openSheet(el) {
    if (!el) return;
    el.classList.add('show');
    document.body.style.overflow = 'hidden';
  }
  function closeSheet(el) {
    if (!el) return;
    el.classList.remove('show');
    document.body.style.overflow = '';
  }
  /* 会话簿：本地每次对话的首句，点一条回到那段对话 */
  function renderShelf() {
    var list = $('shelfList'); if (!list) return;
    var items = [];
    try { items = JSON.parse(localStorage.getItem('olivia.shelf') || '[]'); } catch (e) { items = []; }
    if (!items.length) { list.innerHTML = '<div class="mnote">还没有会话。说第一句话后，这里会记下它。</div>'; return; }
    list.innerHTML = '';
    items.forEach(function (it, i) {
      var row = document.createElement('div');
      row.className = 'care-row';
      row.innerHTML = esc(it.title || '新的对话') + '<span class="mnote"> · ' + esc(it.time || '') + '</span>';
      /* 点一条：清空当前对话并回到记录时的路由 */
      row.onclick = function () {
        closeSheet($('shelfOverlay'));
        newSession();
        if (it.hash) location.hash = it.hash;
      };
      list.appendChild(row);
    });
  }
  function rememberSession(title) {
    if (!title) return;
    var items = [];
    try { items = JSON.parse(localStorage.getItem('olivia.shelf') || '[]'); } catch (e) { items = []; }
    items.unshift({ title: String(title).slice(0, 24), time: nowTime(), hash: location.hash || '' });
    try { localStorage.setItem('olivia.shelf', JSON.stringify(items.slice(0, 30))); } catch (e) { /* 隐私模式：本次会话不记 */ }
  }

  /* 分享图：把最后一副牌画成 PNG（沿用旧 share 的画布思路，配色走暗金） */
  async function exportShare() {
    var data = state.lastCards;
    if (!data || !data.items || !data.items.length) { toast('还没有可分享的牌，先抽一副吧'); return; }
    var items = data.items;
    var W = 1080, H = 1350;
    var cv = document.createElement('canvas'); cv.width = W; cv.height = H;
    var g = cv.getContext('2d');
    var bg = g.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, '#191307'); bg.addColorStop(0.55, '#12101a'); bg.addColorStop(1, '#0A0910');
    g.fillStyle = bg; g.fillRect(0, 0, W, H);
    g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillStyle = '#E9DCC0'; g.font = '600 46px "Noto Serif SC", "Songti SC", serif';
    g.fillText('Olivia · 奥莉薇娅', W / 2, 92);
    g.fillStyle = '#C9A86A'; g.font = '24px "Noto Sans SC", sans-serif';
    g.fillText('你的私人塔罗咨询师', W / 2, 146);
    g.fillStyle = '#E9DCC0'; g.font = '600 40px "Noto Serif SC", serif';
    g.fillText(String(data.spread || '抽牌') + ' · ' + items.length + ' 张', W / 2, 226);
    var q = String(data.question || '').trim();
    if (q && q !== '（来访者未明确说明）') {
      g.fillStyle = '#C9A86A'; g.font = '24px "Noto Sans SC", sans-serif';
      g.fillText('问：' + (q.length > 32 ? q.slice(0, 31) + '…' : q), W / 2, 282);
    }
    var lay = data.layout || { cols: items.length, rows: 1, cells: items.map(function (_, i) { return [i + 1, 1]; }) };
    var cols = Math.max(1, lay.cols | 0), rows = Math.max(1, lay.rows | 0);
    var gridTop = 370, gridBottom = 1120;
    var cellW = Math.floor(920 / cols), cellH = Math.floor((gridBottom - gridTop) / rows);
    var imgW = Math.min(150, Math.floor(cellW * 0.72)), imgH = Math.round(imgW * 1.62);
    items.forEach(function (c, i) {
      var cell = (lay.cells && lay.cells[i]) || [i + 1, 1];
      var col = Math.max(1, Math.min(cols, Number(cell[0]) || 1));
      var row = Math.max(1, Math.min(rows, Number(cell[1]) || 1));
      var cx = W / 2 + (col - (cols + 1) / 2) * cellW;
      var cy = gridTop + (row - 0.5) * cellH;
      g.strokeStyle = 'rgba(201,168,106,.55)'; g.lineWidth = 2;
      g.strokeRect(cx - imgW / 2, cy - 6 - imgH / 2, imgW, imgH);
      g.fillStyle = '#E9DCC0'; g.font = '600 20px "Noto Sans SC", sans-serif';
      g.fillText(String(c.position || (i + 1)), cx, cy + imgH / 2 + 16);
      g.fillStyle = '#C9A86A'; g.font = '18px "Noto Sans SC", sans-serif';
      g.fillText(String(c.name || ''), cx, cy + imgH / 2 + 44);
    });
    g.strokeStyle = 'rgba(201,168,106,.30)'; g.lineWidth = 1;
    g.beginPath(); g.moveTo(120, 1170); g.lineTo(W - 120, 1170); g.stroke();
    g.fillStyle = '#C9A86A'; g.font = '18px "Noto Sans SC", sans-serif';
    g.fillText('牌意来自传统韦特体系 · 照见当下，不预言结果', W / 2, 1216);
    try {
      var a = document.createElement('a');
      a.href = cv.toDataURL('image/png');
      a.download = 'olivia-' + (data.spread || 'spread') + '-' + Date.now() + '.png';
      document.body.appendChild(a); a.click(); a.remove();
    } catch (e) { toast('导出失败：' + e.message); }
  }

  function initOverlays() {
    document.querySelectorAll('.overlay').forEach(function (ov) {
      ov.addEventListener('mousedown', function (e) { if (e.target === ov) closeSheet(ov); });
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') {
        var lb = $('lightbox');
        if (lb && !lb.hidden) { closeLightbox(); return; }
        var open = document.querySelector('.overlay.show');
        if (open) closeSheet(open);
        else {
          var dlg = $('stageDialog');
          if (dlg && dlg.open) {
            /* 手选舞台 Esc：走 finish(null) 让 sendChat 的 promise 正常 resolve，
               而不是只 close() 让调用方永远等不到结果 */
            if (typeof openPickStage._last === 'function') openPickStage._last(null);
            else { try { dlg.close(); } catch (err) {} }
          }
        }
      }
    });
    // 附图：最多 3 张，读成 dataURL 随 /api/chat 发给云端视觉（本地 OCR 仍走原路径）
    var imgInput = $('imgInput');
    if (imgInput) imgInput.onchange = function () {
      var files = Array.prototype.slice.call(this.files || []);
      var reader;
      for (var i = 0; i < files.length && state.pendingImages.length < 3; i++) {
        reader = new FileReader();
        (function (f) {
          reader.onload = function () {
            state.pendingImages.push(reader.result);
            renderImgPreview();
          };
        })(files[i]);
        reader.readAsDataURL(files[i]);
      }
      this.value = '';
    };
    // 会话簿
    var shelfBtn = $('shelfBtn');
    if (shelfBtn) shelfBtn.onclick = function () { renderShelf(); openSheet($('shelfOverlay')); };
    var shelfNew = $('shelfNewBtn');
    if (shelfNew) shelfNew.onclick = function () { closeSheet($('shelfOverlay')); newSession(); };
    var shareBtn = $('shareBtn');
    if (shareBtn) shareBtn.onclick = exportShare;
    var shareLinkBtn = $('shareLinkBtn');
    if (shareLinkBtn) shareLinkBtn.onclick = exportShareLink;
    // 用右下角快捷口：左轨 nav 里没有，挂到设置里的链接
    var careBtn = $('careSettingsBtn');
    if (careBtn) careBtn.onclick = function () { closeSheet($('overlay')); openSheet($('careOverlay')); loadCare(); };
    $('careCloseBtn').onclick = function () { closeSheet($('careOverlay')); };
    $('closeBtn').onclick = function () { closeSheet($('overlay')); };
    $('memCloseBtn').onclick = function () { closeSheet($('memOverlay')); };
    $('kbCloseBtn').onclick = function () { closeSheet($('kbOverlay')); };
    $('shelfCloseBtn').onclick = function () { closeSheet($('shelfOverlay')); };
  }

  async function loadCare() {
    $('careStatus').textContent = '读取中…';
    try {
      var j = await api('/api/schedule');
      var s = j.status || {};
      $('careMaster').checked = !!s.master;
      $('quietStart').value = s.quiet_start || '22:00';
      $('quietEnd').value = s.quiet_end || '08:00';
      $('careStatus').textContent = '任务 ' + (j.tasks || []).length + ' · 盯事 ' + (j.watchers || []).length + ' · 未读 ' + (s.unread || 0);
      var gl = $('goalList'); gl.innerHTML = '';
      (j.goals || []).forEach(function (g) {
        gl.innerHTML += '<div class="care-row" data-gid="' + esc(g.id || '') + '">' + esc(g.title || g.name || '') + '</div>';
      });
      var tl = $('taskList'); tl.innerHTML = '';
      (j.tasks || []).forEach(function (t) {
        tl.innerHTML += '<div class="care-row">' + esc(t.name || t.title || '') + ' · ' + esc(t.time || '') + '</div>';
      });
    } catch (e) { $('careStatus').textContent = '读取失败：' + e.message; }
  }

  /* ==================================================================
     15. 会话管理
     ================================================================== */
  function newSession() {
    state.sessionId = 'sess-' + Date.now();
    state.history = [];
    state.lastCards = null;
    state.draft = [];
    $('chat').innerHTML = '';
    var g = $('greeting'); if (g) g.hidden = false;
    $('homeMeta').textContent = '今晚 · 新的对话';
    showScreen('home');
  }

  /* ==================================================================
     16. 分享深链（?reading=<token> 只读快照）
     ================================================================== */
  // 与 agent/share_link.py 的 o1. 明文形式等价：
  // encode: json → UTF-8 → base64url（去 padding）；decode 反向。
  function b64urlEncodeJson(obj) {
    var json = JSON.stringify(obj);
    var b64 = btoa(unescape(encodeURIComponent(json)));
    return b64.replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  }
  function b64urlDecodeJson(token) {
    var b64 = token.replace(/-/g, '+').replace(/_/g, '/');
    while (b64.length % 4) b64 += '=';
    return JSON.parse(decodeURIComponent(escape(atob(b64))));
  }

  function exportShareLink() {
    var data = state.lastCards;
    if (!data || !data.items || !data.items.length) { toast('还没有抽牌，先抽一副再分享'); return; }
    var payload = {
      v: 1,
      spread: data.spread || '',
      question: data.question || '',
      cards: data.items.map(function (c) {
        return { name: c.name, orientation: c.orientation, position: c.position };
      }),
    };
    var url = location.origin + location.pathname + '?reading=o1.' + b64urlEncodeJson(payload);
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(url).then(function () { toast('链接已复制：只读预览，不调模型'); },
                                    function () { promptFallback(url); });
    } else { promptFallback(url); }
    function promptFallback(u) {
      try {
        var ta = document.createElement('textarea');
        ta.value = u; document.body.appendChild(ta); ta.select();
        document.execCommand('copy'); document.body.removeChild(ta);
        toast('链接已复制：只读预览，不调模型');
      } catch (e) { toast('复制失败：' + u.slice(0, 60) + '…'); }
    }
  }

  // 只读查看器：不进会话、不写 localStorage、不调 /api/chat。
  function mountShareViewer(token) {
    var payload;
    try { payload = b64urlDecodeJson(String(token).replace(/^o1\./, '')); } catch (e) { return; }
    if (!payload || payload.v !== 1 || !Array.isArray(payload.cards)) return;
    // #chat 在 home 屏内部：保留 home 屏可见（否则查看器跟着被隐藏），
    // 隐藏顶栏、输入区与侧轨，只留正文流。
    document.querySelectorAll('.screen').forEach(function (s) {
      s.hidden = s.getAttribute('data-screen') !== 'home';
    });
    var home = document.querySelector('.screen[data-screen="home"]');
    if (home) {
      var tb = home.querySelector('.topbar');
      if (tb) tb.style.display = 'none';
      var greet = $('greeting');
      if (greet) greet.style.display = 'none';
    }
    var chat = $('chat');
    chat.innerHTML = '';
    chat.classList.add('share-mode');
    var box = document.createElement('div');
    box.className = 'share-view';
    var head = document.createElement('div');
    head.className = 'share-head';
    head.innerHTML = '<div class="k">分享的一副牌 · 只读预览</div>' +
      '<div class="spread">' + esc(payload.spread || '未注明') + '</div>';
    box.appendChild(head);
    if (payload.question) {
      var q = document.createElement('div');
      q.className = 'share-q';
      q.textContent = '问：' + payload.question;
      box.appendChild(q);
    }
    var list = document.createElement('div');
    list.className = 'share-list';
    (payload.cards || []).forEach(function (c, i) {
      var row = document.createElement('div');
      row.className = 'share-card';
      row.innerHTML = '<span class="no">' + (i + 1) + '</span>' +
        '<span class="pos">' + esc(c.position || '') + '</span>' +
        '<span class="nm">' + esc(c.name || '') + '</span>' +
        '<span class="ori">' + esc(c.orientation || '') + '</span>';
      list.appendChild(row);
    });
    box.appendChild(list);
    var hint = document.createElement('div');
    hint.className = 'share-hint';
    hint.textContent = '牌意来自传统韦特体系 · 照见当下，不预言结果。这只是快照，不会写任何记忆。';
    box.appendChild(hint);
    var back = document.createElement('button');
    back.className = 'btn';
    back.textContent = '回到我的 Olivia';
    back.onclick = function () {
      var u = new URL(location.href);
      u.searchParams.delete('reading');
      history.replaceState(null, '', u.pathname + (u.hash || ''));
      restoreHome();
    };
    box.appendChild(back);
    chat.appendChild(box);
    var composer = $('composer');
    if (composer) composer.style.display = 'none';
    var rail = document.querySelector('.rail');
    if (rail) rail.style.display = 'none';
  }

  // 分享查看器退出后恢复 home 屏原状（顶栏/问候区/输入区）。
  function restoreHome() {
    var home = document.querySelector('.screen[data-screen="home"]');
    if (home) {
      var tb = home.querySelector('.topbar');
      if (tb) tb.style.display = '';
      var greet = $('greeting');
      if (greet) greet.style.display = '';
    }
    var chat = $('chat');
    if (chat) {
      chat.classList.remove('share-mode');
      var views = chat.querySelectorAll('.share-view');
      for (var i = 0; i < views.length; i++) views[i].parentNode.removeChild(views[i]);
    }
    var composer = $('composer');
    if (composer) composer.style.display = '';
    var rail = document.querySelector('.rail');
    if (rail) rail.style.display = '';
    showScreen('home');
  }

  /* ==================================================================
     17. 启动
     ================================================================== */
  async function boot() {
    // 分享深链优先：?reading=<token> 只显示快照，不进会话。
    var q = new URLSearchParams(location.search).get('reading');
    if (q) { mountShareViewer(q); return; }
    initToggles();
    initMobile();
    initDraw();
    initSettings();
    initOverlays();
    routeFromHash();

    // 日期
    $('railTodayDate').textContent = todayStr();

    await loadConfig();
    await loadDeck();
    refreshDaily();
    // 语言确定后再渲染日期（英文格式按 uiLang）
    var dm = $('daymark');
    if (dm) {
      var d2 = new Date();
      dm.textContent = uiLang === 'en'
        ? d2.toLocaleDateString('en-US', { month: 'long', day: 'numeric' })
        : (d2.getMonth() + 1) + ' 月 ' + d2.getDate() + ' 日';
    }
    /* routeFromHash 上面已经按 hash 渲染过屏，这里不再重复 showScreen */
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();

  // 供调试
  window.OliviaUI = { state: state, send: sendChat, showScreen: showScreen };
})();

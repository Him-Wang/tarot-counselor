/* 窄屏专属组件：底部标签栏 + 常驻左下角的今日一牌
   仅在 ≤720px 注入；宽屏不插入任何 DOM。 */
(function () {
  if (window.innerWidth > 720) return;

  var TABS = [
    { href: 'home.html',     icon: 'i-chat',    label: '对话',   key: 'home' },
    { href: 'draw.html',     icon: 'i-spark',   label: '抽牌',   key: 'draw' },
    { href: 'reading.html',  icon: 'i-brain',   label: '解读',   key: 'reading' },
    { href: 'spreads.html',  icon: 'i-layers',  label: '牌阵库', key: 'spreads' },
    { href: 'care.html',     icon: 'i-heart',   label: '关怀',   key: 'care' },
    { href: 'archive.html',  icon: 'i-archive', label: '档案',   key: 'archive' },
    { href: 'settings.html', icon: 'i-sliders', label: '设置',   key: 'settings' }
  ];

  var page = (location.pathname.split('/').pop() || 'home.html').replace(/\.html$/, '');
  if (!page) page = 'home';

  var bar = document.createElement('nav');
  bar.className = 'm-bar';
  bar.setAttribute('aria-label', '底部导航');
  var html = '<button class="m-today" type="button" aria-label="今日一牌" aria-expanded="false">' +
    '<img src="assets/card-star.jpg" alt="星星 逆位" class="rev">' +
    '<span>今日一牌</span></button>';
  TABS.forEach(function (t) {
    html += '<a href="' + t.href + '"' + (t.key === page ? ' class="on" aria-current="page"' : '') + '>' +
      '<svg aria-hidden="true"><use href="#' + t.icon + '"></use></svg>' +
      '<span>' + t.label + '</span></a>';
  });
  bar.innerHTML = html;
  document.body.appendChild(bar);

  var pop = document.createElement('div');
  pop.className = 'm-today-pop';
  pop.hidden = true;
  pop.innerHTML =
    '<div class="top">' +
      '<img src="assets/card-star.jpg" alt="星星 逆位">' +
      '<div><div class="dt">12 / 02 · 睡前</div>' +
      '<div class="nm">星星 · 逆位</div>' +
      '<div class="kw">希望 / 疗愈 · 十七号</div></div>' +
    '</div>' +
    '<p>不是看不见未来，是今天太累了，暂时提不起劲。把期待降到「今天比昨天好一点」就够了。</p>';
  document.body.appendChild(pop);

  var btn = bar.querySelector('.m-today');
  btn.addEventListener('click', function (e) {
    e.preventDefault();
    e.stopPropagation();
    var open = !pop.hidden;
    pop.hidden = open;
    btn.setAttribute('aria-expanded', String(!open));
  });
  document.addEventListener('click', function (e) {
    if (!pop.hidden && !pop.contains(e.target) && !btn.contains(e.target)) {
      pop.hidden = true;
      btn.setAttribute('aria-expanded', 'false');
    }
  });
})();

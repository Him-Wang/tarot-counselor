/* 星夜底 + 舞台灯罩：所有页面共用，结构直接取自仓库 design-tokens.css 的 .sky / .veil */
(function () {
  if (document.querySelector('.sky')) return;
  var sky = document.createElement('div');
  sky.className = 'sky';
  sky.setAttribute('aria-hidden', 'true');
  for (var i = 1; i <= 6; i++) {
    var s = document.createElement('i');
    s.className = 'l' + i;
    sky.appendChild(s);
  }
  var veil = document.createElement('div');
  veil.className = 'veil';
  veil.setAttribute('aria-hidden', 'true');
  document.body.insertBefore(veil, document.body.firstChild);
  document.body.insertBefore(sky, veil);
})();

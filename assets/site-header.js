/* =====================================================================
   점프애드 공통 헤더 동작 (assets/site-header.js)
   · index.html(홈)과 같은 스크롤 그림자 + 모바일 메뉴 열고 닫기를 담당합니다.
   · 헤더 마크업은 각 페이지에 동일하게 들어 있고, 이 파일은 한 번만 불러옵니다.
===================================================================== */
(function () {
  var header = document.getElementById('siteHeader');
  function onScroll() {
    if (header) header.classList.toggle('scrolled', window.scrollY > 8);
  }
  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  var btn = document.getElementById('menuBtn');
  var nav = document.getElementById('mobileNav');
  if (!btn || !nav) return;

  function close() {
    btn.setAttribute('aria-expanded', 'false');
    btn.setAttribute('aria-label', '메뉴 열기');
    nav.classList.remove('open');
  }

  btn.addEventListener('click', function () {
    if (btn.getAttribute('aria-expanded') === 'true') { close(); return; }
    btn.setAttribute('aria-expanded', 'true');
    btn.setAttribute('aria-label', '메뉴 닫기');
    nav.classList.add('open');
  });

  Array.prototype.forEach.call(nav.querySelectorAll('a'), function (a) {
    a.addEventListener('click', close);
  });
  document.addEventListener('click', function (e) {
    if (!nav.contains(e.target) && !btn.contains(e.target)) close();
  });
})();

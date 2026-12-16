/* Slice Backup landing site: mobile menu, active-section highlight, back-to-top.
   Vanilla JS, no dependencies. The page is fully usable without it. */
(function () {
  'use strict';

  var nav = document.querySelector('.nav');
  var toggle = document.querySelector('.nav-toggle');
  var links = document.getElementById('site-nav');

  /* Mobile menu */
  if (nav && toggle && links) {
    var setOpen = function (open) {
      nav.classList.toggle('open', open);
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    };
    toggle.addEventListener('click', function () {
      setOpen(!nav.classList.contains('open'));
    });
    links.addEventListener('click', function (e) {
      if (e.target.closest('a')) setOpen(false);
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && nav.classList.contains('open')) {
        setOpen(false);
        toggle.focus();
      }
    });
  }

  /* Highlight the link whose section is in view (home page nav, docs sidebar) */
  if ('IntersectionObserver' in window) {
    var groups = [
      { links: document.querySelectorAll('.nav-links a[href^="#"]') },
      { links: document.querySelectorAll('.docs-toc a[href^="#"]') }
    ];
    groups.forEach(function (group) {
      var map = {};
      var targets = [];
      group.links.forEach(function (a) {
        var el = document.getElementById(a.getAttribute('href').slice(1));
        if (el) { map[el.id] = a; targets.push(el); }
      });
      if (!targets.length) return;
      var visible = {};
      var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (en) { visible[en.target.id] = en.isIntersecting; });
        var current = null;
        for (var i = 0; i < targets.length; i++) {
          if (visible[targets[i].id]) { current = targets[i].id; break; }
        }
        group.links.forEach(function (a) { a.removeAttribute('aria-current'); });
        if (current) map[current].setAttribute('aria-current', 'location');
      }, { rootMargin: '-15% 0px -70% 0px' });
      targets.forEach(function (t) { io.observe(t); });
    });
  }

  /* Back to top */
  var top = document.querySelector('.to-top');
  if (top) {
    var ticking = false;
    var update = function () {
      top.classList.toggle('show', window.scrollY > 900);
      ticking = false;
    };
    window.addEventListener('scroll', function () {
      if (!ticking) { ticking = true; requestAnimationFrame(update); }
    }, { passive: true });
    top.addEventListener('click', function () {
      var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      window.scrollTo({ top: 0, behavior: reduce ? 'auto' : 'smooth' });
    });
    update();
  }
})();

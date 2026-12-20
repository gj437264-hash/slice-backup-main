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
    var norm = function (p) { return p.replace(/index\.html$/, ''); };
    var here = norm(location.pathname);
    var navLinks = Array.prototype.filter.call(document.querySelectorAll('.nav-links a[href*="#"]'), function (a) {
      return a.hash && norm(a.pathname) === here;
    });
    var groups = [
      { links: navLinks },
      { links: document.querySelectorAll('.docs-toc a[href^="#"]') },
      { links: document.querySelectorAll('.post-toc a[href^="#"]') }
    ];
    groups.forEach(function (group) {
      var map = {};
      var targets = [];
      group.links.forEach(function (a) {
        var el = document.getElementById(a.hash.slice(1));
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

/* Screenshot lightbox: opens in place, closes with the button, Esc or a click outside the image.
   Without JS or <dialog> support the thumbnail still links to the full-size image. */
(function () {
  'use strict';
  var shots = document.querySelectorAll('.shot a');
  if (!shots.length || typeof HTMLDialogElement === 'undefined') return;

  var dlg = document.createElement('dialog');
  dlg.className = 'lightbox';
  dlg.setAttribute('aria-label', 'Screenshot preview');
  dlg.innerHTML = '<div class="lightbox-inner"><button type="button" class="lightbox-close">Close &times;</button><img alt=""><p></p></div>';
  document.body.appendChild(dlg);
  var img = dlg.querySelector('img');
  var cap = dlg.querySelector('p');
  var inner = dlg.querySelector('.lightbox-inner');

  shots.forEach(function (a) {
    a.addEventListener('click', function (e) {
      if (e.metaKey || e.ctrlKey || e.shiftKey) return; /* keep "open in new tab" working */
      e.preventDefault();
      var thumb = a.querySelector('img');
      img.src = a.getAttribute('href');
      img.alt = thumb ? thumb.alt : '';
      var fc = a.parentNode.querySelector('figcaption');
      cap.textContent = fc ? fc.textContent : '';
      dlg.showModal();
    });
  });
  dlg.querySelector('.lightbox-close').addEventListener('click', function () { dlg.close(); });
  dlg.addEventListener('click', function (e) {
    if (!inner.contains(e.target) || e.target === inner) dlg.close();
  });
})();

/* Blog posts: code blocks get a language label, a Copy button and keyboard scrolling;
   a thin reading-progress bar follows the page. Without JS the code is still readable
   (the <pre> carries tabindex in the HTML) and nothing is hidden. */
(function () {
  'use strict';
  var body = document.querySelector('.post-body');
  if (!body) return;

  var guess = function (text, hint) {
    if (hint) return hint;
    if (/^\s*<\?php|define\s*\(|add_(?:filter|action)\s*\(|^\s*\/\/\s*(?:wp-config|mu-plugins)/m.test(text)) return 'PHP';
    if (/^\s*s:\d+:|^\s*a:\d+:\{/m.test(text)) return 'Serialized PHP';
    if (/^\s*(SELECT|UPDATE|INSERT|RENAME|ALTER|DELETE|SHOW)\b/m.test(text) && !/^\s*wp /m.test(text)) return 'SQL';
    if (/^\s*(wp |\$ |#!|\*\/\d|# |sudo |curl |cd |mysql|cat |flock |set |export |SHELL=)/m.test(text)) return 'Shell';
    return 'Code';
  };

  var live = document.createElement('p');
  live.className = 'sr-only';
  live.setAttribute('role', 'status');
  document.body.appendChild(live);

  var copyText = function (text) {
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text);
    return new Promise(function (resolve, reject) {
      var ta = document.createElement('textarea');
      ta.value = text;
      ta.setAttribute('readonly', '');
      ta.style.cssText = 'position:fixed;top:-1000px;opacity:0';
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand('copy') ? resolve() : reject(); } catch (e) { reject(e); }
      document.body.removeChild(ta);
    });
  };

  Array.prototype.forEach.call(body.querySelectorAll('pre'), function (pre) {
    if (pre.parentNode.classList.contains('code-block')) return;
    if (!pre.hasAttribute('tabindex')) pre.setAttribute('tabindex', '0');
    if (!pre.hasAttribute('role')) pre.setAttribute('role', 'group');
    if (!pre.hasAttribute('aria-label')) pre.setAttribute('aria-label', 'Code example');
    var text = pre.innerText || pre.textContent || '';
    var wrap = document.createElement('div');
    wrap.className = 'code-block';
    var bar = document.createElement('div');
    bar.className = 'code-bar';
    var lang = document.createElement('span');
    lang.className = 'code-lang';
    lang.textContent = guess(text, pre.getAttribute('data-lang'));
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'code-copy';
    btn.textContent = 'Copy';
    btn.setAttribute('aria-label', 'Copy this ' + lang.textContent + ' example to the clipboard');
    var timer;
    btn.addEventListener('click', function () {
      copyText(pre.innerText || pre.textContent || '').then(function () {
        btn.textContent = 'Copied';
        live.textContent = 'Copied to clipboard';
      }, function () {
        btn.textContent = 'Press Ctrl+C';
        live.textContent = 'Copy failed. Select the code and copy it manually.';
      });
      clearTimeout(timer);
      timer = setTimeout(function () { btn.textContent = 'Copy'; live.textContent = ''; }, 2200);
    });
    bar.appendChild(lang);
    bar.appendChild(btn);
    pre.parentNode.insertBefore(wrap, pre);
    wrap.appendChild(bar);
    wrap.appendChild(pre);
  });

  /* Reading progress */
  var bar = document.createElement('div');
  bar.className = 'read-progress';
  bar.setAttribute('aria-hidden', 'true');
  document.body.appendChild(bar);
  var ticking = false;
  var paint = function () {
    var r = body.getBoundingClientRect();
    var total = r.height - window.innerHeight * 0.5;
    var done = Math.min(1, Math.max(0, (window.innerHeight * 0.2 - r.top) / Math.max(total, 1)));
    bar.style.transform = 'scaleX(' + done.toFixed(3) + ')';
    ticking = false;
  };
  window.addEventListener('scroll', function () {
    if (!ticking) { ticking = true; requestAnimationFrame(paint); }
  }, { passive: true });
  window.addEventListener('resize', paint);
  paint();
})();

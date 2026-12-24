// Falling snow, in December only (by the visitor's own date). The checkbox beside the theme chooser turns it on or off,
// kept in this browser. It starts off for anyone whose device asks for less motion, and there's none without JavaScript.
// Our two websites have the same site/snow.js, in togetherings-org.github.io and togetherings.org: change both together.
(function () {
  "use strict";
  var KEY = "snow", DECEMBER = 11;
  if (new Date().getMonth() !== DECEMBER) return;
  var calm = window.matchMedia("(prefers-reduced-motion: reduce)");
  var night = window.matchMedia("(prefers-color-scheme: dark)");

  function saved() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }
  function keep(v) { try { localStorage.setItem(KEY, v); } catch (e) { /* not kept, but this page still changes */ } }

  document.addEventListener("DOMContentLoaded", function () {
    var box = document.getElementById("snow"), select = document.getElementById("theme");
    // No snow without a way to turn it off: the box is in the theme chooser's line, which only shows once that works.
    if (!box || !select || select.parentNode.hidden) return;
    box.parentNode.hidden = false;

    // The sheet covers the whole page, so the snow belongs to the page and scrolls with it. A canvas that tall would
    // use too much memory, so it is only two screens tall, and moves along the sheet as the reader scrolls.
    var sheet = document.createElement("div"), canvas = document.createElement("canvas"), pen = canvas.getContext("2d");
    sheet.className = "snowfall"; sheet.setAttribute("aria-hidden", "true"); sheet.appendChild(canvas);
    var flakes = [], wide = 0, high = 0, tall = 0, view = 0, top = 0, frame = 0, last = 0;

    function flake(anywhere) {
      var far = Math.random();
      return { x: Math.random() * wide, y: anywhere ? Math.random() * tall : -8, r: 1.4 + far * 2.8,
               fall: 18 + far * 34, sway: 6 + Math.random() * 14, turn: Math.random() * 6.3, speed: .4 + Math.random() * .7 };
    }
    function size() {
      var sharp = Math.min(window.devicePixelRatio || 1, 2), before = wide;
      wide = sheet.clientWidth; view = window.innerHeight; high = view * 2;
      canvas.width = wide * sharp; canvas.height = high * sharp; canvas.style.height = high + "px";
      pen.setTransform(sharp, 0, 0, sharp, 0, 0);
      if (before) flakes.forEach(function (f) { f.x *= wide / before; });
      tall = 0; fill(); place(true); paint();
    }
    // The page can grow or shrink, for example when a list is filtered, so the snow is matched to its length.
    function fill() {
      var now = sheet.clientHeight;
      if (now === tall) return;
      tall = now;
      // 18 to 80 flakes for each screenful, fewer on a phone.
      var many = Math.round(Math.max(18, Math.min(80, wide * view / 14000)) * Math.max(1, tall / view));
      while (flakes.length < many) flakes.push(flake(true));
      flakes.length = many;
      flakes.forEach(function (f) { if (f.y > tall + 8) f.y = Math.random() * tall; });
    }
    // Half a screen of snow is ready above and below, and the canvas moves before the reader reaches its edge. At the top
    // of the page there's nothing above, so it goes all the way up.
    function place(always) {
      var want = Math.max(0, Math.round(window.pageYOffset - view / 2));
      if (!always && (want === top || (want > 0 && Math.abs(want - top) < view / 4))) return false;
      top = want; canvas.style.top = top + "px";
      return true;
    }
    function paint() {
      // White snow on dark pages. On pale ones white wouldn't show, so it's an icy blue.
      var dark = select.value === "dark" || (select.value !== "light" && night.matches);
      pen.clearRect(0, 0, wide, high);
      pen.fillStyle = dark ? "rgba(255,255,255,.75)" : "rgba(157,191,224,.9)";
      flakes.forEach(function (f) {
        var y = f.y - top;
        if (y < -8 || y > high + 8) return;
        pen.beginPath(); pen.arc(f.x + Math.sin(f.turn) * f.sway, y, f.r, 0, 6.2832); pen.fill();
      });
    }
    function draw(now) {
      frame = requestAnimationFrame(draw);
      var moved = place(false);
      if (now - last >= 32) {                // about 30 pictures a second is enough
        var step = Math.min((now - last) / 1000, .1); last = now;
        fill();
        flakes.forEach(function (f, i) {
          f.y += f.fall * step; f.turn += f.speed * step;
          if (f.y > tall + 8) flakes[i] = flake(false);
        });
        moved = true;
      }
      if (moved) paint();
    }
    function show() {
      cancelAnimationFrame(frame);
      if (!box.checked) { if (sheet.parentNode) document.body.removeChild(sheet); return; }
      if (document.hidden) return;
      if (!sheet.parentNode) document.body.appendChild(sheet);
      size(); last = performance.now(); frame = requestAnimationFrame(draw);
    }
    function update() { box.checked = saved() ? saved() === "on" : !calm.matches; show(); }
    update();
    box.addEventListener("change", function () { keep(box.checked ? "on" : "off"); show(); });
    window.addEventListener("resize", function () {
      // A phone's address bar comes and goes while scrolling: the canvas has room for that, so it stays as it is.
      if (sheet.parentNode && (sheet.clientWidth !== wide || Math.abs(window.innerHeight - view) > view / 4)) size();
    });
    document.addEventListener("visibilitychange", show);
    // Changed in another tab, or on the page someone came back from.
    window.addEventListener("storage", update);
    window.addEventListener("pageshow", function (e) { if (e.persisted) update(); });
  });
})();

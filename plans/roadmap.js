// The roadmap's buttons, choices, and search box. Without JavaScript they stay hidden, and every row still opens.
// The full page has its rows closed; narrowing it in any way opens what's left.
(function () {
  "use strict";
  function all(selector, inside) {
    return Array.prototype.slice.call((inside || document).querySelectorAll(selector));
  }
  function one(selector) { return document.querySelector(selector); }
  var find = one(".find");
  if (!find) return;
  var group = "";
  var groups = all(".groups button");
  var pick = one(".pick"), open = one(".pick .open"), choices = one(".choices"), boxes = all(".choices input");
  var search = one(".find input[type=search]");
  var found = one(".found"), openAll = one(".open-all"), everything = one(".everything");
  var now = one(".now"), nothing = document.getElementById("nothing");
  var rows = all(".row");
  var lists = all(".stage ul").map(function (ul) { return { ul: ul, items: all("li", ul) }; });
  var descriptions = null, asked = false;       // search.json, once someone searches

  // Lower case without accents.
  function plain(text) {
    text = text.toLowerCase();
    return text.normalize ? text.normalize("NFD").replace(/[\u0300-\u036f]/g, "") : text;
  }
  function ticked(of) {
    return boxes.filter(function (b) { return b.checked && b.getAttribute("data-of") === of; })
                .map(function (b) { return b.value; });
  }
  function any(list, wanted) {
    return !wanted.length || list.some(function (x) { return wanted.indexOf(x) >= 0; });
  }

  // How an issue matches what's typed: 0 not at all, 1 only with its description's words, 2 by its title, tags, project,
  // or number. "#12" is only a number; "12" is one too, or part of a title. Words beside a number ("lit 12") say which
  // project, so descriptions are left out then. In descriptions, a word is looked for from its start.
  function match(words, text, id) {
    var number = id.split("#")[1], how = 2;
    var numbered = words.some(function (w) { return /^#?\d+$/.test(w); });
    var more = numbered || !descriptions ? "" : " " + (descriptions[id] || "");
    var found = words.every(function (w) {
      if (w.charAt(0) === "#" && w.length > 1) return w.slice(1) === number;
      if (w === number || text.indexOf(w) >= 0) return true;
      how = 1;
      return more.indexOf(" " + w) >= 0;
    });
    return found ? how : 0;
  }
  // Beside an issue that was found by its number or in its description: why it's here.
  function why(place, text) {
    var old = place.querySelector(".why");
    if (old) old.parentNode.removeChild(old);
    if (!text) return;
    var note = document.createElement("span");
    note.className = "why";
    note.textContent = text;
    place.appendChild(note);
  }
  function reason(words, how, id, where) {
    var number = id.split("#")[1];
    if (words.some(function (w) { return w.replace(/^#/, "") === number; })) return "#" + number;
    return how === 1 ? where : "";
  }
  function load() {
    if (asked) return;
    asked = true;
    var x = new XMLHttpRequest();
    x.open("GET", "search.json");
    x.onload = function () {
      if (x.status !== 200) return;             // without it, titles are still searched
      try { descriptions = JSON.parse(x.responseText); } catch (e) { return; }
      if (search.value) update();
    };
    x.send();
  }

  // Either of two stages, or of two kinds, will do; a stage and a kind must both match. Kinds are about what's still
  // open: finished items show only when Finished is ticked too.
  function update() {
    var stages = ticked("stage"), kinds = ticked("kind");
    var words = plain(search.value).split(/\s+/).filter(Boolean);
    var narrow = !!(group || stages.length || kinds.length || words.length);
    var many = {}, shown = 0;
    // How each issue matches, and the best matches first in each list (without a search, the page's own order).
    var how = {};
    lists.forEach(function (list) {
      list.items.forEach(function (item) {
        why(item);
        var id = item.getAttribute("data-issue");
        var name = item.parentNode.parentNode.parentNode.parentNode.querySelector(".name").textContent;
        how[id] = words.length ? match(words, plain(name + " " + item.textContent), id) : 2;
      });
      [2, 1, 0].forEach(function (n) {
        list.items.forEach(function (item) {
          if (how[item.getAttribute("data-issue")] === n) list.ul.appendChild(item);
        });
      });
    });
    function count(key) { many[key] = (many[key] || 0) + 1; }
    rows.forEach(function (row) {
      var mine = !group || row.parentNode.parentNode.getAttribute("data-group") === group;
      var left = 0;
      all(".stage", row).forEach(function (part) {
        var stage = part.getAttribute("data-stage"), here = 0;
        var stageFits = any([stage], stages), current = stages.length > 0 || stage !== "done";
        all("li", part).forEach(function (item) {
          var id = item.getAttribute("data-issue");
          var is = item.getAttribute("data-kinds").split("|").filter(Boolean);
          var fits = mine && how[id] > 0;
          var kindFits = any(is, kinds) && (!kinds.length || current);
          if (fits && any(is, kinds)) count("stage " + stage);
          if (fits && stageFits && current) is.forEach(function (k) { count("kind " + k); });
          item.hidden = !(fits && stageFits && kindFits);
          if (item.hidden) return;
          here++;
          if (words.length) why(item, reason(words, how[id], id, "in its description"));
        });
        part.hidden = !here;
        left += here;
        var number = row.querySelector('.n[data-stage="' + stage + '"]');
        number.hidden = !here;
        number.querySelector("b").textContent = here;
      });
      // "Current progress" is about the whole project, so it goes when stages or kinds are chosen. A search finds it too.
      var box = row.querySelector(".progress");
      if (box) {
        var about = box.getAttribute("data-issue"), title = box.querySelector("h3");
        why(title);
        var hit = words.length ? match(words, plain(row.querySelector(".name").textContent + " " + title.textContent), about) : 2;
        box.hidden = stages.length > 0 || kinds.length > 0 || !hit;
        if (words.length && !box.hidden) {
          why(title, reason(words, hit, about, "found in here"));
          if (mine) left++;
        }
      }
      row.hidden = narrow && !left;
      row.open = narrow && left > 0;
      shown += left;
    });
    all(".group").forEach(function (g) { g.hidden = !g.querySelector(".row:not([hidden])"); });
    // Beside each choice: how many there'd be. One that would show nothing can't be ticked.
    boxes.forEach(function (b) {
      var n = many[b.getAttribute("data-of") + " " + b.value] || 0;
      b.parentNode.querySelector(".many").textContent = n;
      b.disabled = !n && !b.checked;
      b.parentNode.className = b.disabled ? "off" : "";
    });
    var chosen = boxes.filter(function (b) { return b.checked; })
                      .map(function (b) { return b.parentNode.querySelector(".what").textContent; });
    one(".chosen").textContent = !chosen.length ? "Filters" : chosen[0] + (chosen.length > 1 ? " + " + (chosen.length - 1) : "");
    open.querySelector(".sr").hidden = !chosen.length;
    groups.forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-group") === group)); });
    if (now) now.hidden = narrow;
    nothing.hidden = shown > 0;
    everything.hidden = !narrow;
    found.querySelector("p").textContent = shown + (shown === 1 ? " item" : " items");
    label();
  }

  function showing() { return rows.filter(function (r) { return !r.hidden; }); }
  function label() {
    openAll.hidden = !showing().length;
    openAll.textContent = showing().every(function (r) { return r.open; }) ? "Close all" : "Open all";
  }
  function showEverything() {
    group = "";
    search.value = "";
    boxes.forEach(function (b) { b.checked = false; });
    update();
  }
  function shut(back) {
    if (choices.hidden) return;
    choices.hidden = true;
    open.setAttribute("aria-expanded", "false");
    if (back) open.focus();
  }

  groups.forEach(function (b) {
    b.addEventListener("click", function () {
      group = b.getAttribute("data-group");
      update();
    });
  });
  boxes.forEach(function (b) { b.addEventListener("change", update); });
  search.addEventListener("focus", load);
  search.addEventListener("input", function () { load(); update(); });
  open.addEventListener("click", function () {
    if (!choices.hidden) return shut();
    choices.hidden = false;
    open.setAttribute("aria-expanded", "true");
  });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") shut(pick.contains(document.activeElement)); });
  document.addEventListener("click", function (e) { if (!pick.contains(e.target)) shut(); });
  pick.addEventListener("focusout", function (e) { if (e.relatedTarget && !pick.contains(e.relatedTarget)) shut(); });
  openAll.addEventListener("click", function () {
    var opening = openAll.textContent === "Open all";
    showing().forEach(function (r) { r.open = opening; });
    label();
  });
  everything.addEventListener("click", function () {
    showEverything();
    open.focus({ preventScroll: true });          // the button that was pressed has gone
  });
  rows.forEach(function (r) { r.addEventListener("toggle", label); });

  // A link to a project (/plans/#lit) opens its row.
  function linked() {
    var row = location.hash.length > 1 && document.getElementById(location.hash.slice(1));
    if (!row || rows.indexOf(row) < 0) return;
    if (row.hidden) showEverything();
    row.open = true;
    row.scrollIntoView();
  }
  find.hidden = found.hidden = false;
  update();
  linked();
  window.addEventListener("hashchange", linked);
  // A browser may put back what was ticked or typed before the page was left.
  window.addEventListener("pageshow", function () {
    if (search.value) load();
    if (search.value || boxes.some(function (b) { return b.checked; })) update();
  });
})();

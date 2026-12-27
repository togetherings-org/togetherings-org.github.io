// The front page's switch (lessons, games, tools), subjects and tags, and search box. Without JavaScript everything is
// still listed: they only show once this script runs. The other pages use the first part only.
(function () {
  "use strict";
  // A link to a folded part of the page ("How to add them") opens it.
  function unfold() {
    var target = location.hash.length > 1 && document.getElementById(location.hash.slice(1));
    if (target && target.tagName === "DETAILS") target.open = true;
  }
  window.addEventListener("hashchange", unfold);
  unfold();

  var tools = document.querySelector(".tools");
  if (!tools) return;
  // "Make your own" was at #make on this page: old links go to its own page.
  if (location.hash === "#make") {
    location.replace("make/");
    return;
  }
  tools.hidden = false;

  function all(selector, inside) {
    return Array.prototype.slice.call((inside || document).querySelectorAll(selector));
  }
  var type = "";
  var types = all(".types button");
  // The list of subjects and tags to tick, which works like the roadmap's (roadmap.js in the plans repository).
  var pick = document.querySelector(".pick"), open = pick.querySelector(".open"), chosen = pick.querySelector(".chosen");
  var choices = document.getElementById("choices"), boxes = all("input", choices);
  var find = document.getElementById("find");
  var nothing = document.getElementById("nothing");
  var everything = all(".everything");
  var categories = all(".category");
  var items = all(".item");

  // Lower case without accents, as the build writes data-search.
  function plain(text) {
    return text.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  }

  function ticked(of) {
    return boxes.filter(function (b) { return b.checked && b.getAttribute("data-of") === of; })
                .map(function (b) { return b.value; });
  }
  function any(list, wanted) {
    return !wanted.length || list.some(function (x) { return wanted.indexOf(x) >= 0; });
  }

  // Either of two subjects, or of two tags, will do; a subject and a tag must both match.
  function update() {
    var words = plain(find.value).split(/\s+/).filter(Boolean);
    var subjects = ticked("subject"), tags = ticked("tag");
    var counts = {}, shown = 0;
    function count(key) { counts[key] = (counts[key] || 0) + 1; }
    items.forEach(function (item) {
      var mySubjects = item.getAttribute("data-shelves").split(" "), myTags = item.getAttribute("data-tags").split(" ");
      var text = item.getAttribute("data-search");
      var ok = (!type || item.getAttribute("data-type") === type) &&
               words.every(function (w) { return text.indexOf(w) >= 0; });
      var subjectFits = any(mySubjects, subjects), tagFits = any(myTags, tags);
      if (ok && tagFits) mySubjects.forEach(function (s) { count("subject " + s); });
      if (ok && subjectFits) myTags.forEach(function (t) { count("tag " + t); });
      item.hidden = !(ok && subjectFits && tagFits);
      if (!item.hidden) shown++;
    });
    // A category with nothing to show goes, with its heading.
    categories.forEach(function (c) { c.hidden = !c.querySelector(".item:not([hidden])"); });
    // Beside each subject and tag: how many there'd be. One that would show nothing can't be ticked.
    boxes.forEach(function (b) {
      var n = counts[b.getAttribute("data-of") + " " + b.value] || 0;
      b.parentNode.querySelector(".many").textContent = n;
      b.disabled = !n && !b.checked;
      b.parentNode.className = b.disabled ? "off" : "";
    });
    var names = boxes.filter(function (b) { return b.checked; })
                     .map(function (b) { return b.parentNode.querySelector(".what").textContent; });
    chosen.textContent = !names.length ? chosen.getAttribute("data-none")
                                       : names[0] + (names.length > 1 ? " + " + (names.length - 1) : "");
    open.querySelector(".sr").hidden = !names.length;
    types.forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-type") === type)); });
    nothing.hidden = shown > 0;
    everything[0].hidden = shown === 0 || !(type || names.length || words.length);
  }

  function showEverything() {
    type = "";
    boxes.forEach(function (b) { b.checked = false; });
    find.value = "";
    update();
  }

  types.forEach(function (button) {
    button.addEventListener("click", function () {
      type = button.getAttribute("data-type");
      update();
    });
  });
  function shut(back) {
    if (choices.hidden) return;
    choices.hidden = true;
    open.setAttribute("aria-expanded", "false");
    if (back) open.focus();
  }
  open.addEventListener("click", function () {
    if (!choices.hidden) return shut();
    choices.hidden = false;
    open.setAttribute("aria-expanded", "true");
  });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") shut(pick.contains(document.activeElement)); });
  document.addEventListener("click", function (e) { if (!pick.contains(e.target)) shut(); });
  pick.addEventListener("focusout", function (e) { if (e.relatedTarget && !pick.contains(e.relatedTarget)) shut(); });
  boxes.forEach(function (b) { b.addEventListener("change", update); });
  find.addEventListener("input", update);
  everything.forEach(function (button) {
    button.addEventListener("click", function () {
      showEverything();
      open.focus({ preventScroll: true });     // the button that was pressed has gone
    });
  });
  // A browser may put back what was chosen before the page was left.
  window.addEventListener("pageshow", update);
})();

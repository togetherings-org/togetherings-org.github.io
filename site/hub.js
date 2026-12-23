// The front page's switch (lessons, games, tools), subjects, and search box. Without JavaScript everything is still
// listed: they only show once this script runs. The other pages use the first part only.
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
  var subject = document.getElementById("subject");
  var find = document.getElementById("find");
  var nothing = document.getElementById("nothing");
  var everything = all(".everything");
  var categories = all(".category");
  var items = all(".item");

  // Lower case without accents, as the build writes data-search.
  function plain(text) {
    return text.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  }

  function update() {
    var words = plain(find.value).split(/\s+/).filter(Boolean);
    var counts = {}, shown = 0;
    items.forEach(function (item) {
      var subjects = item.getAttribute("data-shelves").split(" ");
      var text = item.getAttribute("data-search");
      var ok = (!type || item.getAttribute("data-type") === type) &&
               words.every(function (w) { return text.indexOf(w) >= 0; });
      if (ok) subjects.forEach(function (s) { counts[s] = (counts[s] || 0) + 1; });
      item.hidden = !(ok && (!subject.value || subjects.indexOf(subject.value) >= 0));
      if (!item.hidden) shown++;
    });
    // A category with nothing to show goes, with its heading.
    categories.forEach(function (c) { c.hidden = !c.querySelector(".item:not([hidden])"); });
    // Each subject says how many there are of what's chosen beside it.
    all("option[data-name]", subject).forEach(function (o) {
      var n = counts[o.value] || 0;
      o.textContent = o.getAttribute("data-name") + " (" + n + ")";
      o.disabled = n === 0 && !o.selected;
    });
    types.forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-type") === type)); });
    nothing.hidden = shown > 0;
    everything[0].hidden = shown === 0 || !(type || subject.value || words.length);
  }

  function showEverything() {
    type = "";
    subject.value = "";
    find.value = "";
    update();
  }

  types.forEach(function (button) {
    button.addEventListener("click", function () {
      type = button.getAttribute("data-type");
      update();
    });
  });
  subject.addEventListener("change", update);
  find.addEventListener("input", update);
  everything.forEach(function (button) {
    button.addEventListener("click", function () {
      showEverything();
      subject.focus({ preventScroll: true });     // the button that was pressed has gone
    });
  });
  // A browser may put back what was chosen before the page was left.
  window.addEventListener("pageshow", update);

  // "Try next" links: if the game is hidden, show everything first.
  document.addEventListener("click", function (e) {
    var link = e.target.closest && e.target.closest('a[href^="#g-"]');
    var target = link && document.getElementById(link.getAttribute("href").slice(1));
    if (!target) return;
    if (target.hidden) showEverything();
    all(".item.flash").forEach(function (c) { c.classList.remove("flash"); });
    target.classList.add("flash");
  });
})();

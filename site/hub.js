// The hub's filters: subjects, themes, a search box, and "Surprise me". Without JavaScript everything is still
// listed, as lessons, games, and tools, by subject; these tools only show once this script runs.
(function () {
  "use strict";
  var tools = document.querySelector(".tools");
  if (!tools) return;
  tools.hidden = false;

  var theme = "", subject = "";
  var find = document.getElementById("find");
  var nothing = document.getElementById("nothing");
  var buttons = Array.prototype.slice.call(document.querySelectorAll(".theme-filter button"));
  var subjectButtons = Array.prototype.slice.call(document.querySelectorAll(".subject-filter button"));
  var categories = Array.prototype.slice.call(document.querySelectorAll(".category:not(.kits)"));

  // Lower case without accents, as the build writes data-search.
  function plain(text) {
    return text.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
  }

  function update() {
    var words = plain(find.value).split(/\s+/).filter(Boolean);
    var shown = 0;
    categories.forEach(function (category) {
      var inCategory = 0;
      category.querySelectorAll(".shelf").forEach(function (shelf) {
        var inShelf = 0;
        // A subject's own group (data-shelf) shows only for that subject; a group with no subject (tools) shows
        // the cards that have it.
        var group = shelf.getAttribute("data-shelf");
        shelf.querySelectorAll(".card").forEach(function (card) {
          var themes = (card.getAttribute("data-themes") || "").split(" ");
          var shelves = (card.getAttribute("data-shelves") || "").split(" ");
          var text = card.getAttribute("data-search") || "";
          var ok = (!theme || themes.indexOf(theme) >= 0) &&
                   (!subject || (group ? group === subject : shelves.indexOf(subject) >= 0)) &&
                   words.every(function (w) { return text.indexOf(w) >= 0; });
          card.hidden = !ok;
          if (ok) inShelf++;
        });
        shelf.hidden = inShelf === 0;
        inCategory += inShelf;
      });
      category.hidden = inCategory === 0;
      shown += inCategory;
    });
    nothing.hidden = shown > 0;
  }

  buttons.forEach(function (button) {
    button.addEventListener("click", function () {
      theme = button.getAttribute("data-theme");
      buttons.forEach(function (b) { b.setAttribute("aria-pressed", String(b === button)); });
      update();
    });
  });
  subjectButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      subject = button.getAttribute("data-shelf");
      subjectButtons.forEach(function (b) { b.setAttribute("aria-pressed", String(b === button)); });
      update();
    });
  });
  find.addEventListener("input", update);

  document.getElementById("surprise").addEventListener("click", function () {
    var cards = Array.prototype.slice.call(document.querySelectorAll(".category:not(.kits) .card"))
      .filter(function (c) { return !c.hidden && !c.closest(".shelf").hidden && !c.closest(".category").hidden; });
    if (!cards.length) return;
    var pick = cards[Math.floor(Math.random() * cards.length)];
    document.querySelectorAll(".card.flash").forEach(function (c) { c.classList.remove("flash"); });
    pick.classList.add("flash");
    pick.scrollIntoView({ block: "center" });
    pick.querySelector(".card-title a").focus({ preventScroll: true });
  });

  // "Try next" links: if the game is hidden by a filter, clear the filters first.
  document.addEventListener("click", function (e) {
    var link = e.target.closest && e.target.closest('a[href^="#g-"]');
    if (!link) return;
    var target = document.getElementById(link.getAttribute("href").slice(1));
    if (target && (target.hidden || target.closest(".shelf").hidden || target.closest(".category").hidden)) {
      theme = "";
      subject = "";
      find.value = "";
      buttons.concat(subjectButtons).forEach(function (b) {
        b.setAttribute("aria-pressed", String(!b.getAttribute("data-theme") && !b.getAttribute("data-shelf")));
      });
      update();
    }
    if (target) {
      document.querySelectorAll(".card.flash").forEach(function (c) { c.classList.remove("flash"); });
      target.classList.add("flash");
    }
  });
})();

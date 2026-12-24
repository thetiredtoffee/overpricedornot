// Heading letters rise on load and get lighter near the pointer.
(function () {
  var root = document.documentElement;
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var h1 = document.querySelector("h1");
  var i = 0;
  h1.querySelectorAll(".w").forEach(function (w) {
    var text = w.textContent;
    w.textContent = "";
    w.setAttribute("aria-hidden", "true");
    text.split("").forEach(function (c) {
      var s = document.createElement("span");
      s.className = "ch";
      s.textContent = c;
      s.style.setProperty("--i", i++);
      w.appendChild(s);
    });
  });
  document.querySelectorAll("main > *:not(h1)").forEach(function (el, r) {
    el.classList.add("reveal");
    el.style.setProperty("--r", r);
  });

  if (!reduced) {
    root.classList.add("fx");
    requestAnimationFrame(function () { requestAnimationFrame(function () { root.classList.add("in"); }); });
  }

  // Letters near the pointer get tired: Their weight drops from 900 towards 200.
  if (reduced || !window.matchMedia("(hover: hover)").matches) return;
  var chars = Array.prototype.slice.call(h1.querySelectorAll(".ch"));
  var px = -1e4, py = -1e4, queued = false;
  function update() {
    queued = false;
    chars.forEach(function (c) {
      var r = c.getBoundingClientRect();
      var d = Math.hypot(px - (r.left + r.width / 2), py - (r.top + r.height / 2));
      var t = Math.max(0, 1 - d / 220);
      c.style.setProperty("--w", Math.round(900 - 700 * t * t));
    });
  }
  window.addEventListener("pointermove", function (e) {
    px = e.clientX; py = e.clientY;
    if (!queued) { queued = true; requestAnimationFrame(update); }
  }, { passive: true });
  document.addEventListener("pointerleave", function () { px = py = -1e4; update(); });
})();

// Footer button switches light and dark. Remembers the choice.
(function () {
  var btn = document.getElementById("theme");
  if (!btn) return;
  var root = document.documentElement;
  var sys = window.matchMedia("(prefers-color-scheme: dark)");
  function current() { return root.dataset.theme || (sys.matches ? "dark" : "light"); }
  function sync() {
    var dark = current() === "dark";
    btn.setAttribute("aria-pressed", String(dark));
    btn.textContent = dark ? "Lights On" : "Lights Off";
    var m = document.querySelector('meta[name="theme-color"]');
    if (m) m.content = dark ? "#07080C" : "#FFFFFF";
  }
  btn.addEventListener("click", function () {
    var next = current() === "dark" ? "light" : "dark";
    root.dataset.theme = next;
    try { localStorage.setItem("theme", next); } catch (e) {}
    sync();
  });
  sync();
})();

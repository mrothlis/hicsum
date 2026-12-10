// Projector view: updates the code, QR code, countdown and tally. The page
// asks the server for the current code, so every copy of the site agrees.
(function () {
  "use strict";
  var root = document.getElementById("projector");
  if (!root) return;
  var code = document.getElementById("code");
  var qr = document.getElementById("qr");
  var seconds = document.getElementById("seconds");
  var tally = document.getElementById("checked-in");
  if (!code) return;
  var lastWindow = null;
  var left = parseInt(seconds.textContent, 10) || 0;

  function refresh() {
    fetch(root.dataset.stateUrl, { credentials: "same-origin" }).then(function (r) { return r.json(); }).then(function (s) {
      if (!s.open) { window.location.reload(); return; }
      if (s.window !== lastWindow) {
        code.textContent = s.code;
        qr.src = root.dataset.qrUrl + "?w=" + s.window;
        lastWindow = s.window;
      }
      left = s.seconds_left;
      seconds.textContent = left;
      tally.textContent = s.checked_in;
    }).catch(function () {});
  }
  setInterval(function () {
    left -= 1;
    if (left <= 0) { refresh(); } else { seconds.textContent = left; }
  }, 1000);
  setInterval(refresh, 5000);
  refresh();
})();

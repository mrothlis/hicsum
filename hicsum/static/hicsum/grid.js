// Attendance grid: saves each change as it is made, marks everyone present
// in one tap, and shows check-ins as they arrive. Without JavaScript the
// grid still works as an ordinary form with a Save button.
(function () {
  "use strict";
  document.documentElement.classList.add("has-js");
  document.body.classList.add("has-js");
  var form = document.getElementById("grid-form");
  if (!form) return;
  var markUrl = form.dataset.markUrl;
  var pollUrl = form.dataset.pollUrl;
  var taken = form.dataset.taken === "1";
  var status = document.getElementById("save-status");
  var csrf = form.querySelector("input[name=csrfmiddlewaretoken]").value;
  var touched = {};

  function say(text) { if (status) status.textContent = text; }

  // The "waiting for you to confirm" notice follows the rows' flags.
  function countPending() {
    var notice = document.getElementById("pending-notice");
    if (!notice) return;
    var n = form.querySelectorAll(".pending-flag:not([hidden])").length;
    document.getElementById("pending-count").textContent = n;
    notice.hidden = n === 0;
  }

  function save(row, value, note) {
    var body = new URLSearchParams();
    body.set("enrollment", row.dataset.enrollment);
    body.set("status", value);
    if (note !== undefined) body.set("note", note);
    return fetch(markUrl, {
      method: "POST", credentials: "same-origin",
      headers: { "X-CSRFToken": csrf, "Content-Type": "application/x-www-form-urlencoded" },
      body: body.toString()
    }).then(function (r) {
      if (!r.ok) throw new Error(r.status);
      return r.json();
    }).then(function (data) {
      var pending = row.querySelector(".pending-flag");
      if (pending && data.confirmed) { pending.hidden = true; countPending(); }
      var name = row.querySelector(".student-name").textContent;
      say("Saved: " + name + ", " + row.querySelector("input:checked + label").textContent.trim().slice(1).trim());
    }).catch(function () { say("Couldn't save that change. Use Save attendance to try again."); });
  }

  form.addEventListener("change", function (e) {
    var row = e.target.closest("tr[data-enrollment]");
    if (!row) return;
    touched[row.dataset.enrollment] = true;
    if (!taken) { say("Not saved yet. Press Save attendance."); return; }
    if (e.target.type === "radio") save(row, e.target.value);
    else if (e.target.classList.contains("note")) {
      var checked = row.querySelector("input[type=radio]:checked");
      if (checked) save(row, checked.value, e.target.value);
    }
  });

  var all = document.getElementById("all-present");
  if (all) all.addEventListener("click", function () {
    form.querySelectorAll("tr[data-enrollment]:not(.dropped)").forEach(function (row) {
      var p = row.querySelector("input[value=P]");
      if (p && !p.checked) { p.checked = true; touched[row.dataset.enrollment] = true; if (taken) save(row, "P"); }
    });
    say(taken ? "Everyone marked present." : "Everyone marked present. Press Save attendance.");
  });

  // While check-in is open, show new check-ins without a reload. Rows the
  // instructor has changed on this page are left alone.
  function poll() {
    fetch(pollUrl, { credentials: "same-origin" }).then(function (r) { return r.json(); }).then(function (data) {
      Object.keys(data.marks).forEach(function (id) {
        if (touched[id]) return;
        var row = form.querySelector('tr[data-enrollment="' + id + '"]');
        if (!row) return;
        var input = row.querySelector('input[value="' + data.marks[id].status + '"]');
        if (input && !input.checked) input.checked = true;
        var badge = row.querySelector(".checked-in");
        if (badge && data.marks[id].checkin) badge.hidden = false;
        var pending = row.querySelector(".pending-flag");
        if (pending) pending.hidden = data.marks[id].confirmed;
        var place = row.querySelector(".location-flag");
        if (place) place.hidden = data.marks[id].location_ok !== false;
      });
      countPending();
      if (data.checkin_open) setTimeout(poll, 4000);
    }).catch(function () { setTimeout(poll, 10000); });
  }
  if (form.dataset.checkinOpen === "1") poll();
})();

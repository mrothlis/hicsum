// Optional location check at student check-in. Only runs when the class has
// it turned on. The position goes to the server with the code; the server
// keeps only whether it was near the classroom. If the student says no, or
// the phone can't tell, the check-in still goes through and the instructor
// confirms it.
(function () {
  "use strict";
  var lat = document.getElementById("latitude");
  if (!lat || !navigator.geolocation) return;
  var form = lat.form;
  var status = document.getElementById("location-status");
  var done = false, submitWaiting = false;

  function say(text) { if (status) status.textContent = text; }
  function finish() {
    done = true;
    if (submitWaiting) form.submit();
  }

  say("Finding your location…");
  navigator.geolocation.getCurrentPosition(function (pos) {
    lat.value = pos.coords.latitude;
    document.getElementById("longitude").value = pos.coords.longitude;
    document.getElementById("accuracy").value = Math.round(pos.coords.accuracy);
    say("Location ready.");
    finish();
  }, function () {
    say("Location not shared. You can still check in; your instructor will confirm it.");
    finish();
  }, { enableHighAccuracy: true, timeout: 15000, maximumAge: 60000 });

  form.addEventListener("submit", function (e) {
    if (done) return;
    e.preventDefault();
    submitWaiting = true;
    say("Waiting a moment for your location…");
    setTimeout(function () { if (!done) { done = true; form.submit(); } }, 8000);
  });
})();

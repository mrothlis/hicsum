// Section settings: fills in the classroom's latitude and longitude from the
// instructor's own device, for the optional location check.
(function () {
  "use strict";
  var button = document.getElementById("use-location");
  if (!button) return;
  var status = document.getElementById("location-status");
  if (!navigator.geolocation) { button.hidden = true; return; }
  button.closest(".js-only-block").classList.add("ready");
  button.addEventListener("click", function () {
    status.textContent = "Finding your location…";
    navigator.geolocation.getCurrentPosition(function (pos) {
      document.getElementById("id_location_latitude").value = pos.coords.latitude.toFixed(6);
      document.getElementById("id_location_longitude").value = pos.coords.longitude.toFixed(6);
      status.textContent = "Filled in, accurate to about " + Math.round(pos.coords.accuracy) +
        " metres. Save settings to keep it.";
    }, function () {
      status.textContent = "Couldn't get your location. Check that this browser may use it, or type it in.";
    }, { enableHighAccuracy: true, timeout: 15000 });
  });
})();

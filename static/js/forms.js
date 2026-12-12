(function () {
  var search = document.getElementById("lot-search");
  if (search) {
    search.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter") {
        ev.preventDefault();
        search.dispatchEvent(new Event("search"));
      }
    });
  }
})();

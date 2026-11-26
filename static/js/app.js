/* Minimal JavaScript. The app works without it; this only improves the UI:
   1. live character counter,
   2. "loading" state while the server is analyzing,
   3. file name / size check before uploading,
   4. show times in the visitor's own time zone,
   5. a working "Go back" link on the error page. */
(function () {
  "use strict";

  // 1. Character counter for any textarea with data-counter="<id of counter span>"
  document.querySelectorAll("textarea[data-counter]").forEach(function (box) {
    var counter = document.getElementById(box.dataset.counter);
    if (!counter) { return; }
    function update() { counter.textContent = String(box.value.length); }
    box.addEventListener("input", update);
    update();
  });

  // 2. Loading state on forms marked with data-loading
  document.querySelectorAll("form[data-loading]").forEach(function (form) {
    form.addEventListener("submit", function () {
      var button = form.querySelector("button[type='submit']");
      var note = form.querySelector(".loading-note");
      if (button) {
        button.dataset.originalText = button.textContent;
        button.textContent = form.dataset.loadingText || "Working…";
        // Disable on the next tick so the form still submits normally.
        setTimeout(function () { button.disabled = true; }, 0);
      }
      if (note) { note.hidden = false; }
    });
  });
  // When the user comes back with the browser's Back button, undo the loading state.
  window.addEventListener("pageshow", function (event) {
    if (!event.persisted) { return; }
    document.querySelectorAll("form[data-loading]").forEach(function (form) {
      var button = form.querySelector("button[type='submit']");
      var note = form.querySelector(".loading-note");
      if (button) {
        button.disabled = false;
        if (button.dataset.originalText) { button.textContent = button.dataset.originalText; }
      }
      if (note) { note.hidden = true; }
    });
  });

  // 3. File input: show name and size, and stop files that are too big before uploading.
  var fileInput = document.querySelector("input[type='file'][data-max-bytes]");
  var fileInfo = document.getElementById("file-info");
  if (fileInput && fileInfo) {
    fileInput.addEventListener("change", function () {
      var file = fileInput.files[0];
      if (!file) { fileInfo.textContent = "No file chosen."; return; }
      var maxBytes = Number(fileInput.dataset.maxBytes);
      if (file.size > maxBytes) {
        fileInfo.textContent = "That file is " + (file.size / 1048576).toFixed(1) +
          " MB. The maximum is " + fileInput.dataset.maxMb + " MB.";
        fileInput.value = "";
        return;
      }
      fileInfo.textContent = file.name + " (" + (file.size / 1024).toFixed(1) + " KB)";
    });
  }

  // 4. Show UTC timestamps in local time (the readable UTC text stays as the fallback).
  document.querySelectorAll("time.js-local-time").forEach(function (el) {
    var date = new Date(el.getAttribute("datetime"));
    if (!isNaN(date.getTime())) { el.textContent = date.toLocaleString(); }
  });

  // 5. "Go back" link
  document.querySelectorAll("a[data-history-back]").forEach(function (link) {
    link.addEventListener("click", function (event) {
      if (window.history.length > 1) {
        event.preventDefault();
        window.history.back();
      }
    });
  });
})();

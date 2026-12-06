/* Shared UI behaviour: mobile sidebar, confirmation dialog for destructive actions,
   and live form validation (VectorLab UX rules: blur-first errors, instant clear, submit never disabled). */
(function () {
  // ---- Mobile sidebar -------------------------------------------------------------------
  const sidebar = document.getElementById("sidebar");
  const toggle = document.getElementById("sidebarToggle");
  const scrim = document.getElementById("sidebarScrim");
  function setOpen(open) {
    if (!sidebar) return;
    sidebar.classList.toggle("open", open);
    scrim && scrim.classList.toggle("open", open);
    toggle && toggle.setAttribute("aria-expanded", String(open));
  }
  toggle && toggle.addEventListener("click", () => setOpen(!sidebar.classList.contains("open")));
  scrim && scrim.addEventListener("click", () => setOpen(false));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") setOpen(false); });

  // ---- Confirmation dialog for destructive actions ---------------------------------------
  // <form data-confirm="Delete price report #12?" data-confirm-body="..." data-confirm-action="Delete report">
  // Title names the exact item, the confirm button names the action in red, Cancel gets focus,
  // Escape or a click on the backdrop cancels, and focus returns to the button that opened it.
  let dialog = null;
  function buildDialog() {
    dialog = document.createElement("dialog");
    dialog.className = "confirm-dialog";
    dialog.setAttribute("aria-labelledby", "confirmTitle");
    dialog.setAttribute("aria-describedby", "confirmBody");
    dialog.innerHTML =
      '<h2 id="confirmTitle"></h2><p id="confirmBody"></p>' +
      '<div class="actions"><button type="button" class="btn btn-light" data-cancel>Cancel</button>' +
      '<button type="button" class="btn btn-danger" data-ok></button></div>';
    document.body.appendChild(dialog);
    dialog.addEventListener("click", (e) => { if (e.target === dialog) dialog.close("cancel"); });
    return dialog;
  }
  function askConfirm(form, trigger) {
    const d = dialog || buildDialog();
    d.querySelector("#confirmTitle").textContent = form.dataset.confirm;
    const body = form.dataset.confirmBody || "";
    const bodyEl = d.querySelector("#confirmBody");
    bodyEl.textContent = body;
    bodyEl.hidden = !body;
    const ok = d.querySelector("[data-ok]");
    const cancel = d.querySelector("[data-cancel]");
    ok.textContent = form.dataset.confirmAction || "Delete";
    const done = (confirmed) => {
      d.close();
      if (trigger && document.body.contains(trigger)) trigger.focus();
      if (confirmed) { form.dataset.confirmed = "1"; form.requestSubmit ? form.requestSubmit(trigger || undefined) : form.submit(); }
    };
    ok.onclick = () => done(true);
    cancel.onclick = () => done(false);
    d.oncancel = (e) => { e.preventDefault(); done(false); };  // Escape
    d.showModal();
    cancel.focus();
  }
  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (e) => {
      if (form.dataset.confirmed === "1") { delete form.dataset.confirmed; return; }
      e.preventDefault();
      if (typeof HTMLDialogElement === "undefined") {  // very old browsers
        if (window.confirm(form.dataset.confirm)) { form.dataset.confirmed = "1"; form.submit(); }
        return;
      }
      askConfirm(form, e.submitter || document.activeElement);
    });
  });

  // ---- Server-side errors: clear a field's error as soon as the user edits it -------------
  function clearError(el) {
    el.classList.remove("is-invalid");
    el.removeAttribute("aria-invalid");
  }
  document.querySelectorAll(".is-invalid").forEach((el) => {
    el.addEventListener("input", () => clearError(el), { once: true });
    el.addEventListener("change", () => clearError(el), { once: true });
  });
  // Move focus to the first field the server marked invalid.
  const firstInvalid = document.querySelector("main .is-invalid:not(fieldset)");
  if (firstInvalid) firstInvalid.focus({ preventScroll: false });

  // ---- Live validation for forms marked data-live-validate ------------------------------
  // Required fields ([data-required-message]) show their message only after the first blur,
  // the message clears as soon as the field is focused or corrected, and the submit button
  // stays clickable: an incomplete submit shows every message and focuses the first one.
  function feedbackFor(el) {
    const id = (el.getAttribute("aria-describedby") || "").split(" ").find((x) => {
      const n = document.getElementById(x);
      return n && n.classList.contains("invalid-feedback");
    });
    if (id) return document.getElementById(id);
    // Fields rendered by the shared partial: use (or add) the message right after the control.
    let fb = el.parentElement.querySelector(":scope > .invalid-feedback");
    if (!fb) {
      fb = document.createElement("div");
      fb.className = "invalid-feedback";
      fb.id = (el.id || "field") + "_live_error";
      el.insertAdjacentElement("afterend", fb);
      el.parentElement.classList.contains("input-group") && el.parentElement.classList.add("has-validation");
      el.setAttribute("aria-describedby", ((el.getAttribute("aria-describedby") || "") + " " + fb.id).trim());
    }
    return fb;
  }
  function isEmpty(el) {
    if (el.type === "file") return !el.files || el.files.length === 0;
    return !String(el.value || "").trim();
  }
  function showError(el) {
    el.classList.add("is-invalid");
    el.setAttribute("aria-invalid", "true");
    const fb = feedbackFor(el);
    if (fb) fb.textContent = el.dataset.requiredMessage;
  }
  // While a button is being pressed, a blur message would push the button down before the
  // mouse is released and the click would miss it; the submit check shows the messages instead.
  let pressingButton = false;
  document.addEventListener("pointerdown", (e) => { pressingButton = !!e.target.closest("button, [type=submit]"); }, true);
  document.addEventListener("pointerup", () => setTimeout(() => { pressingButton = false; }, 0), true);
  document.querySelectorAll("form[data-live-validate]").forEach((form) => {
    const fields = Array.from(form.querySelectorAll("[data-required-message]"));
    fields.forEach((el) => {
      el.addEventListener("blur", () => {
        el.dataset.touched = "1";
        if (isEmpty(el) && !pressingButton) showError(el);
      });
      el.addEventListener("focus", () => clearError(el));
      el.addEventListener("input", () => clearError(el));
      el.addEventListener("change", () => { if (!isEmpty(el)) clearError(el); });
    });
    form.addEventListener("submit", (e) => {
      // A page script that runs first (capture phase) may already have stopped the submit
      // and moved focus to an earlier error; then only show these messages.
      const focusTaken = e.defaultPrevented;
      const bad = fields.filter(isEmpty);
      if (!bad.length) return;
      e.preventDefault();
      bad.forEach(showError);
      if (!focusTaken) {
        bad[0].scrollIntoView({ block: "center", behavior: "smooth" });
        bad[0].focus({ preventScroll: true });
        showError(bad[0]);  // focusing clears the message; show it again
      }
    });
  });
})();

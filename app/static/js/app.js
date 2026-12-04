/* Page behaviour that HTML alone cannot do: toasts, the styled confirm dialog, the loading bar, the modules
   edit mode (draft ordering) and a few form conveniences. No framework; htmx and Bootstrap are loaded before this. */
(function () {
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  /* Toasts: {kind: "success" | "danger", message, focus}. One at a time; a new request clears the old one. */
  function clearToasts() { $("#toasts").replaceChildren(); }

  function showToast(toast) {
    if (!toast || !toast.message) return;
    clearToasts();
    const danger = toast.kind === "danger";
    const box = document.createElement("div");
    box.className = "toast show app-toast border-0 text-bg-" + (danger ? "danger" : "success");
    box.setAttribute("role", danger ? "alert" : "status");
    const body = document.createElement("div");
    body.className = "d-flex align-items-start gap-2 p-3";
    const icon = document.createElement("i");
    icon.className = "bi " + (danger ? "bi-exclamation-octagon-fill" : "bi-check-circle-fill");
    const text = document.createElement("div");
    text.className = "flex-grow-1";
    text.textContent = toast.message;
    const close = document.createElement("button");
    close.type = "button";
    close.className = "btn-close btn-close-white";
    close.setAttribute("aria-label", "Close");
    close.addEventListener("click", () => box.remove());
    body.append(icon, text, close);
    box.append(body);
    $("#toasts").append(box);
    setTimeout(() => box.remove(), danger ? 7000 : 4500);
    const target = toast.focus && document.getElementById(toast.focus);
    if (target) {
      target.scrollIntoView({ behavior: "smooth", block: "center" });
      target.classList.add("flash-highlight");
      setTimeout(() => target.classList.remove("flash-highlight"), 2500);
    }
  }
  document.body.addEventListener("toast", (event) => showToast(event.detail));
  const seed = $("#toast-seed");  // a toast saved by the server for this page (after a redirect)
  if (seed && seed.dataset.toast) showToast(JSON.parse(seed.dataset.toast));

  /* Loading bar: htmx requests, link clicks and plain form submits. */
  const bar = $("#progress");
  const loading = (on) => bar.classList.toggle("active", on);
  document.body.addEventListener("htmx:beforeRequest", () => { clearToasts(); loading(true); });
  document.body.addEventListener("htmx:afterRequest", () => loading(false));
  window.addEventListener("pageshow", () => loading(false));
  document.addEventListener("click", (event) => {
    const link = event.target.closest("a[href]");
    if (link && link.origin === location.origin && !link.hash && !link.target && !event.ctrlKey && !event.metaKey && !link.dataset.bsToggle) loading(true);
  });
  document.addEventListener("submit", (event) => { if (!event.target.hasAttribute("hx-post")) loading(true); });

  /* Styled confirm dialog instead of the browser's: htmx asks, we show the modal, then let it go on. */
  document.body.addEventListener("htmx:confirm", (event) => {
    if (!event.detail.question) return;
    event.preventDefault();
    const modalElement = $("#confirm-modal");
    const modal = bootstrap.Modal.getOrCreateInstance(modalElement);
    const ok = $("#confirm-ok");
    $("#confirm-text").textContent = event.detail.question;
    const proceed = () => { modal.hide(); event.detail.issueRequest(true); };
    ok.addEventListener("click", proceed, { once: true });
    modalElement.addEventListener("hidden.bs.modal", () => ok.removeEventListener("click", proceed), { once: true });
    modal.show();
  });

  /* Forms marked data-reset: clear and close them after a successful save (e.g. "Add module"). */
  document.body.addEventListener("htmx:afterRequest", (event) => {
    const form = event.target;
    if (!event.detail.successful || !form.matches || !form.matches("form[data-reset]")) return;
    form.reset();
    const panel = form.closest(".collapse.show");
    if (panel) bootstrap.Collapse.getOrCreateInstance(panel).hide();
  });

  document.addEventListener("click", (event) => {
    const copy = event.target.closest("[data-copy]");
    if (copy) navigator.clipboard.writeText(copy.dataset.copy);
  });

  /* Modules page modes (data-mode on #modules-wrap: "" | menu | add | reorder | delete | details). Only Reorder is a draft:
     the order stays in the page until Save posts it (see POST /modules/order). Add, Delete and Edit details save at once. */
  const wrap = $("#modules-wrap");
  function numberRows() {
    $$(".module-card").forEach((card, i) => {
      $(".module-number", card).textContent = i + 1;
      const rows = $$(".paper-row", card);
      rows.forEach((row, j) => { $(".paper-index", row).textContent = (i + 1) + "." + (j + 1); });
      $(".paper-count", card).textContent = rows.length + (rows.length === 1 ? " paper" : " papers");
      $(".paper-empty", card).hidden = rows.length > 0;
    });
  }
  function fillOrder(form) {
    $$("input[data-order]", form).forEach((input) => input.remove());
    const add = (name, value) => {
      const input = document.createElement("input");
      Object.assign(input, { type: "hidden", name, value });
      input.dataset.order = "1";
      form.append(input);
    };
    add("modules", $$(".module-card").map((card) => card.dataset.module).join(","));
    $$(".module-card").forEach((card) => add("papers", card.dataset.module + ":" + $$(".paper-row", card).map((row) => row.dataset.paper).join(",")));
  }
  if (wrap) {
    wrap.addEventListener("click", (event) => {
      const button = event.target.closest("button");
      if (!button) return;
      if (button.dataset.modeStart !== undefined) {
        wrap.dataset.mode = button.dataset.modeStart;
        if (button.dataset.reload !== undefined) htmx.ajax("GET", "/modules", { target: "#modules-table", select: "#modules-table", swap: "outerHTML" });
      }
      if (button.dataset.move) {
        const item = button.closest(".module-card, .paper-row");
        const other = button.dataset.move === "up" ? item.previousElementSibling : item.nextElementSibling;
        if (other && other.matches(item.matches(".module-card") ? ".module-card" : ".paper-row")) {
          button.dataset.move === "up" ? other.before(item) : other.after(item);
          numberRows();
        }
      }
    });
    wrap.addEventListener("change", (event) => {
      const select = event.target.closest("select[data-move-to]");
      if (!select || !select.value) return;
      $(`.module-card[data-module="${select.value}"] .paper-list`, wrap).append(select.closest(".paper-row"));
      select.value = "";
      numberRows();
    });
    document.addEventListener("submit", (event) => { if (event.target.id === "order-form") fillOrder(event.target); }, true);
    document.body.addEventListener("htmx:afterRequest", (event) => {
      if (event.target.id === "order-form" && event.detail.successful) wrap.dataset.mode = "menu";
    });
  }
}());

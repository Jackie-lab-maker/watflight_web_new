/* The published banner layout with device-local preference storage for this preview. */
(async () => {
  if (document.querySelector(".cky-consent-container")) return;
  const stylesheet = document.createElement("link");
  stylesheet.rel = "stylesheet";
  stylesheet.href = "/__preview/privacy-preferences.css";
  document.head.append(stylesheet);
  const template = await fetch("/__preview/privacy-preferences.html").then(response => response.text());
  document.body.insertAdjacentHTML("beforeend", template);

  const banner = document.querySelector(".cky-consent-container");
  const modal = document.querySelector(".cky-modal");
  const backdrop = document.querySelector(".cky-overlay");
  const choice = modal.querySelector('input[type="checkbox"]');
  const tag = name => document.querySelector('[data-cky-tag="' + name + '"]');
  const storageKey = "zipline-preview-privacy";
  let saved;
  try { saved = JSON.parse(localStorage.getItem(storageKey)); } catch { /* Storage can be disabled. */ }
  let returnFocus;
  let timer;
  let fromFooter = false;
  function persist(value) {
    saved = { optOut: value };
    try { localStorage.setItem(storageKey, JSON.stringify(saved)); } catch { /* Keep the in-memory choice. */ }
  }
  function showBanner(visible) {
    banner.classList.toggle("cky-hide", !visible);
  }
  function closePanel() {
    clearInterval(timer);
    modal.classList.remove("cky-modal-open");
    modal.setAttribute("aria-hidden", "true");
    modal.inert = true;
    backdrop.classList.add("cky-hide");
    showBanner(!saved && !fromFooter);
    returnFocus?.focus({preventScroll:true});
  }
  function openPanel(launcher, footer) {
    fromFooter = footer;
    returnFocus = launcher;
    choice.checked = saved?.optOut ?? !!navigator.globalPrivacyControl;
    showBanner(false);
    backdrop.classList.remove("cky-hide");
    modal.inert = false;
    modal.classList.add("cky-modal-open");
    modal.setAttribute("aria-hidden", "false");
    tag("optout-success").classList.add("cky-hide");
    tag("optout-close").focus({preventScroll:true});
  }
  modal.inert = true;
  showBanner(!saved);
  tag("close-button").addEventListener("click", () => {persist(saved?.optOut ?? !!navigator.globalPrivacyControl);showBanner(false);});
  tag("donotsell-button").addEventListener("click", event => openPanel(event.currentTarget, false));
  tag("optout-close").addEventListener("click", closePanel);
  tag("optout-cancel-button").addEventListener("click", closePanel);
  backdrop.addEventListener("click", closePanel);
  tag("optout-confirm-button").addEventListener("click", () => {
    persist(choice.checked);
    if (!choice.checked) return closePanel();
    const number = modal.querySelector("#ckyCountdownTimer");
    let seconds = 3;
    number.textContent = seconds;
    tag("optout-success").classList.remove("cky-hide");
    clearInterval(timer);
    timer = setInterval(() => {
      seconds -= 1;
      number.textContent = seconds;
      if (!seconds) closePanel();
    }, 1000);
  });
  document.addEventListener("click", event => {
    const target = event.target.closest?.(".cky-banner-element");
    if (target) openPanel(target, true);
  });
  document.addEventListener("keydown", event => {
    if (!modal.classList.contains("cky-modal-open")) return;
    if (event.key === "Escape") return closePanel();
    if (event.key !== "Tab") return;
    const buttons = [...modal.querySelectorAll("button,input,a[href]")].filter(el=>el.getClientRects().length);
    const first = buttons[0], last = buttons[buttons.length - 1];
    if (event.shiftKey && document.activeElement === first) {event.preventDefault(); last?.focus();}
    else if (!event.shiftKey && document.activeElement === last) {event.preventDefault(); first?.focus();}
  });
})();

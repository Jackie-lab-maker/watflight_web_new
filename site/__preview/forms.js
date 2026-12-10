/* The two hosted forms use their public field markup and local validation. */
(() => {
  const names = {
    "6f322e97-f108-455e-89a9-33fba41eaf4f": "partner",
    "3ef24a00-6858-4772-8ad9-55d2fc11ceff": "privacy-request",
  };
  window.hbspt = { forms: { async create({target, formId, onFormReady}) {
    const parent = document.querySelector(target);
    const name = names[formId];
    if (!parent || !name) return;
    const base = "/__preview/" + name + "-form";
    if (!document.querySelector('link[href="' + base + '.css"]')) {
      const styles = document.createElement("link");
      styles.rel = "stylesheet";
      styles.href = base + ".css";
      document.head.append(styles);
    }
    const fields = await fetch(base + ".html").then(response => response.text());
    if (!parent.isConnected) return;
    parent.innerHTML = fields;
    onFormReady?.(parent.querySelector("form"));
  } } };
})();

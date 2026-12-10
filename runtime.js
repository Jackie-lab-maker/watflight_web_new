/* Local equivalents of the two read-only CMS actions used by the published UI. */
(() => {
  let catalog;
  function readCatalog() {
    if (!catalog) {
      catalog = fetch("/__preview/articles.json")
        .then(response => response.json())
        .catch(error => {
          catalog = undefined;
          throw error;
        });
    }
    return catalog;
  }

  function paginate(articles, page, size) {
    const start = Math.max(0, (Number(page) || 1) - 1) * size;
    return { articles: articles.slice(start, start + size), hasMore: start + size < articles.length };
  }

  window.WatflightPreview = {
    alignDates(cards) {
      const normalize = title => title?.trim().replace(/\s+/g, " ");
      const byLink = new Map(cards.map(([href, , date]) => [href, date]));
      const byTitle = new Map(cards.map(([, title, date]) => [normalize(title), date]));
      document.querySelectorAll("main time").forEach(label => {
        if (!/^\d{2}\.\d{2}\.\d{2}$/.test(label.textContent)) return;
        const href = label.closest("a[href]")?.getAttribute("href");
        const card = label.closest(".FIJ1xq_media-card");
        const title = card?.querySelector("h3, h2")?.textContent;
        const timestamp = byLink.get(href) || byTitle.get(normalize(title));
        if (!timestamp) return;
        const date = new Date(timestamp);
        const month = String(date.getMonth() + 1).padStart(2, "0");
        const day = String(date.getDate()).padStart(2, "0");
        label.textContent = [month, day, String(date.getFullYear()).slice(-2)].join(".");
      });
    },
    async fetchStoriesPage({ tab, page, filter = "", query = "" }) {
      const data = await readCatalog();
      const entries = data[tab] || [];
      const needle = query.trim().toLowerCase();
      const filtered = entries.filter(article => {
        const fields = [article.topicSlugs, article.industrySlugs, article.assetType, article.categories,
          article.topic, article.industry, article.category, article.mediaType].flat().filter(Boolean);
        const matchesFilter = !filter || fields.some(field =>
          typeof field === "string" ? field === filter : [field.value, field.slug, field.name].includes(filter));
        return matchesFilter && (!needle || [article.title, article.searchText, article.excerpt, article.description]
          .some(text => typeof text === "string" && text.toLowerCase().includes(needle)));
      });
      return paginate(filtered, page, data.sizes?.[tab] || 12);
    },
    async fetchImpactStoriesPage(page) {
      const data = await readCatalog();
      return paginate(data.impact || [], page, data.sizes?.impact || 6);
    },
  };

  // Absolute editorial links to other pages of this site stay in the local edition.
  document.addEventListener("click", event => {
    const link = event.target.closest?.("a[href]");
    if (!link) return;
    const dest = new URL(link.href, location.href);
    if (["www.zipline.com", "zipline.com"].includes(dest.hostname) && !link.hasAttribute("data-live-site")) {
      link.href = dest.pathname + dest.search + dest.hash;
    }
  }, true);

  // Real contact messages, partnership enquiries and applications belong on the
  // operator's live site. Entered values are never copied to the live destination.
  function openLiveFormNotice() {
    let notice = document.querySelector("#preview-submission");
    if (!notice) {
      notice = document.createElement("dialog");
      notice.id = "preview-submission";
      notice.setAttribute("aria-labelledby", "preview-submission-title");
      notice.style.cssText = "max-width:min(27rem,90vw);padding:2rem;border:0;border-radius:12px;background:#f6f3e9;color:#181916;font:inherit";
      const title = document.createElement("h2");
      title.id = "preview-submission-title";
      title.textContent = "Continue on Zipline";
      title.style.cssText = "font-family:inherit;font-size:1.45rem;font-weight:600;line-height:1.2;margin:0 0 .75rem";
      const message = document.createElement("p");
      message.textContent = "This is a local preview. Use Zipline’s live form to send your information.";
      const link = document.createElement("a");
      link.href = "https://www.zipline.com" + location.pathname;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.dataset.liveSite = "";
      link.textContent = "Open live form ↗";
      link.style.cssText = "display:inline-block;margin:1rem 1rem 0 0;text-decoration:underline";
      const close = document.createElement("button");
      close.type = "button";
      close.textContent = "Close";
      close.addEventListener("click", () => notice.close());
      notice.append(title, message, link, close);
      document.body.append(notice);
    }
    if (!notice.open) notice.showModal();
  }

  window.WatflightPreview.submitContact = async () => {
    openLiveFormNotice();
    return new Response(JSON.stringify({error:"Use the live form to send your message."}), {
      status: 409, headers: {"Content-Type":"application/json"},
    });
  };

  document.addEventListener("submit", event => {
    if (!["/partner", "/privacy-request"].includes(location.pathname.replace(/\/$/, ""))) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    openLiveFormNotice();
  }, true);
})();

import {
  collection,
  doc,
  FALLBACK_DATA,
  getDb,
  getDoc,
  getDocs,
  isFirebaseConfigured,
  orderBy,
  query,
} from "./firebase-config.js";

function initNavigation() {
  const toggle = document.getElementById("nav-toggle");
  const nav = document.getElementById("primary-nav");
  if (!toggle || !nav) return;

  toggle.addEventListener("click", () => {
    const isOpen = nav.classList.toggle("is-open");
    toggle.setAttribute("aria-expanded", String(isOpen));
  });

  nav.querySelectorAll("a").forEach((link) => {
    link.addEventListener("click", () => {
      nav.classList.remove("is-open");
      toggle.setAttribute("aria-expanded", "false");
    });
  });
}

function updateCountdown(isoDate) {
  const el = document.getElementById("hero-countdown");
  if (!el || !isoDate) return;

  const target = new Date(isoDate);
  if (Number.isNaN(target.getTime())) return;

  const diffMs = target.getTime() - Date.now();
  const days = Math.ceil(diffMs / (1000 * 60 * 60 * 24));

  if (days > 1) {
    el.textContent = `${days} days until we say "I do"`;
  } else if (days === 1) {
    el.textContent = "Tomorrow is wedding day!";
  } else if (days === 0) {
    el.textContent = "Today is wedding day!";
  } else {
    el.textContent = "Married in the Colorado Rockies";
  }
}

function applySiteConfig(site) {
  if (!site) return;
  const coupleEl = document.getElementById("hero-couple");
  const dateEl = document.getElementById("hero-date");
  const locEl = document.getElementById("hero-location");
  const venueLinkEl = document.getElementById("hero-venue-link");
  const rsvpNoteEl = document.getElementById("rsvp-deadline-note");

  if (coupleEl && site.coupleNames) coupleEl.textContent = site.coupleNames;
  if (dateEl && site.weddingDateDisplay) dateEl.textContent = site.weddingDateDisplay;
  if (locEl && site.locationDisplay) locEl.textContent = site.locationDisplay;
  if (venueLinkEl && site.venueName && site.venueAddress) {
    venueLinkEl.textContent = `${site.venueName} — ${site.venueAddress}`;
    if (site.venueUrl && /^https?:\/\//i.test(site.venueUrl)) {
      venueLinkEl.href = site.venueUrl;
    }
  }
  if (rsvpNoteEl && site.rsvpDeadlineDisplay) {
    rsvpNoteEl.textContent = `Kindly reply by ${site.rsvpDeadlineDisplay} using the household access code printed on your invitation.`;
  }
  updateCountdown(site.weddingDateIso);
}

function renderSchedule(events) {
  const container = document.getElementById("schedule-list");
  if (!container) return;
  container.textContent = "";

  if (!events.length) {
    const empty = document.createElement("p");
    empty.className = "loading-state";
    empty.textContent = "Weekend schedule details coming soon.";
    container.appendChild(empty);
    return;
  }

  for (const item of events) {
    const card = document.createElement("article");
    card.className = "card";

    if (item.day) {
      const day = document.createElement("p");
      day.className = "event-day";
      day.textContent = item.day;
      card.appendChild(day);
    }

    const title = document.createElement("h3");
    title.className = "event-title";
    title.textContent = item.title || "";
    card.appendChild(title);

    if (item.time) {
      const time = document.createElement("p");
      time.className = "event-time";
      time.textContent = item.time;
      card.appendChild(time);
    }

    if (item.venue) {
      const venue = document.createElement("p");
      venue.className = "event-venue";
      venue.textContent = item.venue;
      card.appendChild(venue);
    }

    if (item.description) {
      const desc = document.createElement("p");
      desc.className = "event-desc";
      desc.textContent = item.description;
      card.appendChild(desc);
    }

    if (item.attire) {
      const attire = document.createElement("span");
      attire.className = "attire-tag";
      attire.textContent = item.attire;
      card.appendChild(attire);
    }

    container.appendChild(card);
  }
}

function renderTravel(items) {
  const container = document.getElementById("travel-list");
  if (!container) return;
  container.textContent = "";

  if (!items.length) {
    const empty = document.createElement("p");
    empty.className = "loading-state";
    empty.textContent = "Travel and lodging recommendations coming soon.";
    container.appendChild(empty);
    return;
  }

  for (const item of items) {
    const card = document.createElement("article");
    card.className = "card";

    const title = document.createElement("h3");
    title.className = "travel-title";
    title.textContent = item.title || "";
    card.appendChild(title);

    if (item.description) {
      const desc = document.createElement("p");
      desc.className = "travel-desc";
      desc.textContent = item.description;
      card.appendChild(desc);
    }

    if (item.linkUrl && item.linkLabel && /^(https?:\/\/|#)/i.test(item.linkUrl)) {
      const link = document.createElement("a");
      link.className = "travel-link";
      link.href = item.linkUrl;
      link.textContent = item.linkLabel;
      if (/^https?:\/\//i.test(item.linkUrl)) {
        link.target = "_blank";
        link.rel = "noopener noreferrer";
      }
      card.appendChild(link);
    }

    container.appendChild(card);
  }
}

function renderFaqs(faqs) {
  const container = document.getElementById("faq-list");
  if (!container) return;
  container.textContent = "";

  if (!faqs.length) {
    const empty = document.createElement("p");
    empty.className = "loading-state";
    empty.textContent = "FAQs coming soon.";
    container.appendChild(empty);
    return;
  }

  faqs.forEach((item, index) => {
    const details = document.createElement("details");
    details.className = "faq-item";
    if (index === 0) details.open = true;

    const summary = document.createElement("summary");
    summary.textContent = item.question || "";
    details.appendChild(summary);

    const answer = document.createElement("p");
    answer.className = "faq-answer";
    answer.textContent = item.answer || "";
    details.appendChild(answer);

    container.appendChild(details);
  });
}

async function hydratePublicContent() {
  const banner = document.getElementById("setup-banner");
  if (!isFirebaseConfigured) {
    if (banner) banner.hidden = false;
    applySiteConfig(FALLBACK_DATA.site);
    renderSchedule(FALLBACK_DATA.events);
    renderTravel(FALLBACK_DATA.travel);
    renderFaqs(FALLBACK_DATA.faqs);
    return;
  }

  const db = getDb();
  try {
    const [siteSnap, eventsSnap, travelSnap, faqsSnap] = await Promise.all([
      getDoc(doc(db, "config", "site")),
      getDocs(query(collection(db, "events"), orderBy("order", "asc"))),
      getDocs(query(collection(db, "travel"), orderBy("order", "asc"))),
      getDocs(query(collection(db, "faqs"), orderBy("order", "asc"))),
    ]);

    applySiteConfig(siteSnap.exists() ? siteSnap.data() : FALLBACK_DATA.site);
    renderSchedule(eventsSnap.docs.map((d) => d.data()));
    renderTravel(travelSnap.docs.map((d) => d.data()));
    renderFaqs(faqsSnap.docs.map((d) => d.data()));
  } catch (err) {
    console.error("Failed to load public wedding content from Firestore:", err);
    applySiteConfig(FALLBACK_DATA.site);
    renderSchedule([]);
    renderTravel([]);
    renderFaqs([]);
  }
}

initNavigation();
hydratePublicContent();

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

let allTables = [];
let seatingPublished = true;

const searchInput = document.getElementById("seating-search");
const clearBtn = document.getElementById("seating-clear-btn");
const matchCountEl = document.getElementById("seating-match-count");
const gridEl = document.getElementById("seating-grid");

function renderTables(rawQuery = "") {
  if (!gridEl) return;
  gridEl.textContent = "";

  if (!seatingPublished) {
    const notice = document.createElement("p");
    notice.className = "loading-state";
    notice.textContent =
      "Table assignments will be published in August 2027 once all RSVPs are in.";
    gridEl.appendChild(notice);
    if (matchCountEl) matchCountEl.textContent = "";
    return;
  }

  if (!allTables.length) {
    const empty = document.createElement("p");
    empty.className = "loading-state";
    empty.textContent = "Seating chart assignments will appear here closer to wedding weekend.";
    gridEl.appendChild(empty);
    if (matchCountEl) matchCountEl.textContent = "";
    return;
  }

  const term = rawQuery.trim().toLowerCase();
  let matchedGuests = 0;
  let visibleTables = 0;

  for (const table of allTables) {
    const tableLabel = `table ${table.tableNumber ?? ""} ${table.tableName ?? ""}`.toLowerCase();
    const tableMatches = term.length > 0 && tableLabel.includes(term);
    const guests = Array.isArray(table.guests) ? table.guests : [];

    const matchingGuestsInTable = guests.filter((g) =>
      String(g.name || "").toLowerCase().includes(term)
    );

    if (term.length > 0 && !tableMatches && matchingGuestsInTable.length === 0) {
      continue;
    }

    visibleTables += 1;
    if (term.length > 0) {
      matchedGuests += tableMatches ? guests.length : matchingGuestsInTable.length;
    }

    const card = document.createElement("article");
    card.className = "card";

    const header = document.createElement("div");
    header.className = "table-card-header";

    const titleWrap = document.createElement("div");
    const numEl = document.createElement("div");
    numEl.className = "table-number";
    numEl.textContent = `Table ${table.tableNumber ?? ""}`;

    const nameEl = document.createElement("h3");
    nameEl.className = "table-title";
    nameEl.textContent = table.tableName || `Table ${table.tableNumber ?? ""}`;

    titleWrap.appendChild(numEl);
    titleWrap.appendChild(nameEl);
    header.appendChild(titleWrap);
    card.appendChild(header);

    const ul = document.createElement("ul");
    ul.className = "guest-list";

    for (const guest of guests) {
      const li = document.createElement("li");
      const isDirectGuestMatch =
        term.length > 0 && String(guest.name || "").toLowerCase().includes(term);
      li.className = isDirectGuestMatch ? "guest-item is-match" : "guest-item";

      const nameSpan = document.createElement("span");
      nameSpan.textContent = guest.name || "";
      li.appendChild(nameSpan);

      if (guest.seatNote) {
        const noteSpan = document.createElement("span");
        noteSpan.className = "guest-note";
        noteSpan.textContent = guest.seatNote;
        li.appendChild(noteSpan);
      }

      ul.appendChild(li);
    }

    card.appendChild(ul);
    gridEl.appendChild(card);
  }

  if (visibleTables === 0) {
    const noMatch = document.createElement("p");
    noMatch.className = "loading-state";
    noMatch.textContent = `No guest or table matched "${rawQuery.trim()}".`;
    gridEl.appendChild(noMatch);
  }

  if (matchCountEl) {
    if (!term) {
      const totalSeated = allTables.reduce(
        (sum, t) => sum + (Array.isArray(t.guests) ? t.guests.length : 0),
        0
      );
      matchCountEl.textContent = `${allTables.length} tables • ${totalSeated} seated guests`;
    } else {
      matchCountEl.textContent = `Showing ${visibleTables} table${visibleTables === 1 ? "" : "s"} (${matchedGuests} matching seat${matchedGuests === 1 ? "" : "s"})`;
    }
  }
}

async function hydrateSeating() {
  if (!isFirebaseConfigured) {
    seatingPublished = FALLBACK_DATA.site.seatingPublished !== false;
    allTables = FALLBACK_DATA.seating;
    renderTables();
    return;
  }

  const db = getDb();
  try {
    const [siteSnap, seatingSnap] = await Promise.all([
      getDoc(doc(db, "config", "site")),
      getDocs(query(collection(db, "seating"), orderBy("tableNumber", "asc"))),
    ]);

    if (siteSnap.exists() && siteSnap.data().seatingPublished === false) {
      seatingPublished = false;
    }
    allTables = seatingSnap.docs.map((d) => d.data());
    renderTables();
  } catch (err) {
    console.error("Failed to load seating chart:", err);
    allTables = [];
    renderTables();
  }
}

if (searchInput) {
  searchInput.addEventListener("input", () => {
    const val = searchInput.value;
    if (clearBtn) clearBtn.hidden = val.length === 0;
    renderTables(val);
  });
}

if (clearBtn && searchInput) {
  clearBtn.addEventListener("click", () => {
    searchInput.value = "";
    clearBtn.hidden = true;
    renderTables("");
    searchInput.focus();
  });
}

hydrateSeating();

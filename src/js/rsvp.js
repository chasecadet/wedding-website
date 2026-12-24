import {
  doc,
  getDb,
  getDoc,
  isFirebaseConfigured,
  serverTimestamp,
  updateDoc,
} from "./firebase-config.js";

const CODE_REGEX = /^[A-Z0-9-]{4,24}$/;

const MEAL_OPTIONS = [
  { value: "short_rib", label: "Braised Beef Short Rib (GF)" },
  { value: "salmon", label: "Cedar-Plank Wild Salmon" },
  { value: "risotto", label: "Wild Mushroom & Truffle Risotto (V/GF)" },
  { value: "kids", label: "Children's Plate" },
];

// Preview household available only before Firebase Web SDK keys are configured
const DEMO_HOUSEHOLD = {
  code: "DEMO-PREVIEW",
  partyName: "Sample Household (Preview)",
  maxGuests: 2,
  locked: false,
  invitedMembers: ["Sample Guest One", "Sample Guest Two"],
  attendingMembers: ["Sample Guest One", "Sample Guest Two"],
  mealChoices: {
    "Sample Guest One": "short_rib",
    "Sample Guest Two": "salmon",
  },
  dietaryNotes: "",
  songRequest: "",
  email: "",
  message: "",
  responded: false,
};

let activeCode = null;
let activeParty = null;

const lookupForm = document.getElementById("rsvp-lookup-form");
const codeInput = document.getElementById("rsvp-code-input");
const lookupBtn = document.getElementById("rsvp-lookup-btn");
const lookupFeedback = document.getElementById("rsvp-lookup-feedback");

const partyForm = document.getElementById("rsvp-party-form");
const partyNameEl = document.getElementById("rsvp-party-name");
const changeCodeBtn = document.getElementById("rsvp-change-code-btn");
const statusBanner = document.getElementById("rsvp-status-banner");
const fieldset = document.getElementById("rsvp-fieldset");
const membersListEl = document.getElementById("rsvp-members-list");
const dietaryInput = document.getElementById("rsvp-dietary");
const emailInput = document.getElementById("rsvp-email");
const songInput = document.getElementById("rsvp-song");
const messageInput = document.getElementById("rsvp-message");
const submitBtn = document.getElementById("rsvp-submit-btn");
const submitFeedback = document.getElementById("rsvp-submit-feedback");

function showFeedback(el, message, type = "error") {
  if (!el) return;
  el.textContent = message;
  el.className = `form-feedback ${type === "success" ? "is-success" : "is-error"}`;
  el.hidden = false;
}

function hideFeedback(el) {
  if (!el) return;
  el.hidden = true;
  el.textContent = "";
}

function normalizeCode(raw) {
  return String(raw || "").trim().toUpperCase();
}

function renderMembersCheckboxes(party) {
  membersListEl.textContent = "";
  const attendingSet = new Set(Array.isArray(party.attendingMembers) ? party.attendingMembers : []);
  const meals = party.mealChoices && typeof party.mealChoices === "object" ? party.mealChoices : {};

  (party.invitedMembers || []).forEach((memberName, idx) => {
    const row = document.createElement("div");
    row.className = "member-row";

    const label = document.createElement("label");
    label.className = "member-check-label";

    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.name = "attendingMember";
    checkbox.value = memberName;
    checkbox.checked = party.responded ? attendingSet.has(memberName) : true;
    checkbox.id = `member-check-${idx}`;

    const nameSpan = document.createElement("span");
    nameSpan.textContent = memberName;

    label.appendChild(checkbox);
    label.appendChild(nameSpan);

    const mealWrap = document.createElement("div");
    mealWrap.className = "member-meal-wrap";

    const mealSelect = document.createElement("select");
    mealSelect.dataset.member = memberName;
    mealSelect.setAttribute("aria-label", `Entrée selection for ${memberName}`);

    for (const opt of MEAL_OPTIONS) {
      const optionEl = document.createElement("option");
      optionEl.value = opt.value;
      optionEl.textContent = opt.label;
      if (meals[memberName] === opt.value) {
        optionEl.selected = true;
      }
      mealSelect.appendChild(optionEl);
    }

    const syncMealVisibility = () => {
      mealWrap.hidden = !checkbox.checked;
      mealSelect.disabled = !checkbox.checked || Boolean(party.locked);
    };
    checkbox.addEventListener("change", syncMealVisibility);
    syncMealVisibility();

    mealWrap.appendChild(mealSelect);
    row.appendChild(label);
    row.appendChild(mealWrap);
    membersListEl.appendChild(row);
  });
}

function showPartyForm(code, party) {
  activeCode = code;
  activeParty = party;

  partyNameEl.textContent = party.partyName || "Invited Guests";
  dietaryInput.value = party.dietaryNotes || "";
  emailInput.value = party.email || "";
  songInput.value = party.songRequest || "";
  messageInput.value = party.message || "";

  renderMembersCheckboxes(party);

  if (party.locked) {
    statusBanner.textContent =
      "RSVPs are now locked as we finalize counts with our caterer. Please reach out to Chase or Ashley directly for changes.";
    statusBanner.hidden = false;
    fieldset.disabled = true;
    submitBtn.hidden = true;
  } else {
    fieldset.disabled = false;
    submitBtn.hidden = false;
    if (party.responded) {
      const count = Array.isArray(party.attendingMembers) ? party.attendingMembers.length : 0;
      statusBanner.textContent =
        count > 0
          ? `RSVP on file: ${count} guest${count === 1 ? "" : "s"} attending. You may update your response below anytime before the deadline.`
          : "RSVP on file: Declined with regrets. You may update your response below if plans change.";
      statusBanner.hidden = false;
    } else {
      statusBanner.hidden = true;
    }
  }

  hideFeedback(submitFeedback);
  lookupForm.hidden = true;
  partyForm.hidden = false;
}

async function handleLookup(event) {
  if (event) event.preventDefault();
  hideFeedback(lookupFeedback);

  const code = normalizeCode(codeInput.value);
  codeInput.value = code;

  if (!CODE_REGEX.test(code)) {
    showFeedback(
      lookupFeedback,
      "Please enter a valid invitation code (letters, numbers, and hyphens)."
    );
    return;
  }

  if (!isFirebaseConfigured) {
    if (code === DEMO_HOUSEHOLD.code) {
      showPartyForm(code, structuredClone(DEMO_HOUSEHOLD));
    } else {
      showFeedback(
        lookupFeedback,
        "Preview mode is active. Try demo code DEMO-PREVIEW, or configure Firebase variables for live lookups."
      );
    }
    return;
  }

  lookupBtn.disabled = true;
  lookupBtn.textContent = "Looking up…";

  try {
    const db = getDb();
    const snap = await getDoc(doc(db, "rsvps", code));
    if (!snap.exists()) {
      showFeedback(
        lookupFeedback,
        "We couldn't find that invitation code. Double-check the spelling on your RSVP card (including any hyphen)."
      );
      return;
    }
    showPartyForm(code, snap.data());
  } catch (err) {
    console.error("RSVP lookup failed:", err);
    showFeedback(
      lookupFeedback,
      "Unable to look up your invitation right now. Please check your connection and try again."
    );
  } finally {
    lookupBtn.disabled = false;
    lookupBtn.textContent = "Find Invitation";
  }
}

async function handlePartySubmit(event) {
  event.preventDefault();
  hideFeedback(submitFeedback);
  if (!activeCode || !activeParty || activeParty.locked) return;

  const checkedBoxes = Array.from(
    membersListEl.querySelectorAll('input[name="attendingMember"]:checked')
  );
  const attendingMembers = checkedBoxes.map((cb) => cb.value);

  const mealChoices = {};
  for (const memberName of attendingMembers) {
    const select = membersListEl.querySelector(
      `select[data-member="${CSS.escape(memberName)}"]`
    );
    if (select && select.value) {
      mealChoices[memberName] = select.value;
    }
  }

  const payload = {
    code: activeParty.code,
    partyName: activeParty.partyName,
    maxGuests: activeParty.maxGuests,
    locked: activeParty.locked,
    invitedMembers: activeParty.invitedMembers,
    attendingMembers,
    mealChoices,
    dietaryNotes: dietaryInput.value.trim().slice(0, 500),
    songRequest: songInput.value.trim().slice(0, 200),
    email: emailInput.value.trim().slice(0, 254),
    message: messageInput.value.trim().slice(0, 1000),
    responded: true,
    updatedAt: isFirebaseConfigured ? serverTimestamp() : new Date().toISOString(),
  };

  if (!isFirebaseConfigured) {
    activeParty = { ...payload };
    showPartyForm(activeCode, activeParty);
    showFeedback(
      submitFeedback,
      "Preview RSVP saved locally! Connect src/js/firebase-config.js to persist responses to Firestore.",
      "success"
    );
    return;
  }

  submitBtn.disabled = true;
  submitBtn.textContent = "Saving RSVP…";

  try {
    const db = getDb();
    await updateDoc(doc(db, "rsvps", activeCode), payload);
    activeParty = { ...activeParty, ...payload };
    showPartyForm(activeCode, activeParty);
    const summaryMsg =
      attendingMembers.length > 0
        ? `Thank you! Your RSVP is confirmed for ${attendingMembers.join(", ")}.`
        : "Thank you for letting us know. We'll miss celebrating with you!";
    showFeedback(submitFeedback, summaryMsg, "success");
  } catch (err) {
    console.error("RSVP update failed:", err);
    showFeedback(
      submitFeedback,
      "We couldn't save your RSVP. Please verify all fields and try again."
    );
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Save RSVP";
  }
}

if (lookupForm) {
  lookupForm.addEventListener("submit", handleLookup);
}

if (partyForm) {
  partyForm.addEventListener("submit", handlePartySubmit);
}

if (changeCodeBtn) {
  changeCodeBtn.addEventListener("click", () => {
    activeCode = null;
    activeParty = null;
    partyForm.hidden = true;
    lookupForm.hidden = false;
    hideFeedback(lookupFeedback);
    codeInput.focus();
  });
}

// Support QR-code invitation links such as https://chaseandashley.wedding/?code=<INVITE_CODE>#rsvp
const urlCode = new URLSearchParams(window.location.search).get("code");
if (urlCode && codeInput) {
  codeInput.value = normalizeCode(urlCode);
  handleLookup();
}

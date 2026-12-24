// Firebase Web SDK configuration placeholders.
// No GCP project IDs or API keys are stored in git; GitHub Actions injects public Web SDK
// identifiers at build time from repository variables, and all access is enforced server-side
// by firestore/firestore.rules.

import { initializeApp } from "https://www.gstatic.com/firebasejs/11.1.0/firebase-app.js";
import {
  collection,
  doc,
  getDoc,
  getDocs,
  getFirestore,
  orderBy,
  query,
  serverTimestamp,
  updateDoc,
} from "https://www.gstatic.com/firebasejs/11.1.0/firebase-firestore.js";

export const firebaseConfig = {
  apiKey: "__FIREBASE_API_KEY__",
  authDomain: "__FIREBASE_PROJECT_ID__.firebaseapp.com",
  projectId: "__FIREBASE_PROJECT_ID__",
  storageBucket: "__FIREBASE_PROJECT_ID__.firebasestorage.app",
  messagingSenderId: "__FIREBASE_MESSAGING_SENDER_ID__",
  appId: "__FIREBASE_APP_ID__",
};

export const isFirebaseConfigured =
  Boolean(firebaseConfig.apiKey) &&
  !firebaseConfig.apiKey.startsWith("__FIREBASE_") &&
  Boolean(firebaseConfig.projectId) &&
  !firebaseConfig.projectId.startsWith("__FIREBASE_") &&
  Boolean(firebaseConfig.appId) &&
  !firebaseConfig.appId.startsWith("__FIREBASE_");

let firestoreInstance = null;

export function getDb() {
  if (!isFirebaseConfigured) {
    return null;
  }
  if (!firestoreInstance) {
    const app = initializeApp(firebaseConfig);
    firestoreInstance = getFirestore(app);
  }
  return firestoreInstance;
}

export {
  collection,
  doc,
  getDoc,
  getDocs,
  orderBy,
  query,
  serverTimestamp,
  updateDoc,
};

// Local preview fallback used only before Firebase Web SDK identifiers are injected
export const FALLBACK_DATA = {
  site: {
    coupleNames: "Chase & Ashley",
    weddingDateDisplay: "Saturday, September 18, 2027",
    weddingDateIso: "2027-09-18T16:00:00-06:00",
    locationDisplay: "Colorado Rockies",
    rsvpDeadlineDisplay: "August 1, 2027",
    seatingPublished: true,
  },
  events: [
    {
      order: 1,
      day: "Friday, September 17",
      title: "Welcome Drinks by the Creek",
      time: "7:00 PM – 9:30 PM",
      venue: "Pine Creek Terrace",
      description: "Kick off the weekend with craft cocktails, local brews, and wood-fired flatbreads under the string lights.",
      attire: "Mountain Smart Casual",
    },
    {
      order: 2,
      day: "Saturday, September 18",
      title: "Ceremony & Reception",
      time: "4:00 PM – 10:30 PM",
      venue: "Aspen Ridge Overlook & Timber Barn",
      description: "Unplugged outdoor ceremony overlooking the golden aspens, followed by sunset cocktails, dinner, and dancing.",
      attire: "Mountain Cocktail Attire",
    },
    {
      order: 3,
      day: "Sunday, September 19",
      title: "Farewell Coffee & Pastries",
      time: "9:30 AM – 11:30 AM",
      venue: "Lodge Sunroom",
      description: "Drop by before heading down the mountain for espresso, warm cinnamon rolls, and one last hug.",
      attire: "Travel Comfortable",
    },
  ],
  travel: [
    {
      order: 1,
      title: "Flying In",
      description: "Denver International Airport (DEN) is a scenic 1 hr 45 min drive west via I-70. Rental cars and shared mountain shuttles run hourly.",
      linkLabel: "Airport & Shuttle Options",
      linkUrl: "https://www.flydenver.com/",
    },
    {
      order: 2,
      title: "Alpine Lodge Room Block",
      description: "We reserved a block of discounted king and double-queen rooms five minutes from the ceremony meadow. Mention 'Christensen Wedding' by July 15, 2027.",
      linkLabel: "View Lodging Details",
      linkUrl: "#faq",
    },
  ],
  faqs: [
    {
      order: 1,
      question: "What will the weather be like in mid-September?",
      answer: "September is peak golden-aspen season in the Rockies: sunny 68°F afternoons and crisp 42°F evenings. Bring a warm wrap or jacket for sunset.",
    },
    {
      order: 2,
      question: "Can I bring a plus-one or children?",
      answer: "Because our celebration is an intimate ~60-guest gathering, every invited guest in your household appears by name when you enter your RSVP access code.",
    },
    {
      order: 3,
      question: "Tips for adjusting to mountain altitude?",
      answer: "Our venue sits around 8,200 feet. Drink plenty of extra water starting the day before travel and take it easy on your first glass of wine!",
    },
  ],
  seating: [
    {
      tableNumber: 1,
      tableName: "Sweetheart Table",
      capacity: 2,
      guests: [{ name: "Chase" }, { name: "Ashley" }],
    },
    {
      tableNumber: 2,
      tableName: "Maroon Bells",
      capacity: 8,
      guests: [
        { name: "Sample Guest A" },
        { name: "Sample Guest B" },
      ],
    },
  ],
};

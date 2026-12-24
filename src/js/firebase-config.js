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
    weddingDateDisplay: "Tuesday, September 14, 2027",
    weddingDateIso: "2027-09-14T16:00:00-06:00",
    locationDisplay: "Estes Park, Colorado",
    venueName: "Black Canyon Inn",
    venueAddress: "800 MacGregor Ave, Estes Park, CO 80517",
    venueUrl: "https://blackcanyoninn.com/",
    rsvpDeadlineDisplay: "August 1, 2027",
    seatingPublished: false,
  },
  events: [
    {
      order: 1,
      day: "Monday, September 13, 2027",
      title: "Welcome Drinks in Estes Park",
      time: "6:30 PM – 9:00 PM",
      venue: "Estes Park, CO",
      description: "Arriving Monday evening? Join us for casual welcome drinks and light bites as everyone settles into the mountains.",
      attire: "Mountain Smart Casual",
    },
    {
      order: 2,
      day: "Tuesday, September 14, 2027",
      title: "Ceremony, Cocktails & Reception",
      time: "4:00 PM – 10:00 PM",
      venue: "Black Canyon Inn • 800 MacGregor Ave, Estes Park, CO",
      description: "Outdoor mountain ceremony overlooking Lumpy Ridge and MacGregor Ranch, followed by sunset cocktails, dinner, and dancing on-site at Black Canyon Inn.",
      attire: "Mountain Cocktail Attire",
    },
    {
      order: 3,
      day: "Wednesday, September 15, 2027",
      title: "Farewell Coffee & Morning Send-Off",
      time: "9:30 AM – 11:30 AM",
      venue: "Black Canyon Inn",
      description: "Stop by for fresh espresso and warm pastries before exploring Rocky Mountain National Park or heading back down the canyon.",
      attire: "Travel / Hiking Casual",
    },
  ],
  travel: [
    {
      order: 1,
      title: "Stay On-Site: Black Canyon Inn",
      description: "Our ceremony and reception take place at Black Canyon Inn (800 MacGregor Ave, Estes Park, CO 80517). Guests can stay right on the property in luxury suites or 1-, 2-, and 3-bedroom condos featuring full kitchens, gas fireplaces, and private mountain-view balconies (reservations: 970-586-8113).",
      linkLabel: "Black Canyon Inn Website & Lodging",
      linkUrl: "https://blackcanyoninn.com/",
    },
    {
      order: 2,
      title: "Venue Address & Driving Directions",
      description: "Black Canyon Inn sits on a secluded granite hillside at 800 MacGregor Ave, Estes Park, CO 80517 — less than a mile north of downtown Estes Park and minutes from Rocky Mountain National Park. Complimentary on-site parking is available.",
      linkLabel: "Open 800 MacGregor Ave in Google Maps",
      linkUrl: "https://maps.google.com/?q=Black+Canyon+Inn,+800+MacGregor+Ave,+Estes+Park,+CO+80517",
    },
    {
      order: 3,
      title: "Flying Into Denver (DEN) & Shuttles",
      description: "Denver International Airport (DEN) is roughly 75 miles (1 hr 30 min – 1 hr 45 min) southeast of Estes Park via US-36 W through Boulder and Lyons. Rental cars are available at DEN, and Estes Park Shuttle runs daily door-to-door service straight to Black Canyon Inn.",
      linkLabel: "Estes Park Airport Shuttle",
      linkUrl: "https://www.estesparkshuttle.com/",
    },
    {
      order: 4,
      title: "Additional Estes Park Lodging",
      description: "Prefer a hotel or riverfront cabin in town? Downtown Estes Park is a 3-minute drive (or 15-minute walk) from Black Canyon Inn, with plenty of boutique hotels, lodges, and vacation rentals nearby.",
      linkLabel: "Explore Estes Park Places to Stay",
      linkUrl: "https://www.visitestespark.com/places-to-stay/",
    },
  ],
  faqs: [
    {
      order: 1,
      question: "Where are the ceremony and reception located?",
      answer: "Both the ceremony and reception are on-site at Black Canyon Inn, 800 MacGregor Ave, Estes Park, CO 80517 — no driving between venues required!",
    },
    {
      order: 2,
      question: "What is the weather like in Estes Park in mid-September?",
      answer: "Mid-September is peak golden-aspen and elk-bugling season in Estes Park! Expect sunny 68–72°F afternoons and crisp 40–45°F mountain evenings. Bring a warm layer for sunset.",
    },
    {
      order: 3,
      question: "How high is the elevation at Black Canyon Inn?",
      answer: "Estes Park sits at 7,522 feet above sea level. Start drinking extra water the day before you travel, wear sunscreen during the day, and take it easy on your first mountain cocktail!",
    },
    {
      order: 4,
      question: "Can I bring a plus-one or children?",
      answer: "Because our celebration is an intimate ~60-guest gathering, every invited guest in your household appears by name when you enter your RSVP access code.",
    },
    {
      order: 5,
      question: "How close is Rocky Mountain National Park?",
      answer: "Black Canyon Inn is under 10 minutes from both the Fall River and Beaver Meadows entrances to Rocky Mountain National Park. Note that September typically uses RMNP's Timed Entry Permit system if you plan to hike Bear Lake Road or drive Trail Ridge Road.",
    },
  ],
  seating: [
    {
      tableNumber: 1,
      tableName: "Sweetheart Table",
      capacity: 2,
      guests: [{ name: "Chase" }, { name: "Ashley" }],
    },
  ],
};

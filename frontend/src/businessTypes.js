// Everything that changes with the kind of business: demo cards, wording, and starter questions.

export const DEMO_BUSINESSES = [
  {
    kind: 'kirana', icon: '🛒', label: 'Kirana store', name: 'Sharma Kirana Store',
    blurb: 'Groceries with UPI, cash and udhaar, a Diwali rush, and stock running low.',
  },
  {
    kind: 'pharmacy', icon: '💊', label: 'Medical store', name: 'Sharma Medical Store',
    blurb: 'Monsoon fever spike, chronic-medicine regulars on credit, and stuck sanitizer stock.',
  },
  {
    kind: 'gym', icon: '🏋️', label: 'Gym', name: 'FitZone Gym',
    blurb: 'Memberships, personal training and supplements, with members who owe fees.',
  },
  {
    kind: 'clinic', icon: '🩺', label: 'Clinic', name: "Dr. Mehta's Family Clinic",
    blurb: 'Consultations and lab tests, a dengue-season surge, and closed on Sundays.',
  },
  {
    kind: 'coaching', icon: '📚', label: 'Coaching centre', name: 'Bright Future Coaching',
    blurb: 'JEE, NEET and school batches, fees in the first week, and pending dues.',
  },
  {
    kind: 'salon', icon: '💇', label: 'Salon', name: 'Glamour Unisex Salon',
    blurb: 'Weekend rush, festive and wedding-season makeup, and retail products.',
  },
]

const DEFAULT = {
  dues: 'Udhaar to collect',
  duesShort: 'udhaar',
  people: 'customers',
  topItems: 'Top items this month',
  slowStock: 'Stock not moving',
  suggestions: [
    'Which 5 items made the most money this month?',
    'Sabse zyada udhaar kiska baaki hai?',
    'Compare this month vs last month by category',
    'Which day of the week is busiest?',
    'Pichhle 3 mahine ka total sale kitna tha?',
    'How much did UPI payments grow since June?',
  ],
}

const BY_TYPE = {
  pharmacy: {
    topItems: 'Top medicines this month',
    suggestions: [
      'Which medicines sold the most this month?',
      'Monsoon mein bukhar ki dawaiyon ki bikri kitni badhi?',
      'Which regular customers owe the most?',
      'Which items are about to run out?',
      'Compare sales by category for the last 3 months',
      'Kaunsa din sabse busy rehta hai?',
    ],
  },
  gym: {
    people: 'members',
    dues: 'Pending fees',
    duesShort: 'pending fees',
    topItems: 'Top plans & products',
    slowStock: 'Products not selling',
    suggestions: [
      'Which membership plan brings in the most money?',
      'Kis member ki fees sabse zyada pending hai?',
      'How much did personal training earn this month?',
      'Are supplement sales growing?',
      'Which day of the week do most members pay?',
      'Compare November with October',
    ],
  },
  clinic: {
    people: 'patients',
    dues: 'Pending payments',
    duesShort: 'pending payments',
    topItems: 'Top services this month',
    suggestions: [
      'How many patients came each month?',
      'Monsoon mein dengue test kitne hue?',
      'Which lab tests earn the most?',
      'What is the average bill per patient?',
      'Which weekday is busiest?',
      'Compare consultations vs lab test income',
    ],
  },
  coaching: {
    people: 'students',
    dues: 'Pending fees',
    duesShort: 'pending fees',
    topItems: 'Top courses this month',
    suggestions: [
      'Which course brings in the most fees?',
      'Kis student ki fees sabse zyada baaki hai?',
      'How many new registrations came in June and July?',
      'How much fee was collected each month?',
      'Compare JEE and NEET batch income',
      'What share of fees comes in the first 10 days of the month?',
    ],
  },
  salon: {
    people: 'clients',
    dues: 'Pending payments',
    duesShort: 'pending payments',
    topItems: 'Top services this month',
    slowStock: 'Products not selling',
    suggestions: [
      'Which services earn the most?',
      'Shaadi ke season mein makeup ki bikri kitni badhi?',
      'How busy are weekends compared to weekdays?',
      'Which clients spend the most?',
      'How much do product sales add?',
      'Compare November with September',
    ],
  },
}

export function businessCopy(type) {
  return { ...DEFAULT, ...(BY_TYPE[type] || {}) }
}

export const INCOME_CATEGORIES = ["Sales & services", "Delivery & gig work", "Other income"];

export const EXPENSE_CATEGORIES = [
  "Travel & fuel",
  "Equipment & tools",
  "Software & subscriptions",
  "Materials & stock",
  "Phone & internet",
  "Office & workspace",
  "Insurance",
  "Marketing",
  "Professional fees",
  "Meals while travelling",
  "Other expenses",
];

export const categoriesFor = (type) => (type === "income" ? INCOME_CATEGORIES : EXPENSE_CATEGORIES);

const HINTS = [
  [/\buber\b|taxi|train|fuel|petrol|diesel|shell|\bbp\b|parking|tfl|\bbus\b|rail/i, "Travel & fuel"],
  [/laptop|tool|drill|camera|screwdriver|equipment|screen|keyboard|screwfix|toolstation/i, "Equipment & tools"],
  [/adobe|canva|software|subscription|notion|zoom|app\b|licen[cs]e|hosting|domain/i, "Software & subscriptions"],
  [/timber|paint|stock|material|supplies|wickes|b&q|screws|packag/i, "Materials & stock"],
  [/vodafone|\bee\b|\bo2\b|\bthree\b|phone|broadband|\bbt\b|\bsky\b|internet/i, "Phone & internet"],
  [/rent|desk|cowork|office|stationery|printer|paper/i, "Office & workspace"],
  [/insur/i, "Insurance"],
  [/advert|facebook|google ads|instagram|marketing|flyer|print/i, "Marketing"],
  [/account|solicitor|legal|bookkeep|fee/i, "Professional fees"],
  [/coffee|lunch|meal|cafe|café|costa|pret|greggs/i, "Meals while travelling"],
];

export function guessCategory(text) {
  for (const [re, cat] of HINTS) if (re.test(text || "")) return cat;
  return "Other expenses";
}

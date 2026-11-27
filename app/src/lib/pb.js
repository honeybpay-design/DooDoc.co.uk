import PocketBase from "pocketbase";

const endpoint = import.meta.env.VITE_POCKETBASE_URL || window.location.origin;

export const pb = new PocketBase(endpoint);

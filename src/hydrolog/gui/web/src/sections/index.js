// The sections of the GUI, one line each: `id` (router.js, the sections of the rail) and the
// module whose default export is the section's component (plan D9). The rail shows them in
// the order of SECTION_ORDER; a section not listed here is not shown.

/** @type {Array<{id: string, load: () => Promise<{default: Function}>}>} */
export const SECTIONS = [
  { id: "hydrograph", load: () => import("./hydrograph/index.js") },
  { id: "network", load: () => import("./network/index.js") },
  { id: "statistics", load: () => import("./statistics/index.js") },
  { id: "calculators", load: () => import("./calculators/index.js") },
  { id: "commands", load: () => import("./commands/index.js") },
];

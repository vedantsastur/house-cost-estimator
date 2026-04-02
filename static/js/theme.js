/**
 * Body theme class is set server-side from session; this file is reserved
 * for any client-side theme extensions (e.g. matching chart colors).
 */
document.documentElement.setAttribute(
  "data-bs-theme",
  document.documentElement.getAttribute("data-bs-theme") || "light"
);

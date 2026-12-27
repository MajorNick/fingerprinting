export const maxBytes = 8192;
export const assetPath = /^\/assets\/(?:index-[a-zA-Z0-9_-]+\.(?:js|css)|measure-[a-zA-Z0-9_-]+\.js)$/;
export const headers = {
  "Cache-Control": "no-store",
  "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src data:; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
  "Referrer-Policy": "no-referrer",
  "X-Content-Type-Options": "nosniff",
  "Cross-Origin-Resource-Policy": "same-origin",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
};

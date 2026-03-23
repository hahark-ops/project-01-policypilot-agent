const iconSvg = `
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <rect width="64" height="64" rx="16" fill="#2b7fff" />
  <path
    d="M20 18h16c7.732 0 14 6.268 14 14s-6.268 14-14 14h-6v10h-10V18zm10 18h6a4 4 0 1 0 0-8h-6v8z"
    fill="white"
  />
</svg>
`.trim();

export async function GET() {
  return new Response(iconSvg, {
    headers: {
      "Content-Type": "image/svg+xml",
      "Cache-Control": "public, max-age=31536000, immutable"
    }
  });
}

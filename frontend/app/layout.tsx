import type { Metadata } from "next";
import "./globals.css";

const faviconDataUrl =
  "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='16' fill='%232b7fff'/%3E%3Cpath d='M20 18h16c7.732 0 14 6.268 14 14s-6.268 14-14 14h-6v10h-10V18zm10 18h6a4 4 0 1 0 0-8h-6v8z' fill='white'/%3E%3C/svg%3E";

export const metadata: Metadata = {
  title: "PolicyPilot",
  description:
    "Local-first workplace policy agent with grounded answers, approval-gated actions, and operator evaluation.",
  icons: {
    icon: faviconDataUrl
  }
};

export default function RootLayout({
  children
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <head>
        <link href={faviconDataUrl} rel="icon" type="image/svg+xml" />
        <link href="https://fonts.googleapis.com" rel="preconnect" />
        <link crossOrigin="" href="https://fonts.gstatic.com" rel="preconnect" />
        <link
          href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap"
          rel="stylesheet"
        />
        <link
          href="https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:wght@100..700&display=swap"
          rel="stylesheet"
        />
      </head>
      <body>{children}</body>
    </html>
  );
}

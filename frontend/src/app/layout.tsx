import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Panelify - Local Manga Panel Upscaler & HITL Cropper",
  description: "Extract and upscale comic and manga panels up to 12K resolution",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="h-full antialiased dark">
      <body className="min-h-full flex flex-col bg-zinc-950 text-zinc-100 font-sans">
        {children}
      </body>
    </html>
  );
}

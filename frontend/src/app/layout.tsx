import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "STUDIO// — AI Video Studio",
  description:
    "Personal creator studio for AI video generation, curated visual styles, motion graphics, voiceovers, and MP4 export.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-[#070709] font-sans text-[#f5f5f7] antialiased selection:bg-[#00d4ff] selection:text-[#070709]">
        {children}
      </body>
    </html>
  );
}

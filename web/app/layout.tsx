import type { Metadata } from "next";
import { Nav } from "@/components/Nav";
import "./globals.css";

export const metadata: Metadata = {
  title: "TyreCliff — F1 tyre-degradation forecasting",
  description:
    "Lap-time forecasting, cliff detection and pit-strategy replay on 70 real races (2023–2025).",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Nav />
        <main className="container">{children}</main>
      </body>
    </html>
  );
}
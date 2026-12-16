import "./globals.css";
import type { Metadata, Viewport } from "next";

export const metadata: Metadata = {
  title: "SilentAir", description: "Text over near-ultrasonic sound, laptop to laptop. No Wi-Fi, no Bluetooth.",
  manifest: "/manifest.webmanifest", icons: { icon: "/icon.svg" },
};
export const viewport: Viewport = { themeColor: "#0b0f17" };
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (<html lang="en"><body>{children}</body></html>);
}

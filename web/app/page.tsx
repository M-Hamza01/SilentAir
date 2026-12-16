"use client";
import { useState } from "react";
import Intro from "@/components/Intro";
import AppShell from "@/components/AppShell";

export default function Page() {
  const [intro, setIntro] = useState(true);
  return intro ? <Intro onDone={() => setIntro(false)} /> : <AppShell />;
}

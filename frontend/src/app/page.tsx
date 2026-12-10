"use client";
import { useState } from "react";
import { SessionPanel } from "../features/session/SessionPanel";

export default function HomePage() {
  const [courseId] = useState("demo-course");
  return <main><h1>Интерактивный учебный подкаст</h1><SessionPanel courseId={courseId} /></main>;
}

import type { ReactNode } from "react";
import "./globals.css";

export const metadata = {
  title: "Лоция — интерактивные занятия",
  description: "Персональный учебный подкаст с двумя ведущими",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return <html lang="ru"><body>{children}</body></html>;
}

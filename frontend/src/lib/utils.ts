import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

// Tailwind のクラスをきれいに結合する（shadcn/ui の定番ヘルパー）
export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

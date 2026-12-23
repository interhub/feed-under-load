"use client";

import { useEffect } from "react";
import { startMotion } from "@/motion/core/start";

export function MotionRoot(): null {
  useEffect(() => startMotion(), []);
  return null;
}

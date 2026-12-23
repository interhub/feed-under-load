"use client";

import { useFormStatus } from "react-dom";

export function SubscribeButton() {
  const { pending } = useFormStatus();
  return (
    <button type="submit" className="button" disabled={pending} aria-busy={pending} data-motion="press">
      Подписаться
    </button>
  );
}

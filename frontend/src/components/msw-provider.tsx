"use client";

import { useState, useEffect } from "react";
import type { ReactNode } from "react";

type MswProviderProps = {
  children: ReactNode;
};

const shouldUseMocks = (): boolean =>
  process.env.NODE_ENV === "development" &&
  process.env.NEXT_PUBLIC_USE_MOCKS === "true";

export const MswProvider = ({ children }: MswProviderProps) => {
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!shouldUseMocks()) {
      setReady(true);
      return;
    }

    import("@/mocks/browser").then(({ worker }) => {
      worker.start({ onUnhandledRequest: "bypass" }).then(() => {
        setReady(true);
      });
    });
  }, []);

  if (!ready) {
    return null;
  }

  return <>{children}</>;
};

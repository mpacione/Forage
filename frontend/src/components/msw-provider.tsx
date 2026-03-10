"use client";

import { useState, useEffect } from "react";
import type { ReactNode } from "react";

type MswProviderProps = {
  children: ReactNode;
};

export const MswProvider = ({ children }: MswProviderProps) => {
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (process.env.NODE_ENV !== "development") {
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

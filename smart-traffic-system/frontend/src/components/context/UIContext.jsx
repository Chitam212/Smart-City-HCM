import React, { createContext, useState, useContext } from "react";

const UiContext = createContext();

export function UiProvider({ children }) {
  const [isInfoPanelOpen, setIsInfoPanelOpen] = useState(true);

  const toggleInfoPanel = () => {
    setIsInfoPanelOpen((prev) => !prev);
  };

  const value = {
    isInfoPanelOpen,
    toggleInfoPanel,
  };

  return <UiContext.Provider value={value}>{children}</UiContext.Provider>;
}

export const useUi = () => {
  const context = useContext(UiContext);
  if (context === undefined) {
    throw new Error("useUi must be used within a UiProvider");
  }
  return context;
};

import { createContext, useContext } from "react";

export const DialogContext = createContext(null);

export function useDialogContext() {
  return useContext(DialogContext);
}

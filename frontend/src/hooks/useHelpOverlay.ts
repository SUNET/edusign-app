import { useAppDispatch, useAppSelector } from "init-app/hooks";
import { setActiveId, unsetActiveId } from "slices/Overlay";

/** Shared show/hide logic for help tooltips and popovers. */
export function useHelpOverlay(helpId: string) {
  const dispatch = useAppDispatch();
  const helpEnabled = useAppSelector((state) => state.main.showHelp);
  const active = useAppSelector((state) => state.overlay.active);

  let showHelp: boolean | undefined;
  if (!helpEnabled) showHelp = false;
  else if (active !== "") showHelp = active === helpId;

  const handleToggle = (val: boolean) => {
    dispatch(val ? setActiveId(helpId) : unsetActiveId(helpId));
  };

  return { showHelp, handleToggle };
}

import { useAppDispatch, useAppSelector } from "init-app/hooks";
import { useCallback } from "react";
import { setActiveId, unsetActiveId } from "slices/Overlay";

/**
 * Replaces containers/Overlay (mapStateToProps + mapDispatchToProps).
 * - false: help is turned off globally, or another help item is active
 * - true: this help item is active
 * - undefined: no item is active, so the overlay controls itself
 */
export function useOverlayHelp(helpId: string) {
  const dispatch = useAppDispatch();
  const helpEnabled = useAppSelector((state) => state.main.showHelp);
  const active = useAppSelector((state) => state.overlay.active);

  let showHelp: boolean | undefined;
  if (!helpEnabled) {
    showHelp = false;
  } else if (active !== "") {
    showHelp = helpId === active;
  }

  const handleToggleOverlay = useCallback(
    (val: boolean) => {
      if (val && active !== helpId) {
        dispatch(setActiveId(helpId));
      } else if (!val && active === helpId) {
        dispatch(unsetActiveId(helpId));
      }
    },
    [dispatch, helpId, active],
  );

  return { showHelp, handleToggleOverlay };
}

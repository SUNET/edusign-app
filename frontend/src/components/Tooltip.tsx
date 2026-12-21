import React from "react";
import BOverlayTrigger, {
  OverlayTriggerProps,
} from "react-bootstrap/OverlayTrigger";
import BTooltip from "react-bootstrap/Tooltip";
import { useOverlayHelp } from "hooks/useOverlayHelp";

type TooltipProps = Omit<
  OverlayTriggerProps,
  "overlay" | "children" | "show" | "onToggle" | "trigger" | "delay"
> & {
  helpId: string;
  tooltip: React.ReactNode;
  inModal?: boolean;
  children: React.ReactElement;
};

/**
 * @desc Overlay trigger with tooltip
 * to be able to disable all overlays at once
 * @component
 */
function ESTooltip({
  tooltip,
  helpId,
  inModal = false,
  children,
  ...rest
}: TooltipProps) {
  const klass = inModal ? "on-modal" : "";
  const { showHelp, handleToggleOverlay } = useOverlayHelp(helpId);
  return (
    <BOverlayTrigger
      {...rest}
      delay={{ show: DELAY_SHOW_HELP, hide: DELAY_HIDE_HELP }}
      trigger={["hover", "focus"]}
      rootClose={true}
      show={showHelp}
      onToggle={handleToggleOverlay}
      overlay={
        <BTooltip placement="auto" className={klass} data-testid={helpId}>
          {tooltip}
        </BTooltip>
      }
    >
      {children}
    </BOverlayTrigger>
  );
}

export default ESTooltip;

import React from "react";
import PropTypes from "prop-types";
import BOverlayTrigger, {
  OverlayTriggerProps,
} from "react-bootstrap/OverlayTrigger";
import BPopover from "react-bootstrap/Popover";
import PopoverBody from "react-bootstrap/PopoverBody";
import PopoverHeader from "react-bootstrap/PopoverHeader";
import { useOverlayHelp } from "hooks/useOverlayHelp";

type PopoverProps = Omit<
  OverlayTriggerProps,
  "overlay" | "children" | "show" | "onToggle" | "trigger" | "delay"
> & {
  helpId: string;
  title?: React.ReactNode;
  body?: React.ReactNode;
  inModal?: boolean;
  children: React.ReactElement;
};

/**
 * @desc Overlay trigger with popover
 * to be able to disable all overlays at once
 * @component
 */
function Popover({
  title,
  body,
  helpId,
  inModal = false,
  children,
  ...rest
}: PopoverProps) {
  const { showHelp, handleToggleOverlay } = useOverlayHelp(helpId);
  const klass = inModal ? "on-modal" : "";
  return (
    <BOverlayTrigger
      {...rest}
      delay={{ show: DELAY_SHOW_HELP, hide: DELAY_HIDE_HELP }}
      trigger={["hover", "focus"]}
      rootClose={true}
      show={showHelp}
      onToggle={handleToggleOverlay}
      overlay={
        <BPopover placement="auto" className={klass}>
          <PopoverHeader>{title}</PopoverHeader>
          <PopoverBody>{body}</PopoverBody>
        </BPopover>
      }
    >
      {children}
    </BOverlayTrigger>
  );
}

export default Popover;

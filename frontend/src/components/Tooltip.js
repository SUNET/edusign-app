import React from "react";
import PropTypes from "prop-types";
import BOverlayTrigger from "react-bootstrap/OverlayTrigger";
import BTooltip from "react-bootstrap/Tooltip";
import { useOverlayHelp } from "hooks/useOverlayHelp";

/**
 * @desc Overlay trigger with tooltip
 * to be able to disable all overlays at once
 * @component
 */
function Tooltip({ tooltip, helpId, inModal = false, children, ...rest }) {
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

Tooltip.propTypes = {
  showHelp: PropTypes.bool,
  tooltip: PropTypes.oneOfType([PropTypes.string, PropTypes.object]),
  inModal: PropTypes.bool,
};

Tooltip.defaultProps = {
  inModal: false,
};

export default Tooltip;

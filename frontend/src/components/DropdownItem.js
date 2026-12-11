import React from "react";
import PropTypes from "prop-types";
import Dropdown from "react-bootstrap/Dropdown";
import { useAppDispatch } from "init-app/hooks";
import { setSpinning, unsetSpinning } from "slices/Button";

/**
 * @desc Override react-bootstrap's Dropdown.Item
 * @component
 */
function ESDropdownItem({
  disabling = false,
  onClick = async () => {},
  doc,
  children,
  ...rest
}) {
  const dispatch = useAppDispatch();

  const doHandleClick = async () => {
    const result = onClick();
    // Only spin for handlers that return a promise: a synchronous
    // handler (e.g. opening a modal) offers no later moment to
    // unset the spinner.
    if (!(result instanceof Promise)) return;
    if (disabling) {
      // The id of the dropdown button this item belongs to,
      // as composed in components/Dropdown.js.
      dispatch(setSpinning("dropdown-" + (doc.key || doc.name)));
    }
    try {
      await result;
    } finally {
      dispatch(unsetSpinning());
    }
  };

  return (
    <Dropdown.Item data-testid={rest.id} onClick={doHandleClick} {...rest}>
      {children}
    </Dropdown.Item>
  );
}

ESDropdownItem.propTypes = {
  id: PropTypes.string,
  disabling: PropTypes.bool,
  onClick: PropTypes.func,
};

ESDropdownItem.defaultProps = {
  disabling: false,
  onClick: async () => {},
};

export default ESDropdownItem;

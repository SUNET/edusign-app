import React from "react";
import PropTypes from "prop-types";
import Modal from "react-bootstrap/Modal";
import { FormattedMessage } from "react-intl";
import Button from "components/Button";
import "styles/ConfirmDialog.scss";
import { useAppDispatch, useAppSelector } from "init-app/hooks";
import { closeConfirmation } from "slices/ConfirmDialog";
import { unsetSpinning } from "slices/Button";
import { unsetActiveId } from "slices/Overlay";

function ConfirmDialog(props) {
  const show = useAppSelector((state) =>
    Boolean(state.confirm[props.confirmId]),
  );
  const dispatch = useAppDispatch();

  const handleConfirm = async () => {
    await props.confirm();
    closeConfirm();
  };

  const closeConfirm = () => {
    dispatch(closeConfirmation(props.confirmId));
    dispatch(unsetSpinning());
    dispatch(unsetActiveId());
  };

  return (
    <Modal show={show} onHide={closeConfirm} id={props.confirmId}>
      <Modal.Header>{props.title}</Modal.Header>
      <Modal.Body>
        <p>{props.mainText}</p>
      </Modal.Body>
      <Modal.Footer>
        <div className="confirm-buttons">
          <Button
            id={props.confirmId + "-cancel-button"}
            variant="outline-secondary"
            size="lg"
            onClick={closeConfirm}
          >
            <FormattedMessage defaultMessage="Cancel" key="cancel-button" />
          </Button>
          <Button
            id={props.confirmId + "-confirm-button"}
            disabling={true}
            variant="primary"
            size="lg"
            onClick={handleConfirm}
          >
            <FormattedMessage
              defaultMessage="Confirm"
              key="confirm-dialog-confirm"
            />
          </Button>
        </div>
      </Modal.Footer>
    </Modal>
  );
}

ConfirmDialog.propTypes = {
  confirmId: PropTypes.string.isRequired,
  title: PropTypes.node,
  mainText: PropTypes.node,
  confirm: PropTypes.func.isRequired,
};

export default ConfirmDialog;

import React from "react";
import Modal from "react-bootstrap/Modal";
import Button from "react-bootstrap/Button";
import { FormattedMessage } from "react-intl";
import "styles/AL3Warning.scss";
import { useAppDispatch, useAppSelector } from "init-app/hooks";
import { unsetSpinning } from "slices/Button";
import { enablePolling } from "slices/Poll";
import { hideAL3Warning } from "slices/AL3Warning";

function AL3Warning() {
  const show = useAppSelector((state) => state.al3warning.show);
  const dispatch = useAppDispatch();
  const handleClose = () => {
    dispatch(unsetSpinning());
    dispatch(enablePolling());
    dispatch(hideAL3Warning());
  };

  return (
    <Modal
      show={show}
      onHide={handleClose}
      keyboard={false}
      className="al3-warning-modal"
      backdropClassName="al3-warning-backdrop"
      backdrop="static"
      centered
    >
      <Modal.Header closeButton>
        <Modal.Title>
          <FormattedMessage
            defaultMessage="Important"
            key="al3-warning-modal"
          />
        </Modal.Title>
      </Modal.Header>
      <Modal.Body>
        <div className="al3-warning-holder">
          <div className="al3-warning-text">
            <FormattedMessage
              defaultMessage={
                "You are choosing to send an invitation requiring high assurance. Please keep in mind that many IdP will crash when requested for high assurance, so make sure that all your invitees will be able to fulfil the requirement."
              }
              key="al3-warning-text"
            />
          </div>
        </div>
      </Modal.Body>
      <Modal.Footer>
        <Button variant="outline-secondary" size="lg" onClick={handleClose}>
          <FormattedMessage
            defaultMessage="Close"
            key="close-al3-warning-label"
          />
        </Button>
      </Modal.Footer>
    </Modal>
  );
}

export default AL3Warning;

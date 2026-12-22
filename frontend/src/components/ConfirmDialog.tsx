import React from "react";
import Modal from "react-bootstrap/Modal";
import { FormattedMessage } from "react-intl";
import ESButton from "components/Button";
import "styles/ConfirmDialog.scss";
import { useAppDispatch, useAppSelector } from "init-app/hooks";
import { closeConfirmation } from "slices/ConfirmDialog";
import { unsetSpinning } from "slices/Button";
import { unsetActiveId } from "slices/Overlay";

// TODO: Remove this cast once components/Button is converted to TypeScript.
const Button = ESButton as React.ComponentType<any>;

interface ConfirmDialogProps {
  confirmId: string;
  title: React.ReactNode;
  mainText: React.ReactNode;
  confirm: () => unknown;
}

function ConfirmDialog(props: React.PropsWithChildren<ConfirmDialogProps>) {
  const show = useAppSelector((state) =>
    Boolean((state.confirm as Record<string, boolean>)[props.confirmId]),
  );
  const dispatch = useAppDispatch();

  const handleConfirm = async () => {
    try {
      await props.confirm();
    } finally {
      closeConfirm();
    }
  };

  const closeConfirm = () => {
    dispatch(closeConfirmation(props.confirmId));
    dispatch(unsetSpinning());
    dispatch(unsetActiveId(undefined));
  };

  return (
    <Modal show={show} onHide={closeConfirm} id={props.confirmId}>
      <Modal.Header>{props.title}</Modal.Header>
      <Modal.Body>
        <p>{props.mainText}</p>
      </Modal.Body>
      <Modal.Footer>
        <div className="buttons-center">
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

export default ConfirmDialog;

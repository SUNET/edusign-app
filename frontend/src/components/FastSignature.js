import React from "react";
import Modal from "react-bootstrap/Modal";
import Button from "components/Button";
import { FormattedMessage, useIntl } from "react-intl";
import { ESTooltip } from "containers/Overlay";
import { useAppSelector } from "init-app/hooks";

function FastSignature(props) {
  const show = useAppSelector(
    (state) => state.fast_signature.show === props.doc.key,
  );
  const intl = useIntl();
  const handleClose = () => {
    dispatch(disableFastSignature());
    dispatch(unsetSpinning());
    dispatch(enablePolling());
    dispatch(unsetActiveId());
  };
  const handleSign = () => {
    dispatch(disableFastSignature());
    dispatch(startSigningDoc({ doc: props.doc, intl: intl }));
  };

  return (
    <Modal show={show} onHide={handleClose} keyboard={false} backdrop="static">
      <Modal.Header closeButton>
        <Modal.Title>
          <FormattedMessage
            defaultMessage={`Do you want to sign the document?`}
            key="fast-signature-question"
          />
        </Modal.Title>
      </Modal.Header>
      <Modal.Body>
        <div className="user-info-holder">
          <p className="info-text">
            <FormattedMessage
              defaultMessage={"You have approved the preview of {docName}."}
              key="fast-signature-desc"
              values={{ docName: <strong>{props.doc.name}</strong> }}
            />
          </p>
          <p className="info-text">
            <FormattedMessage
              defaultMessage={"Do you want to sign it?"}
              key="fast-signature-desc1"
            />
          </p>
          <p className="info-text">
            <FormattedMessage
              defaultMessage={
                "If you press {Sign} you will be redirected to your identity provider to authenticate and sign."
              }
              key="fast-signature-desc-2"
              values={{ Sign: <strong>Sign</strong> }}
            />
          </p>
        </div>
      </Modal.Body>
      <Modal.Footer>
        <ESTooltip
          helpId="button-close-fast-signature"
          inModal={true}
          tooltip={
            <FormattedMessage
              defaultMessage="Put off signing the document for later"
              key="close-fast-signature-help"
            />
          }
        >
          <Button variant="outline-secondary" size="lg" onClick={handleClose}>
            <FormattedMessage
              defaultMessage="Later"
              key="close-fast-signature-label"
            />
          </Button>
        </ESTooltip>
        <ESTooltip
          helpId="button-accept-fast-signature"
          inModal={true}
          tooltip={
            <FormattedMessage
              defaultMessage="Procceed to sign the document"
              key="accept-fast-signature-help"
            />
          }
        >
          <Button variant="primary" size="lg" onClick={handleSign}>
            <FormattedMessage
              defaultMessage="Sign"
              key="accept-fast-signature-label"
            />
          </Button>
        </ESTooltip>
      </Modal.Footer>
    </Modal>
  );
}

export default FastSignature;

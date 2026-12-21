import React from "react";
import PropTypes from "prop-types";
import Modal from "react-bootstrap/Modal";
import Button from "components/Button";
import BForm from "react-bootstrap/Form";
import { Formik, Form, Field } from "formik";
import { FormattedMessage, useIntl } from "react-intl";
import ESTooltip from "components/Tooltip";

import "styles/ReInviteForm.scss";
import { resendInvitations } from "slices/Invitations";
import { unsetSpinning } from "slices/Button";
import { hideResend } from "slices/Modals";
import { useSelector } from "react-redux";
import { useAppDispatch } from "init-app/hooks";

const initialValues = (docId) => ({
  "re-invitationText": "",
  documentId: docId,
});

function ReInviteForm(props) {
  const modals = useSelector((state) => state.modals);
  const dispatch = useAppDispatch();
  let show = false;
  if (modals.show_resend && modals.resend_id === props.doc.key) {
    show = true;
  }

  const intl = useIntl();
  const handleSubmit = async (values, props) => {
    await dispatch(resendInvitations({ values, intl }));
    dispatch(unsetSpinning());
    dispatch(hideResend());
  };

  const handleClose = () => {
    dispatch(unsetSpinning());
    dispatch(hideResend());
  };

  return (
    <Formik
      initialValues={initialValues(props.doc.key)}
      enableReinitialize={true}
      onSubmit={async (values) => {
        await handleSubmit(values, props);
        handleClose();
      }}
    >
      {(fprops) => (
        <Modal show={show} onHide={() => handleClose()}>
          <Form data-testid={"re-invite-form-" + props.doc.name}>
            <Field
              type="hidden"
              name="documentId"
              value={fprops.values.documentId}
            />
            <Modal.Header closeButton>
              <Modal.Title>
                <FormattedMessage
                  defaultMessage={`Send reminders to people pending to sign {docName}`}
                  key="re-invite-people"
                  values={{ docName: props.doc.name }}
                />
              </Modal.Title>
            </Modal.Header>
            <Modal.Body>
              <div className="re-invitation-text-holder">
                <BForm.Group className="re-invitation-text-group form-group">
                  <BForm.Label
                    className="re-invitation-text-label"
                    htmlFor="re-invitation-text-input"
                  >
                    <FormattedMessage
                      defaultMessage="Add a message to send to all invitees pending to sign"
                      key="re-invitation-text-field"
                    />
                  </BForm.Label>
                  <Field
                    name="re-invitationText"
                    data-testid="re-invitation-text-input"
                    className="re-invitation-text"
                    as="textarea"
                  />
                </BForm.Group>
              </div>
            </Modal.Body>
            <Modal.Footer>
              <ESTooltip
                helpId={"button-cancel-resend-" + props.doc.name}
                inModal={true}
                tooltip={
                  <FormattedMessage
                    defaultMessage="Dismiss invitation form"
                    key="cancel-invitation-tootip"
                  />
                }
              >
                <Button
                  variant="outline-secondary"
                  size="lg"
                  onClick={() => handleClose()}
                  data-testid={"button-cancel-resend-" + props.doc.name}
                >
                  <FormattedMessage
                    defaultMessage="Cancel"
                    key="cancel-button"
                  />
                </Button>
              </ESTooltip>
              <ESTooltip
                helpId={"button-resend-" + props.doc.name}
                inModal={true}
                tooltip={
                  <FormattedMessage
                    defaultMessage="Resend invitations to sign to invitees pending to sign"
                    key="resend-invitation-tootip"
                  />
                }
              >
                <Button
                  variant="primary"
                  size="lg"
                  onClick={fprops.submitForm}
                  id={"button-resend-" + props.doc.name}
                  disabling={true}
                  disabled={!fprops.isValid}
                  data-testid={"button-resend-" + props.doc.name}
                >
                  <FormattedMessage
                    defaultMessage="Resend"
                    key="resend-invite"
                  />
                </Button>
              </ESTooltip>
            </Modal.Footer>
          </Form>
        </Modal>
      )}
    </Formik>
  );
}

ReInviteForm.propTypes = {
  show: PropTypes.bool,
  size: PropTypes.string,
  doc: PropTypes.object,
  handleClose: PropTypes.func,
  handleSubmit: PropTypes.func,
};

export default ReInviteForm;

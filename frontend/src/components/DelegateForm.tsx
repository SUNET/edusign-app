import React from "react";
import PropTypes from "prop-types";
import Modal from "react-bootstrap/Modal";
import Button from "components/Button";
import BForm from "react-bootstrap/Form";
import { Formik, Form, Field, ErrorMessage } from "formik";
import { FormattedMessage, useIntl } from "react-intl";
import { ESTooltip } from "containers/Overlay";
import { validateName } from "components/validation";
import "styles/DelegateForm.scss";
import { useAppDispatch, useAppSelector } from "init-app/hooks";
import { enablePolling } from "slices/Poll";
import { delegateSignature, stopDelegating } from "slices/Main";
import { unsetSpinning } from "slices/Button";
import { unsetActiveId } from "slices/Overlay";

interface DelegationValues {
  delegationName: string;
  delegationEmail: string;
  inviteKey: string;
  documentKey: string;
}

interface DelegateFormProps {
  doc: {
    name: string;
    key: string;
    invite_key: string;
    delegating: boolean;
  };
  handleClose: (key: string) => void;
}

const initialValues = (
  inviteKey: string,
  documentKey: string,
): DelegationValues => ({
  delegationName: "",
  delegationEmail: "",
  inviteKey,
  documentKey,
});

const validateEmail =
  (mail?: string, mail_aliases?: string[]) => (value: string) => {
    return (value: string) => {
      let error;

      if (!value) {
        error = (
          <FormattedMessage defaultMessage="Required" key="required-field" />
        );
      } else if (!/^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$/i.test(value)) {
        error = (
          <FormattedMessage
            defaultMessage="Invalid email"
            key="invalid-email"
          />
        );
      } else if (
        value.toLowerCase() === mail ||
        (mail_aliases !== undefined &&
          mail_aliases.includes(value.toLowerCase()))
      ) {
        error = (
          <FormattedMessage
            defaultMessage="Do not invite yourself"
            key="do-no-invite-yourself"
          />
        );
      }
      return error;
    };
  };

function DelegateForm(props: DelegateFormProps) {
  const mail = useAppSelector((state) => state.main.signer_attributes?.mail);
  const mail_aliases = useAppSelector(
    (state) => state.main.signer_attributes?.mail_aliases,
  );
  const dispatch = useAppDispatch();
  const intl = useIntl();

  const handleSubmit = async (values: DelegationValues) => {
    await dispatch(delegateSignature({ values: values, intl: intl }));
    dispatch(unsetSpinning());
    dispatch(enablePolling());
    dispatch(unsetActiveId(undefined));
    dispatch(stopDelegating());
  };

  const handleClose = (key: string) => {
    dispatch(unsetSpinning());
    dispatch(enablePolling());
    dispatch(unsetActiveId(undefined));
    dispatch(stopDelegating(key));
  };

  return (
    <Formik
      initialValues={initialValues(props.doc.invite_key, props.doc.key)}
      enableReinitialize={true}
      onSubmit={async (values) => {
        await handleSubmit(values);
        handleClose(props.doc.key);
      }}
    >
      {(fprops) => (
        <Modal
          show={props.doc.delegating}
          onHide={props.handleClose(props.doc.key)}
        >
          <Form data-testid={"delegate-form-" + props.doc.name}>
            <Field
              type="hidden"
              name="inviteKey"
              value={fprops.values.inviteKey}
            />
            <Field
              type="hidden"
              name="documentKey"
              value={fprops.values.documentKey}
            />
            <Modal.Header closeButton>
              <Modal.Title>
                <FormattedMessage
                  defaultMessage={`Delegate signature of {docName}`}
                  key="delegate-form-title"
                  values={{ docName: props.doc.name }}
                />
              </Modal.Title>
            </Modal.Header>
            <Modal.Body>
              <div className="delegation-form-name">
                <BForm.Group className="form-group">
                  <BForm.Label htmlFor="delegation-name-input">
                    <FormattedMessage
                      defaultMessage="Name"
                      key="name-input-field"
                    />
                  </BForm.Label>
                  <ErrorMessage
                    name="delegationName"
                    component="div"
                    className="field-error"
                  />
                  <Field
                    name="delegationName"
                    id="delegation-name-input"
                    value={fprops.values.delegationName}
                    placeholder="Jane Doe"
                    as={BForm.Control}
                    type="text"
                    validate={validateName(props)}
                    isValid={
                      fprops.touched.delegationName &&
                      !fprops.errors.delegationName
                    }
                    isInvalid={
                      fprops.touched.delegationName &&
                      fprops.errors.delegationName
                    }
                  />
                </BForm.Group>
              </div>
              <div className="delegation-form-email">
                <BForm.Group className="form-group">
                  <BForm.Label htmlFor="delegation-email-input">
                    <FormattedMessage
                      defaultMessage="Email"
                      key="email-input-field"
                    />
                  </BForm.Label>
                  <ErrorMessage
                    name="delegationEmail"
                    component="div"
                    className="field-error"
                  />
                  <Field
                    name="delegationEmail"
                    id="delegation-email-input"
                    value={fprops.values.delegationEmail}
                    placeholder="Jane Doe"
                    as={BForm.Control}
                    type="text"
                    validate={validateEmail(mail, mail_aliases)}
                    isValid={
                      fprops.touched.delegationEmail &&
                      !fprops.errors.delegationEmail
                    }
                    isInvalid={
                      fprops.touched.delegationEmail &&
                      fprops.errors.delegationEmail
                    }
                  />
                </BForm.Group>
              </div>
            </Modal.Body>
            <Modal.Footer>
              <ESTooltip
                helpId={"button-cancel-delegating-" + props.doc.name}
                inModal={true}
                tooltip={
                  <FormattedMessage
                    defaultMessage="Dismiss delegation form"
                    key="cancel-delegation-button-tootip"
                  />
                }
              >
                <Button
                  variant="outline-secondary"
                  size="lg"
                  onClick={props.handleClose(props.doc.key)}
                  id={"button-cancel-delegating-" + props.doc.name}
                >
                  <FormattedMessage
                    defaultMessage="Cancel"
                    key="cancel-button"
                  />
                </Button>
              </ESTooltip>
              <ESTooltip
                helpId={"button-delegate-" + props.doc.name}
                inModal={true}
                tooltip={
                  <FormattedMessage
                    defaultMessage="Delegate invitation to sign"
                    key="delegate-button-tootip"
                  />
                }
              >
                <Button
                  variant="primary"
                  size="lg"
                  onClick={fprops.submitForm}
                  id={"button-delegate-" + props.doc.name}
                  disabling={true}
                  disabled={!fprops.isValid}
                >
                  <FormattedMessage
                    defaultMessage="Delegate"
                    key="delegate-invite"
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

DelegateForm.propTypes = {
  show: PropTypes.bool,
  size: PropTypes.string,
  doc: PropTypes.object,
  handleClose: PropTypes.func,
  handleSubmit: PropTypes.func,
};

export default DelegateForm;

import React from "react";
import ForcedPreviewContainer from "containers/ForcedPreview";
import ForcedXMLPreviewContainer from "containers/ForcedXMLPreview";
import DocPreviewContainer from "containers/DocPreview";
import XMLPreviewContainer from "containers/XMLPreview";
import DocumentInvited from "components/DocumentInvited";
import DelegateFormContainer from "containers/DelegateForm";
import FastSignatureContainer from "containers/FastSignature";
import { useAppDispatch, useAppSelector } from "init-app/hooks";
import { useIntl } from "react-intl";
import { unsetSpinning } from "slices/Button";
import "styles/Invitation.scss";
import {
  getPartiallySignedDoc,
  hideInvitedPreview,
  setInvitedSigning,
  selectInvitedDoc,
  hideForcedInvitedPreview,
  confirmForcedInvitedPreview,
  declineSigning,
  downloadInvitedDraft,
  startDelegating,
} from "slices/Main";
import { disablePolling, enablePolling } from "slices/Poll";
import { setActiveId, unsetActiveId } from "slices/Overlay";
import { enableFastSignature } from "slices/FastSignature";

/**
 * @desc eduSign component showing a list of signing invitations by the logged in user.
 *
 * @component
 */
function Invited(props) {
  const invited = useAppSelector((state) => state.main.pending_multisign);
  const size = useAppSelector((state) => state.main.size);
  const name = useAppSelector((state) => state.main.signer_attributes.name);
  const mail = useAppSelector((state) => state.main.signer_attributes.mail);

  const intl = useIntl();
  const dispatch = useAppDispatch();

  function handleDocSelection(docName, docKey) {
    return () => {
      dispatch(selectInvitedDoc(docKey));
    };
  }
  function startMultiSigning(docRef) {
    return () => {
      dispatch(setInvitedSigning(docRef));
      window.document.location.href = getLocation(`/sign/invitation/${docRef}`);
    };
  }

  function handleSendToSign(props, doc) {
    return async () => {
      await dispatch(startSigningDoc({ doc: doc, intl: intl }));
    };
  }

  function handlePreview(docKey) {
    return async () => {
      dispatch(disablePolling());
      dispatch(setActiveId("dummy-help-id"));
      await dispatch(
        getPartiallySignedDoc({
          key: docKey,
          stateKey: "pending_multisign",
          intl: props.intl,
          showForced: false,
          show: true,
        }),
      );
      dispatch(unsetSpinning());
    };
  }

  function handleClosePreview(docKey) {
    return () => {
      dispatch(enablePolling());
      dispatch(unsetSpinning());
      dispatch(hideInvitedPreview(docKey));
      dispatch(unsetActiveId());
    };
  }

  function handleForcedPreview(docKey) {
    return async () => {
      dispatch(disablePolling());
      dispatch(setActiveId("dummy-help-id"));
      await dispatch(
        getPartiallySignedDoc({
          key: docKey,
          stateKey: "pending_multisign",
          intl,
          showForced: true,
          show: false,
        }),
      );
      dispatch(unsetSpinning());
    };
  }

  function handleCloseForcedPreview(name) {
    return () => {
      dispatch(enablePolling());
      dispatch(unsetSpinning());
      dispatch(hideForcedInvitedPreview(name));
      dispatch(unsetActiveId());
    };
  }

  function handleConfirmForcedPreview(props) {
    return (doc) => {
      return async () => {
        await dispatch(confirmForcedInvitedPreview(doc.key));
        await dispatch(hideForcedInvitedPreview(doc.name));
        // Approving the preview never starts signing on its own. For every
        // signature method (including eID / BankID / Freja) we open the fast
        // signature modal, so the user has to click "Sign" to trigger signing.
        dispatch(enableFastSignature(doc.key));
      };
    };
  }

  function handleUnConfirmForcedPreview(args) {
    return async () => {
      await dispatch(declineSigning({ key: args.doc.key, intl: args.intl }));
      dispatch(enablePolling());
      dispatch(unsetSpinning());
      dispatch(hideForcedInvitedPreview(args.doc.name));
      dispatch(unsetActiveId());
    };
  }

  function handleDeclineSigning(args) {
    return async () => {
      await dispatch(
        declineSigning({
          key: args.doc.key,
          intl: args.intl,
        }),
      );
      dispatch(unsetSpinning());
    };
  }

  function handleDlDraft(args) {
    return async () => {
      await dispatch(downloadInvitedDraft(args));
      dispatch(unsetSpinning());
    };
  }

  function handleDelegateSigning(key) {
    return async () => {
      dispatch(disablePolling());
      dispatch(startDelegating(key));
      dispatch(unsetSpinning());
    };
  }

  if (invited.length === 0) return "";
  return (
    <>
      {invited.map((doc, index) => {
        const Preview =
          doc.type === "application/pdf"
            ? DocPreviewContainer
            : XMLPreviewContainer;
        const ForcedPreview =
          doc.type === "application/pdf"
            ? ForcedPreviewContainer
            : ForcedXMLPreviewContainer;
        return (
          <React.Fragment key={doc.name}>
            <DocumentInvited
              doc={doc}
              size={size}
              name={name}
              mail={mail}
              intl={intl}
              handleDocSelection={handleDocSelection}
              startMultiSigning={startMultiSigning}
              handleSendToSign={handleSendToSign}
              handlePreview={handlePreview}
              handleForcedPreview={handleForcedPreview}
              handleDeclineSigning={handleDeclineSigning}
              handleDlDraft={handleDlDraft}
              handleDelegateSigning={handleDelegateSigning}
            />
            {doc.show && (
              <Preview
                doc={doc}
                handleClose={handleClosePreview}
                index={Number(index)}
              />
            )}
            {doc.state === "unconfirmed" && doc.type.endsWith("/pdf") && (
              <ForcedPreviewContainer
                doc={doc}
                index={Number(index)}
                handleClose={handleCloseForcedPreview}
                handleConfirm={handleConfirmForcedPreview(props)}
                handleUnConfirm={handleUnConfirmForcedPreview}
              />
            )}
            {["loaded", "selected"].includes(doc.state) && (
              <FastSignatureContainer doc={doc} intl={intl} />
            )}
            {doc.state === "unconfirmed" && doc.type.endsWith("/xml") && (
              <ForcedXMLPreviewContainer
                doc={doc}
                index={Number(index)}
                handleClose={handleCloseForcedPreview}
                handleConfirm={handleConfirmForcedPreview(props)}
                handleUnConfirm={handleUnConfirmForcedPreview}
              />
            )}
            {["loaded", "selected"].includes(doc.state) && (
              <FastSignatureContainer doc={doc} intl={intl} />
            )}
            {doc.state === "unconfirmed" && doc.type.endsWith("/xml") && (
              <ForcedXMLPreviewContainer
                doc={doc}
                index={Number(index)}
                handleClose={handleCloseForcedPreview}
                handleConfirm={handleConfirmForcedPreview(props)}
                handleUnConfirm={handleUnConfirmForcedPreview}
              />
            )}
            {["loaded", "selected"].includes(doc.state) && (
              <DelegateFormContainer
                doc={doc}
                index={doc.name}
                // handleClose={handleCloseDelegateForm}
                // handleSubmit={handleSubmitDelegateForm}
              />
            )}
          </React.Fragment>
        );
      })}
    </>
  );
}

export default Invited;

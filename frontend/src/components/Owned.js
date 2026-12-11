// @ts-check
import React from "react";
import PropTypes from "prop-types";
import DocPreview from "components/DocPreview";
import XMLPreviewContainer from "containers/XMLPreview";
import ReInviteFormContainer from "containers/ReInviteForm";
import ConfirmDialog from "components/ConfirmDialog";
import DocumentOwned from "components/DocumentOwned";
import "styles/Invitation.scss";
import { useIntl } from "react-intl";
import { useAppDispatch, useAppSelector } from "init-app/hooks";
import {
  getPartiallySignedDoc,
  hideOwnedPreview,
  selectOwnedDoc,
} from "slices/Main";
import { skipOwnedSignature, startSigningDoc } from "slices/Documents";
import { disablePolling, enablePolling, poll } from "slices/Poll";
import { removeInvites } from "slices/Invitations";
import { unsetSpinning } from "slices/Button";
import { showEditInvitationForm, showResend } from "slices/Modals";
import { setActiveId, unsetActiveId } from "slices/Overlay";
import { askConfirmation } from "slices/ConfirmDialog";

/**
 * @desc eduSign component showing a list of signing invitations by the logged in user.
 *
 * @component
 */
function Owned() {
  const owned = useAppSelector((state) => state.main.owned_multisign);
  const size = useAppSelector((state) => state.main.size);
  const intl = useIntl();
  const dispatch = useAppDispatch();

  const handleDocSelection = (docName, docKey) => {
    return () => {
      dispatch(selectOwnedDoc(docKey));
    };
  };
  const handleSendToSign = (doc) => {
    return async () => {
      await dispatch(startSigningDoc({ doc, intl }));
    };
  };
  const handleRemove = (doc) => {
    return async () => {
      dispatch(disablePolling());
      await dispatch(removeInvites({ doc, intl }));
      dispatch(unsetSpinning());
      dispatch(enablePolling());
    };
  };
  const handleSkipSigning = (doc) => {
    return async () => {
      dispatch(disablePolling());
      await dispatch(skipOwnedSignature({ doc, intl }));
      dispatch(unsetSpinning());
      dispatch(enablePolling());
    };
  };
  const handleResend = (doc) => {
    return () => {
      dispatch(showResend(doc));
    };
  };
  const showConfirm = (confirmId) => {
    return () => {
      dispatch(setActiveId("dummy-help-id"));
      dispatch(askConfirmation(confirmId));
    };
  };
  const openEditInvitationForm = (doc, props) => {
    return async () => {
      await dispatch(poll());
      dispatch(disablePolling());
      dispatch(setActiveId("dummy-help-id"));
      dispatch(
        showEditInvitationForm({
          key: doc.key,
          form_id: doc.key + "-edit-invitations",
          intl: props.intl,
        }),
      );
      dispatch(unsetSpinning());
    };
  };
  const handlePreview = (docKey) => {
    return async () => {
      dispatch(disablePolling());
      dispatch(setActiveId("dummy-help-id"));
      await dispatch(
        getPartiallySignedDoc({
          key: docKey,
          stateKey: "owned_multisign",
          intl: intl,
          show: true,
          showForced: false,
        }),
      );
      dispatch(unsetSpinning());
    };
  };
  const handleClosePreview = (docKey) => {
    return () => {
      dispatch(enablePolling());
      dispatch(unsetSpinning());
      dispatch(hideOwnedPreview(docKey));
      dispatch(unsetActiveId(undefined));
    };
  };

  if (owned.length === 0) return "";
  return (
    <>
      {owned.map((doc, index) => {
        const Preview =
          doc.type === "application/pdf" ? DocPreview : XMLPreviewContainer;
        return (
          <React.Fragment key={doc.name}>
            <DocumentOwned
              doc={doc}
              size={size}
              intl={intl}
              handleDocSelection={handleDocSelection}
              handleSendToSign={handleSendToSign}
              handleRemove={handleRemove}
              handleSkipSigning={handleSkipSigning}
              handleResend={handleResend}
              showConfirm={showConfirm}
              openEditInvitationForm={openEditInvitationForm}
              handlePreview={handlePreview}
            />
            {doc.show && (
              <Preview
                doc={doc}
                handleClose={handleClosePreview}
                index={Number(index)}
              />
            )}
            {doc.state === "incomplete" && <ReInviteFormContainer doc={doc} />}
            <ConfirmDialog
              confirmId={"confirm-remove-" + doc.name}
              title={intl.formatMessage({
                defaultMessage: "Confirm Removal of invitation",
                id: "header-confirm-remove-owned-title",
              })}
              mainText={intl.formatMessage({
                defaultMessage:
                  'Clicking "Confirm" will remove all invitations to sign the document',
                id: "header-confirm-remove-owned-text",
              })}
              confirm={handleRemove(doc)}
            />
          </React.Fragment>
        );
      })}
    </>
  );
}

export default Owned;

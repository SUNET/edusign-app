import React, { Component } from "react";
import PropTypes from "prop-types";
import ForcedPreviewContainer from "containers/ForcedPreview";
import ForcedXMLPreviewContainer from "containers/ForcedXMLPreview";
import DocPreviewContainer from "containers/DocPreview";
import XMLPreviewContainer from "containers/XMLPreview";
import DocumentInvited from "components/DocumentInvited";
import DelegateFormContainer from "containers/DelegateForm";
import FastSignatureContainer from "containers/FastSignature";

import "styles/Invitation.scss";

/**
 * @desc eduSign component showing a list of signing invitations by the logged in user.
 *
 * @component
 */
function Invited(props) {
  if (props.invited.length === 0) return "";
  return (
    <>
      {props.invited.map((doc, index) => {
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
            <DocumentInvited key="0" doc={doc} {...props} />
            {doc.show && (
              <Preview
                doc={doc}
                handleClose={props.handleClosePreview}
                index={Number(index)}
              />
            )}
            {doc.state === "unconfirmed" && doc.type.endsWith("/pdf") && (
              <ForcedPreviewContainer
                doc={doc}
                index={Number(index)}
                handleClose={props.handleCloseForcedPreview}
                handleConfirm={props.handleConfirmForcedPreview(props)}
                handleUnConfirm={props.handleUnConfirmForcedPreview}
              />
            )}
            {["loaded", "selected"].includes(doc.state) && (
              <FastSignatureContainer doc={doc} intl={props.intl} />
            )}
            {doc.state === "unconfirmed" && doc.type.endsWith("/xml") && (
              <ForcedXMLPreviewContainer
                doc={doc}
                index={Number(index)}
                handleClose={props.handleCloseForcedPreview}
                handleConfirm={props.handleConfirmForcedPreview(props)}
                handleUnConfirm={props.handleUnConfirmForcedPreview}
              />
            )}
            {["loaded", "selected"].includes(doc.state) && (
              <DelegateFormContainer
                doc={doc}
                index={doc.name}
                handleClose={props.handleCloseDelegateForm}
                handleSubmit={props.handleSubmitDelegateForm}
              />
            )}
          </React.Fragment>
        );
      })}
    </>
  );
}

Invited.propTypes = {
  owned: PropTypes.array,
};

export default Invited;

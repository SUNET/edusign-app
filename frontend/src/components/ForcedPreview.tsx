import React, { useMemo, useState } from "react";
import { FormattedMessage, IntlShape, useIntl } from "react-intl";
import ButtonJs from "components/Button";
import Modal from "react-bootstrap/Modal";
import { Document, Page } from "react-pdf";
import { ESTooltip } from "containers/Overlay";
import Pagination from "components/Pagination";
import { docToFile } from "components/utils";
import "styles/DocPreview.scss";
import "react-pdf/dist/Page/AnnotationLayer.css";
import { useAppSelector } from "init-app/hooks";
import { EduSignDocument } from "./DocManager";

// TODO: Temporary workaround. components/Button is still JS, so TS cannot
// infer its props. Remove this cast once Button is converted to TypeScript.
const Button = ButtonJs as React.ComponentType<any>;

const documentOptions = {
  cMapUrl: "/js/cmaps/",
  cMapPacked: true,
  enableXfa: true,
};

interface ForcedPreviewProps {
  doc: EduSignDocument;
  index: number;
  handleClose: (docName: string) => () => void;
  handleConfirm: (doc: EduSignDocument) => () => void;
  handleUnConfirm: (args: {
    doc: EduSignDocument;
    intl: IntlShape;
  }) => () => void;
}

/**
 * @desc To show a modal dialog with a paginated view of a PDF, using PDF.js.
 * @component
 */
function ForcedPreview(props: Readonly<ForcedPreviewProps>) {
  const docFile = useMemo(() => docToFile(props.doc), [props.doc]);
  const [numPages, setNumPages] = useState<number | null>(null);
  const [pageNumber, setPageNumber] = useState(1);
  const [readyToConfirm, setReadyToConfirm] = useState(false);
  const width = useAppSelector((state) => state.main.width);
  const using_bankid = useAppSelector(
    (state) => state.main?.signer_attributes?.using_bankid,
  );
  const using_freja = useAppSelector(
    (state) => state.main?.signer_attributes?.using_freja,
  );
  const intl = useIntl();

  function onDocumentLoadSuccess({ numPages }: { numPages: number }) {
    if (numPages === 1) setReadyToConfirm(true);
    setNumPages(numPages);
  }

  function changePage(offset: number) {
    const newPage = pageNumber + offset;
    setPageNumber(newPage);
    if (newPage === numPages) setReadyToConfirm(true);
  }

  function firstPage() {
    setPageNumber(1);
  }

  function previousPage() {
    changePage(-1);
  }

  function nextPage() {
    changePage(1);
  }

  function lastPage() {
    setReadyToConfirm(true);
    if (numPages) setPageNumber(numPages);
  }

  let rejectButtonLabel = (
    <FormattedMessage defaultMessage="Reject" key="button-dissaprove" />
  );
  let rejectButtonHelpText = (
    <FormattedMessage
      defaultMessage="Click here to reject/remove the document"
      key="dissaprove-doc-tootip"
    />
  );
  let acceptButtonLabel = (
    <FormattedMessage defaultMessage="Approve" key="button-confirm" />
  );
  let acceptButtonHelpText = (
    <FormattedMessage
      defaultMessage="Once you have scrolled to the end of the document you will be able to approve the document for signing"
      key="disabled-confirm-doc-tootip"
    />
  );
  if (readyToConfirm) {
    acceptButtonHelpText = (
      <FormattedMessage
        defaultMessage="Click here to approve the document for signing"
        key="confirm-doc-tootip"
      />
    );
  }
  if (using_bankid || using_freja) {
    rejectButtonLabel = (
      <FormattedMessage
        defaultMessage="Decline"
        key="button-dissaprove-bankid"
      />
    );
    rejectButtonHelpText = (
      <FormattedMessage
        defaultMessage="Click here to reject signing the document"
        key="dissaprove-doc-tootip-bankid"
      />
    );
    acceptButtonLabel = (
      <FormattedMessage defaultMessage="Approve" key="button-confirm-bankid" />
    );
    acceptButtonHelpText = (
      <FormattedMessage
        defaultMessage="Once you have scrolled to the end of the document you will be able to approve the document for signing"
        key="disabled-confirm-doc-tootip-bankid"
      />
    );
    if (readyToConfirm) {
      acceptButtonHelpText = (
        <FormattedMessage
          defaultMessage="Click here to approve and sign the document"
          key="confirm-doc-tootip-bankid"
        />
      );
    }
  }

  return (
    <Modal
      show={props.doc.showForced}
      onHide={props.handleClose(props.doc.name)}
    >
      <Modal.Header closeButton>
        <Modal.Title>{props.doc.name}</Modal.Title>
      </Modal.Header>

      <Modal.Body>
        <Document
          file={docFile}
          onLoadSuccess={onDocumentLoadSuccess}
          onPassword={() => {
            throw new Error("Never password");
          }}
          options={documentOptions}
        >
          <Page
            pageNumber={pageNumber}
            width={width < 550 ? width - 20 : undefined}
            renderForms={false}
            renderAnnotationLayer={true}
          />
        </Document>
      </Modal.Body>

      <Modal.Footer>
        <div className="pdf-navigation">
          <Pagination
            numPages={numPages}
            pageNumber={pageNumber}
            firstPage={firstPage}
            previousPage={previousPage}
            nextPage={nextPage}
            lastPage={lastPage}
            index={props.index}
          />
        </div>
        <ESTooltip
          helpId={"preview-button-dissaprove-" + props.index}
          inModal={true}
          tooltip={rejectButtonHelpText}
        >
          <Button
            variant="outline-secondary"
            size="lg"
            disabling={true}
            onClick={props.handleUnConfirm({
              doc: props.doc,
              intl: intl,
            })}
            id={"preview-button-dissaprove-" + props.index}
          >
            {rejectButtonLabel}
          </Button>
        </ESTooltip>
        <ESTooltip
          helpId={"preview-button-confirm-" + props.index}
          inModal={true}
          tooltip={acceptButtonHelpText}
        >
          <span className="d-inline-block">
            <Button
              disabled={!readyToConfirm}
              onClick={props.handleConfirm(props.doc)}
              style={readyToConfirm ? {} : { pointerEvents: "none" }}
              variant="primary"
              size="lg"
              id={"preview-button-confirm-" + props.index}
            >
              {acceptButtonLabel}
            </Button>
          </span>
        </ESTooltip>
      </Modal.Footer>
    </Modal>
  );
}

export default ForcedPreview;

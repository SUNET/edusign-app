import React, { useMemo, useState } from "react";
import { FormattedMessage } from "react-intl";
import Button from "react-bootstrap/Button";
import Modal from "react-bootstrap/Modal";
import { Document, Page } from "react-pdf";
import Pagination from "components/Pagination";
import { docToFile } from "components/utils";
import "styles/DocPreview.scss";
import "react-pdf/dist/Page/AnnotationLayer.css";
import { useAppSelector } from "init-app/hooks";
import { EduSignDocument } from "./DocManager";

const documentOptions = {
  cMapUrl: "/js/cmaps/",
  cMapPacked: true,
  enableXfa: true,
};

interface DocPreviewProps {
  doc: EduSignDocument;
  index: number;
  handleClose: (name: string) => () => void;
}

/**
 * @desc To show a modal dialog with a paginated view of a PDF, using PDF.js.
 * @component
 */
function DocPreview(props: DocPreviewProps) {
  const docFile = useMemo(() => docToFile(props.doc), [props.doc]);
  const width = useAppSelector((state) => state.main.width);
  const [numPages, setNumPages] = useState<number | null>(null);
  const [pageNumber, setPageNumber] = useState<number>(1);

  function onDocumentLoadSuccess({ numPages }: { numPages: number }) {
    setNumPages(numPages);
  }

  function changePage(offset: number) {
    setPageNumber((prevPageNumber) => prevPageNumber + offset);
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
    setPageNumber(numPages ?? 1);
  }

  return (
    <Modal show={props.doc.show} onHide={props.handleClose(props.doc.name)}>
      <Modal.Header closeButton>
        <Modal.Title>{props.doc.name}</Modal.Title>
      </Modal.Header>

      <Modal.Body>
        <Document
          file={docFile}
          onLoadSuccess={onDocumentLoadSuccess}
          onPassword={(c) => {
            throw new Error("Never password");
          }}
          options={documentOptions}
        >
          <Page
            pageNumber={pageNumber}
            width={width < 550 ? width - 20 : undefined}
            renderForms={false}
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
        <Button
          variant="outline-secondary"
          size="lg"
          onClick={props.handleClose(props.doc.name)}
          data-testid={"preview-button-close-" + props.doc.name}
        >
          <FormattedMessage defaultMessage="Close" key="button-close" />
        </Button>
      </Modal.Footer>
    </Modal>
  );
}

export default DocPreview;

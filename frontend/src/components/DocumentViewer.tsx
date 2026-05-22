import { ChevronLeft, ChevronRight, FileText, Loader2, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Document as PDFDocument, Page, pdfjs } from "react-pdf";
import "react-pdf/dist/Page/AnnotationLayer.css";
import "react-pdf/dist/Page/TextLayer.css";
import { getDocumentUrl } from "../lib/api";
import type { Citation, Document } from "../types";
import { Button } from "./ui/button";

pdfjs.GlobalWorkerOptions.workerSrc = new URL(
	"pdfjs-dist/build/pdf.worker.min.mjs",
	import.meta.url,
).toString();

const MIN_WIDTH = 280;
const MAX_WIDTH = 700;
const DEFAULT_WIDTH = 400;

interface DocumentViewerProps {
	documents: Document[];
	activeId: string | null;
	onSelectDocument: (id: string) => void;
	activeCitation: Citation | null;
	/** All citations for the active document — used to highlight every cited
	 * quote on the current page and to flag pages that hold other highlights. */
	documentCitations?: Citation[];
	mobileOpen?: boolean;
	onCloseMobile?: () => void;
}

function normalize(text: string): string {
	return text.replace(/\s+/g, " ").trim().toLowerCase();
}

export function DocumentViewer({
	documents,
	activeId,
	onSelectDocument,
	activeCitation,
	documentCitations = [],
	mobileOpen = false,
	onCloseMobile,
}: DocumentViewerProps) {
	const [numPages, setNumPages] = useState<number>(0);
	const [currentPage, setCurrentPage] = useState(1);
	const [pdfLoading, setPdfLoading] = useState(true);
	const [pdfError, setPdfError] = useState<string | null>(null);
	const [width, setWidth] = useState(DEFAULT_WIDTH);
	const [dragging, setDragging] = useState(false);
	const containerRef = useRef<HTMLDivElement>(null);
	const scrollRef = useRef<HTMLDivElement>(null);

	const activeDocument = useMemo(
		() => documents.find((d) => d.id === activeId) ?? null,
		[documents, activeId],
	);

	// Reset the PDF view when the active document changes. Land on the cited
	// page if the active citation belongs to this document, otherwise page 1.
	// (Both this and the citation effect below derive the page from the same
	// citation, so they agree instead of racing — the previous bug landed
	// cross-document citations on page 1.)
	// biome-ignore lint/correctness/useExhaustiveDependencies: re-run only when the active document changes
	useEffect(() => {
		setNumPages(0);
		setPdfLoading(true);
		setCurrentPage(
			activeCitation && activeCitation.document_id === activeId
				? activeCitation.page
				: 1,
		);
	}, [activeId]);

	// Clicking another citation within the already-active document: jump page
	// without reloading the PDF.
	useEffect(() => {
		if (activeCitation && activeCitation.document_id === activeId) {
			setCurrentPage(activeCitation.page);
		}
	}, [activeCitation, activeId]);

	// Every cited quote that lives on the page currently shown.
	const pageHighlights = useMemo(
		() =>
			documentCitations
				.filter((c) => c.page === currentPage)
				.map((c) => normalize(c.quote))
				.filter((q) => q.length > 0),
		[documentCitations, currentPage],
	);

	// Pages (other than the current one) that contain highlights, so we can
	// flag the pagination arrows pointing toward them.
	const highlightPages = useMemo(
		() => new Set(documentCitations.map((c) => c.page)),
		[documentCitations],
	);
	const hasHighlightAbove = useMemo(
		() => [...highlightPages].some((p) => p < currentPage),
		[highlightPages, currentPage],
	);
	const hasHighlightBelow = useMemo(
		() => [...highlightPages].some((p) => p > currentPage),
		[highlightPages, currentPage],
	);

	const customTextRenderer = useCallback(
		({ str }: { str: string }) => {
			if (pageHighlights.length === 0 || !str.trim()) return str;
			const piece = normalize(str);
			if (piece.length > 2 && pageHighlights.some((h) => h.includes(piece))) {
				return `<mark class="bg-yellow-200">${str}</mark>`;
			}
			return str;
		},
		[pageHighlights],
	);

	// After the text layer renders (and our <mark>s exist), scroll the first
	// highlight into view so the user doesn't have to hunt for it.
	const scrollToFirstHighlight = useCallback(() => {
		const mark = scrollRef.current?.querySelector("mark");
		mark?.scrollIntoView({ block: "center", behavior: "smooth" });
	}, []);

	const handleMouseDown = useCallback(
		(e: React.MouseEvent) => {
			e.preventDefault();
			setDragging(true);

			const startX = e.clientX;
			const startWidth = width;

			const handleMouseMove = (moveEvent: MouseEvent) => {
				const delta = startX - moveEvent.clientX;
				const newWidth = Math.min(
					MAX_WIDTH,
					Math.max(MIN_WIDTH, startWidth + delta),
				);
				setWidth(newWidth);
			};

			const handleMouseUp = () => {
				setDragging(false);
				window.removeEventListener("mousemove", handleMouseMove);
				window.removeEventListener("mouseup", handleMouseUp);
			};

			window.addEventListener("mousemove", handleMouseMove);
			window.addEventListener("mouseup", handleMouseUp);
		},
		[width],
	);

	const pdfPageWidth = width - 48; // account for px-4 padding on each side

	const mobileDrawer = `max-lg:!fixed max-lg:!inset-y-0 max-lg:!right-0 max-lg:!z-40 max-lg:!w-[88vw] max-lg:!max-w-[420px] max-lg:shadow-2xl max-lg:transition-transform max-lg:duration-200 ${
		mobileOpen ? "max-lg:!translate-x-0" : "max-lg:!translate-x-full"
	}`;

	if (!activeDocument) {
		return (
			<div
				style={{ width }}
				className={`flex h-full flex-shrink-0 flex-col items-center justify-center border-l border-neutral-200 bg-neutral-50 ${mobileDrawer}`}
			>
				<FileText className="mb-3 h-10 w-10 text-neutral-300" />
				<p className="text-sm text-neutral-400">No document uploaded</p>
			</div>
		);
	}

	const pdfUrl = getDocumentUrl(activeDocument.id);

	return (
		<div
			ref={containerRef}
			style={{ width }}
			className={`relative flex h-full flex-shrink-0 flex-col border-l border-neutral-200 bg-white ${mobileDrawer}`}
		>
			<div
				className={`absolute top-0 left-0 z-10 h-full w-1.5 cursor-col-resize transition-colors hover:bg-neutral-300 ${
					dragging ? "bg-neutral-400" : ""
				}`}
				onMouseDown={handleMouseDown}
			/>

			<div className="flex items-start gap-2 border-b border-neutral-100 px-4 py-3">
				<div className="min-w-0 flex-1">
					{documents.length > 1 ? (
						<select
							value={activeDocument.id}
							onChange={(e) => onSelectDocument(e.target.value)}
							className="w-full truncate rounded-md border border-neutral-200 bg-white px-2 py-1 text-sm font-medium text-neutral-800"
						>
							{documents.map((d) => (
								<option key={d.id} value={d.id}>
									{d.filename}
								</option>
							))}
						</select>
					) : (
						<p className="truncate text-sm font-medium text-neutral-800">
							{activeDocument.filename}
						</p>
					)}
					<p className="mt-0.5 text-xs text-neutral-400">
						{activeDocument.page_count} page
						{activeDocument.page_count !== 1 ? "s" : ""}
					</p>
				</div>
				{onCloseMobile && (
					<button
						type="button"
						aria-label="Close document"
						className="rounded-md p-1 text-neutral-400 hover:bg-neutral-100 lg:hidden"
						onClick={onCloseMobile}
					>
						<X className="h-4 w-4" />
					</button>
				)}
			</div>

			<div ref={scrollRef} className="flex-1 overflow-y-auto p-4">
				{pdfError && (
					<div className="rounded-lg bg-red-50 p-3 text-sm text-red-600">
						{pdfError}
					</div>
				)}

				<PDFDocument
					key={activeDocument.id}
					file={pdfUrl}
					onLoadSuccess={({ numPages: pages }) => {
						setNumPages(pages);
						setPdfLoading(false);
						setPdfError(null);
					}}
					onLoadError={(error) => {
						setPdfError(`Failed to load PDF: ${error.message}`);
						setPdfLoading(false);
					}}
					loading={
						<div className="flex items-center justify-center py-12">
							<Loader2 className="h-6 w-6 animate-spin text-neutral-400" />
						</div>
					}
				>
					{!pdfLoading && !pdfError && (
						<Page
							pageNumber={currentPage}
							width={pdfPageWidth}
							customTextRenderer={customTextRenderer}
							onRenderTextLayerSuccess={scrollToFirstHighlight}
							loading={
								<div className="flex items-center justify-center py-12">
									<Loader2 className="h-5 w-5 animate-spin text-neutral-300" />
								</div>
							}
						/>
					)}
				</PDFDocument>
			</div>

			{numPages > 0 && (
				<div className="flex items-center justify-center gap-3 border-t border-neutral-100 px-4 py-2.5">
					<Button
						variant="ghost"
						size="icon"
						title={
							hasHighlightAbove ? "More highlights on earlier pages" : undefined
						}
						className={`h-7 w-7 ${
							hasHighlightAbove
								? "bg-yellow-200 ring-1 ring-yellow-400 hover:bg-yellow-300"
								: ""
						}`}
						disabled={currentPage <= 1}
						onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
					>
						<ChevronLeft className="h-4 w-4" />
					</Button>
					<span className="text-xs text-neutral-500">
						Page {currentPage} of {numPages}
					</span>
					<Button
						variant="ghost"
						size="icon"
						title={
							hasHighlightBelow ? "More highlights on later pages" : undefined
						}
						className={`h-7 w-7 ${
							hasHighlightBelow
								? "bg-yellow-200 ring-1 ring-yellow-400 hover:bg-yellow-300"
								: ""
						}`}
						disabled={currentPage >= numPages}
						onClick={() => setCurrentPage((p) => Math.min(numPages, p + 1))}
					>
						<ChevronRight className="h-4 w-4" />
					</Button>
				</div>
			)}
		</div>
	);
}

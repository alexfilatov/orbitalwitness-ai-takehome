import { FileText, Menu } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ChatSidebar } from "./components/ChatSidebar";
import { ChatWindow } from "./components/ChatWindow";
import { DocumentViewer } from "./components/DocumentViewer";
import { TooltipProvider } from "./components/ui/tooltip";
import { useConversations } from "./hooks/use-conversations";
import { useDocuments } from "./hooks/use-document";
import { useMessages } from "./hooks/use-messages";
import { sha256 } from "./lib/utils";
import type { Citation } from "./types";

export default function App() {
	const {
		conversations,
		selectedId,
		loading: conversationsLoading,
		create,
		select,
		remove,
		refresh: refreshConversations,
	} = useConversations();

	const {
		messages,
		loading: messagesLoading,
		error: messagesError,
		streaming,
		streamingContent,
		send,
	} = useMessages(selectedId);

	const {
		documents,
		activeId,
		setActiveId,
		upload,
		refresh: refreshDocuments,
	} = useDocuments(selectedId);

	const [activeCitation, setActiveCitation] = useState<Citation | null>(null);
	const [navOpen, setNavOpen] = useState(false);
	const [docOpen, setDocOpen] = useState(false);
	const [uploadProgress, setUploadProgress] = useState<{
		done: number;
		total: number;
		name: string;
	} | null>(null);
	const [uploadNotice, setUploadNotice] = useState<string | null>(null);

	// Every citation across the conversation that points at the active document
	// — drives highlighting and the "more highlights" pagination markers.
	const documentCitations = useMemo(() => {
		if (!activeId) return [];
		return messages.flatMap((m) =>
			(m.citations ?? []).filter((c) => c.document_id === activeId),
		);
	}, [messages, activeId]);

	// Reset transient view state when switching conversations.
	// biome-ignore lint/correctness/useExhaustiveDependencies: reset only on conversation change
	useEffect(() => {
		setActiveCitation(null);
		setNavOpen(false);
		setDocOpen(false);
		setUploadNotice(null);
	}, [selectedId]);

	const handleSend = useCallback(
		async (content: string) => {
			await send(content);
			refreshConversations();
		},
		[send, refreshConversations],
	);

	const handleUpload = useCallback(
		async (files: File[]) => {
			setUploadNotice(null);
			// Identity is the SHA-256 of the bytes, not the filename — so the same
			// file is caught even if renamed, and two different files sharing a name
			// are still allowed. Skip non-PDFs, anything already in the conversation,
			// and repeats within this same drop. The backend enforces the same rule.
			const present = new Set(
				documents.map((d) => d.content_hash).filter(Boolean) as string[],
			);
			const seen = new Set<string>();
			const skipped: string[] = [];
			const pdfs: File[] = [];
			for (const f of files) {
				const isPdf =
					f.type === "application/pdf" || f.name.toLowerCase().endsWith(".pdf");
				if (!isPdf) continue;
				const hash = await sha256(f);
				if (present.has(hash) || seen.has(hash)) {
					skipped.push(f.name);
					continue;
				}
				seen.add(hash);
				pdfs.push(f);
			}
			if (skipped.length > 0) {
				setUploadNotice(`Already added, skipped: ${skipped.join(", ")}`);
			}
			if (pdfs.length === 0) return;
			// Upload sequentially: the hook shares one `uploading` flag and the
			// backend ingests on one DB session, so concurrent uploads would race.
			let uploaded = false;
			try {
				for (const [i, file] of pdfs.entries()) {
					setUploadProgress({ done: i, total: pdfs.length, name: file.name });
					const doc = await upload(file);
					if (doc) uploaded = true;
				}
			} finally {
				setUploadProgress(null);
			}
			if (uploaded) {
				refreshDocuments();
				refreshConversations();
			}
		},
		[upload, refreshDocuments, refreshConversations, documents],
	);

	const handleCreate = useCallback(async () => {
		await create();
		setNavOpen(false);
	}, [create]);

	const handleSelect = useCallback(
		(id: string) => {
			select(id);
			setNavOpen(false);
		},
		[select],
	);

	const handleCitationClick = useCallback(
		(citation: Citation) => {
			setActiveId(citation.document_id);
			setActiveCitation(citation);
			setDocOpen(true);
		},
		[setActiveId],
	);

	const activeConversation = conversations.find((c) => c.id === selectedId);

	return (
		<TooltipProvider delayDuration={200}>
			<div className="flex h-screen bg-neutral-50">
				{navOpen && (
					<button
						type="button"
						aria-label="Close menu"
						className="fixed inset-0 z-30 bg-black/40 lg:hidden"
						onClick={() => setNavOpen(false)}
					/>
				)}

				<ChatSidebar
					conversations={conversations}
					selectedId={selectedId}
					loading={conversationsLoading}
					onSelect={handleSelect}
					onCreate={handleCreate}
					onDelete={remove}
					mobileOpen={navOpen}
				/>

				<div className="flex min-h-0 min-w-0 flex-1 flex-col">
					<div className="flex items-center gap-2 border-b border-neutral-200 bg-white p-2 lg:hidden">
						<button
							type="button"
							aria-label="Open conversations"
							className="rounded-md p-2 text-neutral-700 hover:bg-neutral-100"
							onClick={() => setNavOpen(true)}
						>
							<Menu className="h-5 w-5" />
						</button>
						<span className="min-w-0 flex-1 truncate text-sm font-medium text-neutral-800">
							{activeConversation?.title ?? "Orbital"}
						</span>
						{documents.length > 0 && (
							<button
								type="button"
								className="flex items-center gap-1 rounded-md px-2 py-1.5 text-xs text-neutral-600 hover:bg-neutral-100"
								onClick={() => setDocOpen(true)}
							>
								<FileText className="h-4 w-4" />
								Document
							</button>
						)}
					</div>

					<ChatWindow
						messages={messages}
						loading={messagesLoading}
						error={messagesError}
						streaming={streaming}
						streamingContent={streamingContent}
						hasDocument={documents.length > 0}
						conversationId={selectedId}
						onSend={handleSend}
						onUpload={handleUpload}
						onCitationClick={handleCitationClick}
						uploadProgress={uploadProgress}
						uploadNotice={uploadNotice}
					/>
				</div>

				{docOpen && (
					<button
						type="button"
						aria-label="Close document"
						className="fixed inset-0 z-30 bg-black/40 lg:hidden"
						onClick={() => setDocOpen(false)}
					/>
				)}

				<DocumentViewer
					documents={documents}
					activeId={activeId}
					onSelectDocument={setActiveId}
					activeCitation={activeCitation}
					documentCitations={documentCitations}
					mobileOpen={docOpen}
					onCloseMobile={() => setDocOpen(false)}
				/>
			</div>
		</TooltipProvider>
	);
}

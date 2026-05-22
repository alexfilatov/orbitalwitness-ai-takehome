import { Loader2, Upload } from "lucide-react";
import {
	type DragEvent,
	type ReactNode,
	useEffect,
	useRef,
	useState,
} from "react";
import type { Message } from "../types";
import { ChatInput } from "./ChatInput";
import { EmptyState } from "./EmptyState";
import { MessageBubble, StreamingBubble } from "./MessageBubble";

interface ChatWindowProps {
	messages: Message[];
	loading: boolean;
	error: string | null;
	streaming: boolean;
	streamingContent: string;
	hasDocument: boolean;
	conversationId: string | null;
	onSend: (content: string) => void;
	onUpload: (files: File[]) => void;
	onCitationClick: (citation: import("../types").Citation) => void;
	uploadProgress?: { done: number; total: number; name: string } | null;
	uploadNotice?: string | null;
}

export function ChatWindow({
	messages,
	loading,
	error,
	streaming,
	streamingContent,
	hasDocument,
	conversationId,
	onSend,
	onUpload,
	onCitationClick,
	uploadProgress,
	uploadNotice,
}: ChatWindowProps) {
	const scrollRef = useRef<HTMLDivElement>(null);
	const [dragging, setDragging] = useState(false);
	// Count enter/leave so nested children don't flicker the overlay off.
	const dragDepth = useRef(0);

	// Auto-scroll to bottom when new messages arrive or during streaming
	const messagesLength = messages.length;
	// biome-ignore lint/correctness/useExhaustiveDependencies: messages and streamingContent are intentional triggers for auto-scroll
	useEffect(() => {
		if (scrollRef.current) {
			scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
		}
	}, [messagesLength, streamingContent]);

	// No conversation selected
	if (!conversationId) {
		return (
			<div className="flex flex-1 items-center justify-center bg-neutral-50">
				<div className="text-center">
					<p className="text-sm text-neutral-400">
						Select a conversation or create a new one
					</p>
				</div>
			</div>
		);
	}

	// Loading messages
	if (loading) {
		return (
			<div className="flex flex-1 items-center justify-center bg-white">
				<Loader2 className="h-6 w-6 animate-spin text-neutral-400" />
			</div>
		);
	}

	const hasFiles = (e: DragEvent) =>
		Array.from(e.dataTransfer.types).includes("Files");

	const onDragEnter = (e: DragEvent) => {
		if (!hasFiles(e)) return;
		e.preventDefault();
		dragDepth.current += 1;
		setDragging(true);
	};
	const onDragOver = (e: DragEvent) => {
		if (hasFiles(e)) e.preventDefault();
	};
	const onDragLeave = (e: DragEvent) => {
		if (!hasFiles(e)) return;
		e.preventDefault();
		dragDepth.current -= 1;
		if (dragDepth.current <= 0) {
			dragDepth.current = 0;
			setDragging(false);
		}
	};
	const onDrop = (e: DragEvent) => {
		e.preventDefault();
		dragDepth.current = 0;
		setDragging(false);
		const files = Array.from(e.dataTransfer.files);
		if (files.length > 0) onUpload(files);
	};

	// One shell for both the empty and populated states, so drag-and-drop
	// works anywhere in the chat window regardless of how many docs exist.
	const shell = (body: ReactNode) => (
		<div
			className="relative flex min-h-0 flex-1 flex-col bg-white"
			onDragEnter={onDragEnter}
			onDragOver={onDragOver}
			onDragLeave={onDragLeave}
			onDrop={onDrop}
		>
			{body}

			{uploadNotice && !uploadProgress && (
				<div className="border-t border-neutral-100 px-4 py-2 text-xs text-amber-700 bg-amber-50">
					{uploadNotice}
				</div>
			)}

			{uploadProgress && (
				<div className="border-t border-neutral-100 px-4 py-2.5">
					<div className="mb-1 flex items-center gap-2 text-xs text-neutral-600">
						<Loader2 className="h-3.5 w-3.5 animate-spin text-neutral-400" />
						<span className="truncate">
							Indexing {uploadProgress.done + 1} of {uploadProgress.total} —{" "}
							{uploadProgress.name}
						</span>
					</div>
					<div className="h-1 w-full overflow-hidden rounded-full bg-neutral-100">
						<div
							className="h-full rounded-full bg-neutral-700 transition-all"
							style={{
								width: `${(uploadProgress.done / uploadProgress.total) * 100}%`,
							}}
						/>
					</div>
					<p className="mt-1 text-[11px] text-neutral-400">
						Extracting and embedding text — you can ask questions once this
						finishes.
					</p>
				</div>
			)}

			<ChatInput
				onSend={onSend}
				onUpload={onUpload}
				disabled={streaming || !!uploadProgress}
				busy={!!uploadProgress}
			/>

			{dragging && (
				<div className="pointer-events-none absolute inset-2 z-20 flex flex-col items-center justify-center rounded-xl border-2 border-dashed border-neutral-400 bg-white/85 backdrop-blur-sm">
					<Upload className="mb-3 h-10 w-10 text-neutral-500" />
					<p className="text-sm font-medium text-neutral-700">
						Drop PDFs to add them to this conversation
					</p>
					<p className="mt-1 text-xs text-neutral-400">One or more files</p>
				</div>
			)}
		</div>
	);

	// Empty conversation - show upload prompt
	if (messages.length === 0 && !streaming) {
		return shell(
			<div className="flex flex-1 items-center justify-center">
				{hasDocument ? (
					<div className="text-center">
						<p className="text-sm text-neutral-500">
							Document uploaded. Ask a question, or drop in more PDFs.
						</p>
					</div>
				) : (
					<EmptyState onUpload={onUpload} />
				)}
			</div>,
		);
	}

	return shell(
		<>
			{error && (
				<div className="mx-4 mt-2 rounded-lg bg-red-50 px-4 py-2 text-sm text-red-600">
					{error}
				</div>
			)}

			<div ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto px-6 py-4">
				<div className="mx-auto max-w-2xl space-y-1">
					{messages.map((message) => (
						<MessageBubble
							key={message.id}
							message={message}
							onCitationClick={onCitationClick}
						/>
					))}
					{streaming && <StreamingBubble content={streamingContent} />}
				</div>
			</div>
		</>,
	);
}

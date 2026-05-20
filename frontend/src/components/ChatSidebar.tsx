import { AnimatePresence, motion } from "framer-motion";
import { MessageSquarePlus, Trash2 } from "lucide-react";
import { relativeTime } from "../lib/utils";
import type { Conversation } from "../types";
import { Button } from "./ui/button";
import { ScrollArea } from "./ui/scroll-area";

interface ChatSidebarProps {
	conversations: Conversation[];
	selectedId: string | null;
	loading: boolean;
	onSelect: (id: string) => void;
	onCreate: () => void;
	onDelete: (id: string) => void;
	mobileOpen?: boolean;
}

export function ChatSidebar({
	conversations,
	selectedId,
	loading,
	onSelect,
	onCreate,
	onDelete,
	mobileOpen = false,
}: ChatSidebarProps) {
	return (
		<div
			className={`flex h-full w-[250px] flex-shrink-0 flex-col border-r border-neutral-200 bg-white max-lg:!fixed max-lg:!inset-y-0 max-lg:!left-0 max-lg:!z-40 max-lg:shadow-2xl max-lg:transition-transform max-lg:duration-200 ${
				mobileOpen ? "max-lg:!translate-x-0" : "max-lg:!-translate-x-full"
			}`}
		>
			<div className="flex items-center justify-between border-b border-neutral-100 p-3">
				<span className="text-sm font-semibold text-neutral-700">Chats</span>
				<Button variant="ghost" size="icon" onClick={onCreate} title="New chat">
					<MessageSquarePlus className="h-4 w-4" />
				</Button>
			</div>

			<ScrollArea className="flex-1">
				<div className="p-2">
					{loading && conversations.length === 0 && (
						<div className="space-y-2 p-2">
							{[1, 2, 3].map((i) => (
								<div key={i} className="animate-pulse space-y-1">
									<div className="h-4 w-3/4 rounded bg-neutral-100" />
									<div className="h-3 w-1/2 rounded bg-neutral-50" />
								</div>
							))}
						</div>
					)}

					{!loading && conversations.length === 0 && (
						<p className="px-2 py-8 text-center text-xs text-neutral-400">
							No conversations yet
						</p>
					)}

					<AnimatePresence initial={false}>
						{conversations.map((conversation) => (
							<motion.div
								key={conversation.id}
								initial={{ opacity: 0, height: 0 }}
								animate={{ opacity: 1, height: "auto" }}
								exit={{ opacity: 0, height: 0 }}
								transition={{ duration: 0.15 }}
								className="group relative"
							>
								<button
									type="button"
									className={`flex w-full items-center rounded-lg py-2.5 pr-9 pl-3 text-left transition-colors ${
										selectedId === conversation.id
											? "bg-neutral-100"
											: "hover:bg-neutral-50"
									}`}
									onClick={() => onSelect(conversation.id)}
								>
									<div className="min-w-0 flex-1 overflow-hidden">
										<p className="truncate text-sm font-medium text-neutral-800">
											{conversation.title}
										</p>
										<p className="mt-0.5 text-xs text-neutral-400">
											{relativeTime(conversation.updated_at)}
										</p>
									</div>
								</button>
								<button
									type="button"
									aria-label="Delete conversation"
									title="Delete conversation"
									className="absolute top-1/2 right-2 -translate-y-1/2 rounded p-1 text-neutral-400 opacity-0 transition-opacity hover:bg-neutral-200 hover:text-red-500 focus:opacity-100 group-hover:opacity-100"
									onClick={(e) => {
										e.stopPropagation();
										onDelete(conversation.id);
									}}
								>
									<Trash2 className="h-3.5 w-3.5" />
								</button>
							</motion.div>
						))}
					</AnimatePresence>
				</div>
			</ScrollArea>
		</div>
	);
}

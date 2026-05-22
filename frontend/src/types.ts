export interface Conversation {
	id: string;
	title: string;
	created_at: string;
	updated_at: string;
	has_document: boolean;
}

export interface Citation {
	chunk_id: string;
	document_id: string;
	document: string;
	page: number;
	quote: string;
}

export interface Message {
	id: string;
	conversation_id: string;
	role: "user" | "assistant" | "system";
	content: string;
	sources_cited: number;
	citations: Citation[];
	created_at: string;
}

export interface Document {
	id: string;
	conversation_id: string;
	filename: string;
	page_count: number;
	content_hash?: string | null;
	uploaded_at: string;
}

export interface ConversationDetail extends Conversation {
	documents: Document[];
}

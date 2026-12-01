export type DocFormat = "pdf" | "docx" | "xlsx";
export type PaperSize = "A4" | "F4";

export interface DocumentRunItem {
  id: string;
  doc_type: string;
  format: string;
  status: string;
  document_number: string | null;
  output_path: string;
  output_hash: string;
  is_stale: boolean;
  generated_at: string;
}

export interface DocDetail {
  runs: DocumentRunItem[];
}

export type DocScopeKind = "event" | "room" | "room_session" | "staff" | "class";

export interface DocCatalogType {
  id: string;
  code: string;
  title: string;
  category: string;
  scope: DocScopeKind;
  formats: DocFormat[];
  numbered: boolean;
  ready: boolean;
  missing: string[];
}

export interface DocCatalog {
  plan_version: number | null;
  types: DocCatalogType[];
  scope_options: Record<"room" | "room_session" | "staff" | "class", { id: string; label: string }[]>;
}

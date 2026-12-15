import type { Controls } from './control-types.ts';
import type { ProjectLink } from './links.ts';
import type { ProjectStatus } from './status.ts';

export type ProjectRow = {
  key: string; id: string; name: string; kind: string; components: string[];
  parent_key?: string; location: string; manifest_version: number; runtime_support: string;
  identity_state: string; owner: string | null; repository: string | null;
  documentation: { readme: string; index: string };
  inventory_freshness?: string; controls?: Controls; status?: ProjectStatus; links?: ProjectLink[];
};
export type Snapshot = {
  schema_version: number; server_time?: number;
  status_capacity?: { limited: boolean }; observed_at?: number;
  last_success_at?: number; freshness: string; complete: boolean;
  truncated: boolean; rows: ProjectRow[]; diagnostics: { code: string }[];
};

// Join only on the collector's pinned identity. A retained child must never
// attach to a replacement checkout that happens to have the same name.
export function applications(rows: ProjectRow[]) {
  const roots = rows.filter(row => !row.parent_key).map(row => ({ row, members: [] as ProjectRow[] }));
  const byKey = new Map(roots.map(group => [group.row.key, group]));
  for (const row of rows) {
    if (row.parent_key) byKey.get(row.parent_key)?.members.push(row);
  }
  return roots;
}

// Deterministic three-column layout (domains, pages, anchors), ordered by id.

export type NodeColumn = 'domain' | 'page' | 'anchor';

export interface LayoutInput {
  id: string;
  type: string;
}

export interface Point {
  x: number;
  y: number;
}

export const COLUMN_ORDER: readonly NodeColumn[] = ['domain', 'page', 'anchor'];

export const NODE_WIDTH: Record<NodeColumn, number> = {
  domain: 180,
  page: 300,
  anchor: 320,
};

export const COLUMN_GAP = 140;
export const ROW_GAP = 116;
export const TOP_PADDING = 32;
export const LEFT_PADDING = 32;

export function columnX(column: NodeColumn): number {
  let x = LEFT_PADDING;
  for (const name of COLUMN_ORDER) {
    if (name === column) return x;
    x += NODE_WIDTH[name] + COLUMN_GAP;
  }
  return x;
}

export function compareIds(a: string, b: string): number {
  if (a < b) return -1;
  if (a > b) return 1;
  return 0;
}

export function sortColumnIds(ids: string[]): string[] {
  return [...ids].sort(compareIds);
}

export function columnForType(type: string): NodeColumn | null {
  if (type === 'domain' || type === 'page' || type === 'anchor') return type;
  return null;
}

// Returns one position per node: column by type, row by sorted id.
export function layoutNodes(nodes: LayoutInput[]): Map<string, Point> {
  const columns: Record<NodeColumn, Set<string>> = {
    domain: new Set<string>(),
    page: new Set<string>(),
    anchor: new Set<string>(),
  };
  for (const node of nodes) {
    const column = columnForType(node.type);
    if (column === null) {
      throw new Error(`unknown graph node type: ${node.type}`);
    }
    columns[column].add(node.id);
  }
  const positions = new Map<string, Point>();
  for (const column of COLUMN_ORDER) {
    const ids = sortColumnIds([...columns[column]]);
    ids.forEach((id, index) => {
      positions.set(id, {
        x: columnX(column),
        y: TOP_PADDING + index * ROW_GAP,
      });
    });
  }
  return positions;
}

export function layoutBounds(nodes: LayoutInput[]): { width: number; height: number } {
  const columns: Record<NodeColumn, number> = { domain: 0, page: 0, anchor: 0 };
  const seen: Record<NodeColumn, Set<string>> = {
    domain: new Set<string>(),
    page: new Set<string>(),
    anchor: new Set<string>(),
  };
  for (const node of nodes) {
    const column = columnForType(node.type);
    if (column === null) continue;
    seen[column].add(node.id);
  }
  for (const column of COLUMN_ORDER) columns[column] = seen[column].size;
  const maxRows = Math.max(1, columns.domain, columns.page, columns.anchor);
  const lastColumn = COLUMN_ORDER[COLUMN_ORDER.length - 1];
  return {
    width: columnX(lastColumn) + NODE_WIDTH[lastColumn] + LEFT_PADDING,
    height: TOP_PADDING * 2 + Math.max(0, maxRows - 1) * ROW_GAP + 96,
  };
}

/* ══ Connector geometry ═══════════════════════════════════════════════════
   The line from the picked segment to the detail panel.

   It is computed from where things will be once the motion has ended, not
   from where they are while it runs: a transform that is still being
   interpolated cannot be read back from the page, and a connector that
   chased it would trail the segment it belongs to. The page therefore hands
   over two points in its own pixel space and nothing here touches the DOM. */

export interface ConnectorPoint {
  x: number
  y: number
}

/** A curve from one point to another that leaves both ends level: it starts
    along the segment's radius and arrives square on the panel's edge. */
export function connectorPath(from: ConnectorPoint, to: ConnectorPoint): string {
  const reach = Math.abs(to.x - from.x) / 2
  const at = (n: number): string => n.toFixed(2)
  return [
    `M ${at(from.x)} ${at(from.y)}`,
    `C ${at(from.x + reach)} ${at(from.y)}, ${at(to.x - reach)} ${at(to.y)}, ${at(to.x)} ${at(to.y)}`,
  ].join(' ')
}

/** The numbers in a path, in order: [x0, y0, cx1, cy1, cx2, cy2, x1, y1]. */
export function connectorNumbers(path: string): number[] {
  return path.match(/-?\d+(\.\d+)?/g)?.map(Number) ?? []
}

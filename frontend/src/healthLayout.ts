/* ══ Overview layout ═════════════════════════════════════════════════════
   How the ring and the detail panel share the width.

   At rest the ring is centred in the full width. With a dimension picked it
   slides left by half the panel's width, which puts it in the middle of
   everything left of the panel: the air on its left and the air between it
   and the panel are then equal, and the motion is one transform, not a
   relayout.

   Below the width where a ring of full size and a panel of a readable size
   no longer fit together, the panel goes under the ring instead and nothing
   slides. The ring is the same width either way, so there is no jump at the
   threshold: only whether the panel sits beside the ring changes. */

import { BIG, CX, EMPHASIS, H, W } from './ringGeometry'
import type { ConnectorPoint } from './connectorGeometry'

export const OVERVIEW_GAP = 24
export const RING_MAX = 400
export const PANEL_MIN = 300
export const PANEL_MAX = 440

export interface OverviewLayout {
  /** the ring's drawn width */
  ringWidth: number
  /** ring and panel side by side, with a connector between them */
  sideBySide: boolean
  panelWidth: number
  /** how far the ring slides left while a dimension is picked, in px */
  shift: number
}

export function overviewLayout(width: number): OverviewLayout {
  const w = Number.isFinite(width) ? Math.max(0, width) : 0
  const ringWidth = Math.min(RING_MAX, w)
  const room = w - OVERVIEW_GAP - ringWidth
  if (room < PANEL_MIN) return { ringWidth, sideBySide: false, panelWidth: w, shift: 0 }
  const panelWidth = Math.min(PANEL_MAX, room)
  return { ringWidth, sideBySide: true, panelWidth, shift: panelWidth / 2 }
}

/** The height the ring is drawn at for a layout: the drawing keeps its
    proportions, so the height follows the width. */
export function ringHeight(layout: OverviewLayout): number {
  return (layout.ringWidth * H) / W
}

/** Where the connector starts and ends, in the overview's own px, once the
    ring has finished turning: the picked segment's outer edge at three
    o'clock, and the panel's left edge. Both are level with the ring's centre,
    so the line leaves the segment along its radius and arrives square on the
    panel.

    Null when the two are not side by side, or the ring has no width yet. */
export function connectorEnds(
  width: number,
  layout: OverviewLayout,
): { from: ConnectorPoint; to: ConnectorPoint } | null {
  if (!layout.sideBySide || layout.ringWidth <= 0) return null
  const scale = layout.ringWidth / W
  const left = (width - layout.ringWidth) / 2 - layout.shift
  const y = (H / 2) * scale
  return {
    from: { x: left + (CX + BIG * EMPHASIS) * scale, y },
    to: { x: width - layout.panelWidth, y },
  }
}

import { Popup, type Map } from 'maplibre-gl'
import { useEffect, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'

type Props = {
  map: Map
  /** Longitude and latitude. */
  at: [number, number]
  /** The popup starts at `at`, then stays with the pointer. */
  followsPointer?: boolean
  /** Gives the popup a close button and the focus. */
  onClose?: () => void
  children: ReactNode
}

const TIP_PX = 12

export function MapPopup({ map, at, followsPointer = false, onClose, children }: Props) {
  const [content] = useState(() => document.createElement('div'))
  const [lon, lat] = at

  useEffect(() => {
    const closable = onClose !== undefined
    // The credits lie over the top of the map, so a popup opens downward when it would reach them.
    const box = map.getContainer()
    const credits = box.querySelector('.maplibregl-ctrl-attrib')?.getBoundingClientRect()
    const popup = new Popup({
      // The map's own click handler decides what a click closes or opens.
      closeOnClick: false,
      closeButton: closable,
      focusAfterOpen: closable,
      offset: 12,
      maxWidth: '260px',
      // MapLibre leaves the popup's tip out of the height it makes room for.
      padding: { top: credits ? credits.bottom - box.getBoundingClientRect().top + TIP_PX : 0 },
    })
      .setDOMContent(content)
      .setLngLat([lon, lat])
      .addTo(map)
    if (followsPointer) popup.trackPointer()
    else {
      // On a short map a point can be too low to open upward and too high to open downward;
      // the map then moves up by what would be cut off.
      const cut =
        popup.getElement().getBoundingClientRect().bottom - box.getBoundingClientRect().bottom
      if (cut > 0) map.panBy([0, cut], { animate: false })
    }
    if (onClose !== undefined) popup.on('close', onClose)
    return () => {
      if (onClose !== undefined) popup.off('close', onClose)
      popup.remove()
    }
  }, [map, content, lon, lat, followsPointer, onClose])

  return createPortal(children, content)
}

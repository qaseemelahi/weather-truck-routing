import { Popup, type Map } from 'maplibre-gl'
import { useEffect, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'

type Props = {
  map: Map
  /** Longitude and latitude. */
  at: [number, number]
  /** The popup starts at `at`, then stays with the pointer and cannot be clicked. */
  followsPointer?: boolean
  onClose?: () => void
  children: ReactNode
}

export function MapPopup({ map, at, followsPointer = false, onClose, children }: Props) {
  const [content] = useState(() => document.createElement('div'))
  const [lon, lat] = at

  useEffect(() => {
    const pinned = !followsPointer
    const popup = new Popup({
      // The map's own click handler decides what a click closes or opens.
      closeOnClick: false,
      closeButton: pinned,
      focusAfterOpen: pinned,
      offset: 12,
      maxWidth: '260px',
    })
      .setDOMContent(content)
      .setLngLat([lon, lat])
      .addTo(map)
    if (followsPointer) popup.trackPointer()
    if (onClose !== undefined) popup.on('close', onClose)
    return () => {
      if (onClose !== undefined) popup.off('close', onClose)
      popup.remove()
    }
  }, [map, content, lon, lat, followsPointer, onClose])

  return createPortal(children, content)
}

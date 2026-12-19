import { create } from 'zustand'

type HourState = {
  hour: number
  setHour: (hour: number) => void
}

/** Hours after the departure hour that the heatmap shows. The map reads it outside React. */
export const useHour = create<HourState>()((set) => ({
  hour: 0,
  setHour: (hour) => set({ hour }),
}))

import { Component, type ReactNode } from 'react'

/** The form and the results stay usable when the map's code cannot be fetched or fails. */
export class MapBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    if (!this.state.failed) return this.props.children
    return (
      <div role="alert" className="grid h-full place-items-center p-4 text-center text-sm">
        <div>
          <p>The map did not load.</p>
          <button
            type="button"
            onClick={() => window.location.reload()}
            className="press mt-2 min-h-11 rounded-ui border border-edge px-4 font-medium"
          >
            Reload the page
          </button>
        </div>
      </div>
    )
  }
}

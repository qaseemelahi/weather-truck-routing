import { renderToStaticMarkup } from 'react-dom/server'
import { expect, test } from 'vitest'
import { ApiError } from '../../api/client'
import { PlanError } from './PlanError'

function shown(code: string): string {
  const error = new ApiError(code, 'It did not work.', null)
  return renderToStaticMarkup(<PlanError error={error} onRetry={() => {}} />)
}

test('failure that may pass next time offers to try again', () => {
  expect(shown('upstream_failed')).toContain('Try again')
  expect(shown('network')).toContain('Try again')
})

test('trip the router cannot drive points back to the form instead', () => {
  expect(shown('no_route')).not.toContain('Try again')
  expect(shown('no_route')).toContain('Change the origin or destination above.')
})

import { Component, type ErrorInfo, type ReactNode } from 'react'
import { ArrowCounterClockwise, Warning } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'

interface Props { children: ReactNode; label?: string }
interface State { error: Error | null }

export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('UI error', error, info.componentStack)
  }

  render() {
    const { error } = this.state
    if (!error) return this.props.children
    return (
      <div role="alert" className="coming-soon m-4 gap-3">
        <Warning className="size-8 text-warning" />
        <h2 className="text-lg font-semibold">{this.props.label ?? 'Something broke'}</h2>
        <p className="mono max-w-md text-xs text-muted-foreground">{error.message}</p>
        <Button variant="outline" size="sm" onClick={() => this.setState({ error: null })}>
          <ArrowCounterClockwise /> Try again
        </Button>
      </div>
    )
  }
}

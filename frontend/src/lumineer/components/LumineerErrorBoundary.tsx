import { Component, type ErrorInfo, type ReactNode } from "react";

interface Props {
  children: ReactNode;
  fallback?: ReactNode;
  label?: string;
}

interface State {
  hasError: boolean;
  message: string;
}

/** Per-card / per-section / per-3D-scene error boundary with calm static fallback. */
export class LumineerErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false, message: "" };

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, message: error?.message || "Unexpected rendering issue." };
  }

  componentDidCatch(_error: Error, _info: ErrorInfo): void {
    /* keep raw stack traces out of UI */
  }

  render() {
    if (this.state.hasError) {
      if (this.props.fallback) return this.props.fallback;
      return (
        <div className="lm-card" role="alert" style={{ padding: 20 }}>
          <b style={{ display: "block", fontSize: 16 }}>{this.props.label ?? "This panel"} could not render</b>
          <p style={{ margin: "6px 0 12px", fontSize: 15, color: "var(--lm-ink-72)" }}>{this.state.message}</p>
          <button
            type="button"
            className="lm-btn"
            onClick={() => this.setState({ hasError: false, message: "" })}
          >
            Try again
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

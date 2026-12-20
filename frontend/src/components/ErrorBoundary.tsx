import { Component, type ErrorInfo, type ReactNode } from "react";

interface State {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends Component<{ children: ReactNode }, State> {
  state: State = { hasError: false, message: "" };

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, message: error?.message || "An unexpected interface error occurred." };
  }

  componentDidCatch(_error: Error, _info: ErrorInfo): void {
    /* intentionally suppress raw stack traces from the UI */
  }

  render() {
    if (this.state.hasError) {
      return (
        <main className="login" role="alert" style={{ padding: 32 }}>
          <div className="login__card" style={{ maxWidth: 480, margin: "0 auto" }}>
            <h1>Something went wrong</h1>
            <p className="muted" style={{ marginTop: 8 }}>
              {this.state.message}
            </p>
            <div style={{ display: "flex", gap: 8, marginTop: 20 }}>
              <button
                type="button"
                className="button button--primary"
                onClick={() => {
                  this.setState({ hasError: false, message: "" });
                  window.location.assign("/");
                }}
              >
                Reload workspace
              </button>
              <button
                type="button"
                className="button button--secondary"
                onClick={() => this.setState({ hasError: false, message: "" })}
              >
                Try again
              </button>
            </div>
          </div>
        </main>
      );
    }
    return this.props.children;
  }
}

import { Component, type ErrorInfo, type ReactNode } from "react";

interface Props {
  children: ReactNode;
}

interface State {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false, message: "" };

  static getDerivedStateFromError(error: Error): State {
    return {
      hasError: true,
      message: error.message || "Terjadi kesalahan pada antarmuka.",
    };
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    if (import.meta.env.DEV) {
      console.error("UI ErrorBoundary:", error, info);
    }
  }

  render() {
    if (this.state.hasError) {
      return (
        <main className="uc-fatal">
          <section className="uc-panel" role="alert">
            <div className="uc-panel-head">
              <h2>Antarmuka mengalami gangguan</h2>
            </div>
            <div className="uc-panel-body uc-stack">
              <p className="uc-sub">{this.state.message}</p>
              <p className="uc-sub">
                Data tersimpan tidak terpengaruh. Muat ulang untuk melanjutkan.
              </p>
              <div>
                <button
                  type="button"
                  className="uc-btn uc-btn-primary uc-btn-md"
                  onClick={() => window.location.reload()}
                >
                  Muat ulang
                </button>
              </div>
            </div>
          </section>
        </main>
      );
    }
    return this.props.children;
  }
}

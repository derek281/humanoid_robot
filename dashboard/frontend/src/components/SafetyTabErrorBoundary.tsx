import {
  Component,
  type ErrorInfo,
  type ReactNode,
} from "react";

type Props = {
  children: ReactNode;
};

type State = {
  hasError: boolean;
  message: string;
};

export class SafetyTabErrorBoundary
  extends Component<Props, State> {

  state: State = {
    hasError: false,
    message: "",
  };

  static getDerivedStateFromError(
    error: unknown,
  ): State {
    return {
      hasError: true,
      message:
        error instanceof Error
          ? error.message
          : "Unknown Safety UI runtime error",
    };
  }

  componentDidCatch(
    error: unknown,
    info: ErrorInfo,
  ) {
    console.error(
      "[SafetyTabErrorBoundary]",
      error,
      info,
    );
  }

  render() {
    if (this.state.hasError) {
      return (
        <section className="dashboard-card">
          <div className="dashboard-card-title">
            Safety UI unavailable
          </div>

          <p>
            Invalid or incomplete Safety runtime data was
            received. The rest of the dashboard is still
            available.
          </p>

          <p className="hint">
            {this.state.message}
          </p>
        </section>
      );
    }

    return this.props.children;
  }
}

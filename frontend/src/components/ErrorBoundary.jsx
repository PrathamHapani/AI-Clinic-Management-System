import { Component } from "react";
import { Button } from "@/components/ui/Button";

export class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error) {
    return { error };
  }

  render() {
    if (this.state.error) {
      return (
        <div className="flex min-h-screen flex-col items-center justify-center gap-3 px-4 text-center">
          <h1 className="text-xl font-semibold text-slate-900">Something went wrong</h1>
          <p className="max-w-md text-sm text-slate-500">
            The UI hit an unexpected error. Reload the page. If this keeps happening, contact
            support — do not paste PHI into bug reports.
          </p>
          <Button onClick={() => window.location.assign("/")}>Reload</Button>
        </div>
      );
    }
    return this.props.children;
  }
}

import { Component } from "react";
import RegressionEmptyState from "./RegressionEmptyState.jsx";

export default class RegressionErrorBoundary extends Component {
  state = { hasError: false };

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch(error) {
    if (import.meta.env?.DEV) {
      console.error("Regression page render failed", error);
    }
  }

  render() {
    if (this.state.hasError) {
      return <RegressionEmptyState state="error" message="页面加载失败，请刷新后重试" />;
    }
    return this.props.children;
  }
}

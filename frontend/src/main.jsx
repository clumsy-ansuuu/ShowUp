import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App.jsx";
import "./index.css";

class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }
  static getDerivedStateFromError(error) {
    return { error };
  }
  render() {
    const err = this.state.error;
    if (err) {
      const msg = (err && (err.message || String(err))) || "Unknown error";
      const stack = (err && err.stack) || "";
      return (
        <div style={{ padding: 24, fontFamily: "monospace", color: "#111827", background: "#f9fafb", minHeight: "100vh" }}>
          <h2 style={{ marginTop: 0 }}>Render Error Caught</h2>
          <div style={{ fontWeight: 700, color: "#991b1b", marginBottom: 12, fontSize: 15 }}>{msg}</div>
          <pre style={{ whiteSpace: "pre-wrap", color: "#b91c1c", fontSize: 12 }}>{stack}</pre>
        </div>
      );
    }
    return this.props.children;
  }
}

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <ErrorBoundary>
      <App />
    </ErrorBoundary>
  </React.StrictMode>
);

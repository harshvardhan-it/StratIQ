import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { useDataset } from "../App";
import { Badge, Card, ErrorBox, Btn, Gauge } from "../components/ui";

const SUGGESTIONS = [
  "Why is profit declining?",
  "What is the biggest business risk?",
  "Explain the detected anomalies.",
  "What happens if expenses decrease by 10%?",
];

function money(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return `₹${Number(value).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;
}

export default function WorkspacePage() {
  const { selectedId } = useDataset();
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [contextError, setContextError] = useState("");
  const [analysis, setAnalysis] = useState(null);
  const bottomRef = useRef(null);

  const loadHistory = async () => {
    if (!selectedId) return;
    try {
      const res = await api.chatHistory(selectedId);
      setMessages(res.data || []);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadHistory();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedId]);

  useEffect(() => {
    if (!selectedId) {
      setAnalysis(null);
      return;
    }
    let cancelled = false;
    setContextError("");
    api.dashboard(selectedId)
      .then((res) => {
        if (!cancelled) setAnalysis(res.data);
      })
      .catch((err) => {
        if (!cancelled) setContextError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedId]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function send(text) {
    const question = text || input;
    if (!question.trim() || !selectedId || sending) return;
    setSending(true);
    setError("");
    const optimistic = [...messages, { role: "user", content: question }, { role: "assistant", content: "Thinking..." }];
    setMessages(optimistic);
    setInput("");
    try {
      const res = await api.chat(question, selectedId);
      setMessages([...optimistic.slice(0, -1), { role: "assistant", content: res.data.response }]);
    } catch (err) {
      setError(err.message);
      setMessages(optimistic.slice(0, -1));
    } finally {
      setSending(false);
    }
  }

  async function clearConversation() {
    if (!selectedId) return;
    setError("");
    try {
      await api.clearChat(selectedId);
      setMessages([]);
    } catch (err) {
      setError(err.message);
    }
  }

  const derived = analysis?.analysis?.kpis?.derived || {};
  const health = analysis?.analysis?.health;
  const risk = analysis?.analysis?.risk;
  const anomalies = analysis?.analysis?.anomalies || [];
  const insights = analysis?.analysis?.insights || [];
  const topAnomaly = anomalies[0];

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>AI Workspace</h1>
          <p className="muted small" style={{ marginTop: 4 }}>
            STRATIQ AI — dataset-aware answers. The model receives structured engine output; it does not compute metrics.
          </p>
        </div>
        <div className="row">
          {selectedId && <Btn className="ghost" onClick={() => setMessages([])}>New chat</Btn>}
          {selectedId && <Btn onClick={clearConversation}>Clear chat</Btn>}
        </div>
      </div>

      {!selectedId && <Card><p className="muted small">Select or upload a dataset to ask questions about it.</p></Card>}
      <ErrorBox message={error} />
      <ErrorBox message={contextError} />

      {selectedId && (
        <div className="workspace-grid">
          <Card className="chat-card">
            <div className="chat-scroll">
              {messages.length === 0 ? (
                <div className="chat-empty">
                  <strong>Ask about your business data</strong>
                  <span>Pick a prompt or write your own — answers are grounded in the diagnostic output.</span>
                  <div className="row" style={{ justifyContent: "center", marginTop: 8 }}>
                    {SUGGESTIONS.slice(0, 3).map((suggestion) => (
                      <Btn key={suggestion} className="chip tight small" onClick={() => send(suggestion)} disabled={sending}>
                        {suggestion}
                      </Btn>
                    ))}
                  </div>
                </div>
              ) : (
                messages.map((message, i) => (
                  <div key={i} className={`message-row ${message.role === "user" ? "user" : "assistant"}`}>
                    {message.role !== "user" && <img className="message-avatar-logo" src="/stratiq-logo.png" alt="STRATIQ AI" />}
                    <div className="bubble">{message.content}</div>
                  </div>
                ))
              )}
              <div ref={bottomRef} />
            </div>

            <div className="suggestions">
              {SUGGESTIONS.map((suggestion) => (
                <Btn key={suggestion} className="chip tight small" onClick={() => send(suggestion)} disabled={sending}>
                  {suggestion}
                </Btn>
              ))}
            </div>

            <div className="composer">
              <textarea
                className="composer-input"
                placeholder="Ask about your business data..."
                aria-label="Ask about your business data"
                value={input}
                onChange={(event) => setInput(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !event.shiftKey) {
                    event.preventDefault();
                    send();
                  }
                }}
              />
              <Btn className="gold" onClick={() => send()} disabled={sending || !input.trim()}>
                {sending ? "Sending..." : "Send"}
              </Btn>
            </div>
          </Card>

          <aside className="inspector">
            <Card>
              <div className="model-badge">
                <span className="status-dot" />
                <span className="model-name">Nemotron 3 Ultra</span>
                <Badge tone="gold">Live</Badge>
              </div>
              <h3 className="section-title">Dataset</h3>
              <div className="kv"><span className="k">File</span><span className="v">{analysis?.dataset?.filename || "—"}</span></div>
              <div className="kv"><span className="k">Rows / columns</span><span className="v">{analysis?.dataset?.rows ?? "—"} / {analysis?.dataset?.columns ?? "—"}</span></div>
            </Card>

            <Card>
              <h3 className="section-title">Health & risk</h3>
              {health ? (
                <>
                  <Gauge value={health.score ?? 0} label={`Business health — ${health.status}`} />
                  <div style={{ marginTop: 12 }}>
                    <div className="kv"><span className="k">Risk score</span><span className="v">{risk?.score ?? "—"} · {risk?.level ?? "—"}</span></div>
                    <div className="kv"><span className="k">Anomalies</span><span className="v">{anomalies.length}</span></div>
                  </div>
                </>
              ) : (
                <p className="tiny muted">Loading diagnostics...</p>
              )}
            </Card>

            <Card>
              <h3 className="section-title">Headline numbers</h3>
              <div className="kv"><span className="k">Revenue</span><span className="v">{money(derived.revenue)}</span></div>
              <div className="kv"><span className="k">Expenses</span><span className="v">{money(derived.expenses)}</span></div>
              <div className="kv"><span className="k">Profit</span><span className="v">{money(derived.profit)}</span></div>
              <div className="kv"><span className="k">Margin</span><span className="v">{derived.profit_margin_pct ?? "—"}%</span></div>
            </Card>

            <Card>
              <h3 className="section-title">Top anomaly</h3>
              {topAnomaly ? (
                <>
                  <div className="anomaly-line"><span><strong>{topAnomaly.metric}</strong></span><Badge tone={topAnomaly.severity === "high" ? "bad" : "gold"}>{topAnomaly.severity}</Badge></div>
                  <div className="anomaly-line"><span className="muted">{topAnomaly.period || "—"}</span></div>
                  <div className="anomaly-line"><span className="muted">Observed</span><span>{money(topAnomaly.observed)}</span></div>
                  <div className="anomaly-line"><span className="muted">Baseline</span><span>{money(topAnomaly.expected_baseline)}</span></div>
                </>
              ) : (
                <p className="tiny muted">No anomalies detected.</p>
              )}
            </Card>

            <Card>
              <h3 className="section-title">Insight</h3>
              {insights[0] ? (
                <p className="insight-text"><strong>{insights[0].title}.</strong> {insights[0].finding}</p>
              ) : (
                <p className="tiny muted">No insights generated yet.</p>
              )}
            </Card>
          </aside>
        </div>
      )}
    </div>
  );
}
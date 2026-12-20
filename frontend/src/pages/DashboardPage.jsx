import { useEffect, useState } from "react";
import { api } from "../api";
import { useDataset } from "../App";
import { Badge, Card, ErrorBox, InfoBox, Stat, Gauge, Btn } from "../components/ui";

const DEFAULT_STRATEGIES = [
  { name: "Cost optimization", expense_reduction_pct: 12, price_change_pct: 0, volume_change_pct: 0 },
  { name: "Price increase", expense_reduction_pct: 0, price_change_pct: 6, volume_change_pct: 0 },
  { name: "Volume growth", expense_reduction_pct: 0, price_change_pct: 0, volume_change_pct: 8 },
  { name: "Combined plan", expense_reduction_pct: 8, price_change_pct: 4, volume_change_pct: 5 },
];

function money(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return `₹${Number(value).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;
}

export default function DashboardPage() {
  const { datasets, selectedId, setSelectedId, refreshDatasets } = useDataset();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);

  const [strategies, setStrategies] = useState(DEFAULT_STRATEGIES);
  const [evaluation, setEvaluation] = useState(null);
  const [evaluating, setEvaluating] = useState(false);
  const [chosen, setChosen] = useState("");
  const [rationale, setRationale] = useState("");
  const [owner, setOwner] = useState("");
  const [deadline, setDeadline] = useState("");
  const [creating, setCreating] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [decision, setDecision] = useState(null);
  const [actualProfit, setActualProfit] = useState("");
  const [recording, setRecording] = useState(false);

  const load = async () => {
    if (!selectedId) return;
    setLoading(true);
    setError("");
    try {
      const res = await api.dashboard(selectedId);
      setData(res.data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedId]);

  async function handleUpload(event) {
    const picked = event.target.files?.[0];
    if (!picked) return;
    setFile(picked);
    setUploading(true);
    setError("");
    try {
      const res = await api.upload(picked);
      const newId = res.data.dataset_id;
      await refreshDatasets();
      setSelectedId(newId);
      localStorage.setItem("neurosync_dataset", newId);
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
      setFile(null);
    }
  }

  async function handleDownloadPdf() {
    setDownloading(true);
    setError("");
    try {
      await api.downloadPdf(selectedId);
    } catch (err) {
      setError(err.message);
    } finally {
      setDownloading(false);
    }
  }

  async function handleEvaluate() {
    setEvaluating(true);
    setError("");
    setEvaluation(null);
    try {
      const res = await api.evaluate(selectedId, strategies);
      setEvaluation(res.data);
      if (res.data.options?.length) setChosen(res.data.options[0].strategy);
    } catch (err) {
      setError(err.message);
    } finally {
      setEvaluating(false);
    }
  }

  async function handleCreateDecision() {
    if (!chosen || !rationale.trim() || !owner.trim()) return;
    setCreating(true);
    setError("");
    try {
      const res = await api.createDecision(selectedId, {
        dataset_id: selectedId,
        evaluation_id: evaluation.evaluation_id,
        strategy_name: chosen,
        rationale,
        owner,
        deadline: deadline || null,
      });
      setDecision({ id: res.data.id, status: res.data.status });
      setRationale("");
      setOwner("");
      setDeadline("");
    } catch (err) {
      setError(err.message);
    } finally {
      setCreating(false);
    }
  }

  async function handleApprove() {
    setError("");
    try {
      const res = await api.approve(decision.id, "Approved by the owner.");
      setDecision((current) => ({ ...current, status: res.data.status }));
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleOutcome() {
    if (actualProfit === "") return;
    setRecording(true);
    setError("");
    try {
      await api.outcome(decision.id, { profit: Number(actualProfit) });
      setActualProfit("");
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setRecording(false);
    }
  }

  const analysis = data?.analysis;
  const derived = analysis?.kpis?.derived || {};

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Executive Command Center</h1>
          <p className="muted small" style={{ marginTop: 4 }}>
            {data ? `${data.dataset.filename} · ${data.dataset.rows} rows · ${data.dataset.columns} columns` : "Analyze a dataset to begin."}
          </p>
        </div>
        <div className="toolbar">
          {datasets.length > 1 && (
            <select value={selectedId} onChange={(event) => setSelectedId(event.target.value)}>
              {datasets.map((dataset) => (
                <option key={dataset.id} value={dataset.id}>{dataset.filename}</option>
              ))}
            </select>
          )}
          {data && <Badge tone="good">Live analysis</Badge>}
          {data && <Btn className="small" onClick={handleDownloadPdf} disabled={downloading}>{downloading ? "Preparing..." : "Download PDF"}</Btn>}
        </div>
      </div>

      <Card style={{ marginBottom: 16 }}>
        <div className="row">
          <div style={{ flex: 1, minWidth: 240 }}>
            <div className="tiny muted">UPLOAD A DATASET</div>
            <div className="row" style={{ marginTop: 8 }}>
              <input type="file" accept=".csv,.xlsx" onChange={handleUpload} style={{ width: "auto" }} />
              <Btn className="primary" disabled={uploading} onClick={() => document.querySelector("input[type=file]")?.click()}>
                {uploading ? "Analyzing..." : "Upload & analyze"}
              </Btn>
            </div>
            <div className="tiny muted" style={{ marginTop: 8 }}>CSV or XLSX · up to 10 MB · 250k rows</div>
          </div>
          {data && (
            <div style={{ minWidth: 260, flex: 1 }}>
              <Gauge value={analysis?.health?.score ?? 0} label={`Business health — ${analysis?.health?.status}`} />
              <div className="row" style={{ marginTop: 10 }}>
                <Badge tone="gold">Risk: {analysis?.risk?.level} ({analysis?.risk?.score})</Badge>
                {data.latest_decision_id && <Badge>Decision on file</Badge>}
              </div>
            </div>
          )}
        </div>
        <ErrorBox message={error} />
      </Card>

      {!data ? (
        <Card>
          <h2>No dataset selected</h2>
          <p className="muted small">Upload a CSV or Excel file with at least a date, region, revenue and expenses column to see the full diagnosis.</p>
        </Card>
      ) : loading ? (
        <Card><p className="muted">Loading analysis...</p></Card>
      ) : (
        <>
          <div className="grid cards" style={{ marginBottom: 16 }}>
            <Card className="kpi-card"><Stat label="Revenue" value={money(derived.revenue)} /></Card>
            <Card className="kpi-card"><Stat label="Expenses" value={money(derived.expenses)} /></Card>
            <Card className="kpi-card"><Stat label="Profit" value={money(derived.profit)} /></Card>
            <Card className="kpi-card"><Stat label="Profit margin" value={`${derived.profit_margin_pct ?? "—"}%`} /></Card>
          </div>

          <div className="grid two" style={{ marginBottom: 16 }}>
            <Card>
              <h3>What the data says</h3>
              <ul className="clean small">
                {(analysis?.insights || []).map((insight, i) => (
                  <li key={i}><strong>{insight.title}.</strong> {insight.finding}</li>
                ))}
                {(!analysis?.insights || analysis.insights.length === 0) && <li className="muted">No insights generated.</li>}
              </ul>
            </Card>
            <Card>
              <h3>Risk breakdown</h3>
              <table className="small">
                <thead><tr><th>Component</th><th style={{ textAlign: "right" }}>Score</th></tr></thead>
                <tbody>
                  {Object.entries(analysis?.risk?.components || {}).map(([key, value]) => (
                    <tr key={key}><td>{key}</td><td style={{ textAlign: "right" }}>{Number(value).toFixed(1)}</td></tr>
                  ))}
                  <tr><td><strong>Total</strong></td><td style={{ textAlign: "right" }}><strong>{analysis?.risk?.score}</strong></td></tr>
                </tbody>
              </table>
              <div className="risk-bars">
                    {Object.entries(analysis?.risk?.components || {}).map(([key, value]) => (
                      <div className="risk-row" key={key}>
                        <span>{key}</span>
                        <div className="gauge"><span style={{ width: `${Math.min(100, (Number(value) / 20) * 100)}%` }} /></div>
                        <span className="tiny">{Number(value).toFixed(1)}</span>
                      </div>
                    ))}
                  </div>
                  <p className="tiny muted" style={{ marginTop: 8 }}>{analysis?.risk?.method}</p>
            </Card>
          </div>

          <div className="grid two" style={{ marginBottom: 16 }}>
            <Card>
              <h3>Anomalies</h3>
              {analysis?.anomalies?.length ? (
                <table className="small">
                  <thead><tr><th>Metric</th><th>Period</th><th style={{ textAlign: "right" }}>Observed</th><th style={{ textAlign: "right" }}>Baseline</th><th>Severity</th></tr></thead>
                  <tbody>
                    {analysis.anomalies.slice(0, 8).map((item, i) => (
                      <tr key={i}>
                        <td>{item.metric}</td>
                        <td>{item.period || "—"}</td>
                        <td style={{ textAlign: "right" }}>{money(item.observed)}</td>
                        <td style={{ textAlign: "right" }}>{money(item.expected_baseline)}</td>
                        <td><Badge tone={item.severity === "high" ? "bad" : "gold"}>{item.severity}</Badge></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : <p className="muted small">No anomalies detected.</p>}
            </Card>
            <Card>
              <h3>Forecast</h3>
              {analysis?.forecast?.available ? (
                <>
                  <p className="small">{analysis.forecast.metric} · {analysis.forecast.method}</p>
                  <table className="small">
                    <thead><tr><th>Step</th><th style={{ textAlign: "right" }}>Value</th><th style={{ textAlign: "right" }}>Range</th></tr></thead>
                    <tbody>
                      {analysis.forecast.forecast.map((point, i) => (
                        <tr key={i}><td>Step {point.step}</td><td style={{ textAlign: "right" }}>{money(point.value)}</td><td style={{ textAlign: "right" }}>{money(point.lower)} – {money(point.upper)}</td></tr>
                      ))}
                    </tbody>
                  </table>
                  <div className="forecast-bars">
                    {analysis.forecast.forecast.map((point) => {
                      const max = Math.max(...analysis.forecast.forecast.map((p) => p.value));
                      return (
                        <div className="forecast-bar" key={point.step}>
                          <div className="track">
                            <span className="fill" style={{ height: `${max ? (point.value / max) * 100 : 0}%` }} />
                          </div>
                          <span className="tiny muted">Step {point.step}</span>
                          <span className="tiny">{money(point.value)}</span>
                        </div>
                      );
                    })}
                  </div>
                  <p className="tiny muted" style={{ marginTop: 8 }}>{analysis.forecast.limitations}</p>
                </>
              ) : <p className="muted small">{analysis?.forecast?.reason || "Forecast unavailable."}</p>}
            </Card>
          </div>

          <Card style={{ marginBottom: 16 }}>
            <h3>Recommendations</h3>
            <ul className="clean small">
              {(analysis?.recommendations || []).map((item, i) => <li key={i}><strong>{item.action}.</strong> <span className="muted">{item.rationale}</span></li>)}
            </ul>
          </Card>

          <Card style={{ marginBottom: 16 }}>
            <h3>DecisionLoop — evaluate a strategy</h3>
            <p className="small muted" style={{ marginBottom: 12 }}>
              Deterministic what-if scoring: 45% financial impact, 30% risk, 25% feasibility. No AI-generated scores.
            </p>
            <div className="grid three" style={{ marginBottom: 12 }}>
              {strategies.map((strategy, i) => (
                <div key={strategy.name} className="card tight">
                  <div className="small" style={{ fontWeight: 600, marginBottom: 8 }}>{strategy.name}</div>
                  <label>Expense reduction (%)<input type="number" value={strategy.expense_reduction_pct} onChange={(e) => updateStrategy(i, "expense_reduction_pct", e.target.value)} /></label>
                  <label>Price change (%)<input type="number" value={strategy.price_change_pct} onChange={(e) => updateStrategy(i, "price_change_pct", e.target.value)} /></label>
                  <label>Volume change (%)<input type="number" value={strategy.volume_change_pct} onChange={(e) => updateStrategy(i, "volume_change_pct", e.target.value)} /></label>
                </div>
              ))}
            </div>
            <div className="row">
              <Btn className="primary" onClick={handleEvaluate} disabled={evaluating}>{evaluating ? "Evaluating..." : "Evaluate strategies"}</Btn>
              {evaluation && (
                <>
                  <select value={chosen} onChange={(e) => setChosen(e.target.value)} style={{ width: "auto" }}>
                    {evaluation.options.map((option) => (
                      <option key={option.strategy} value={option.strategy}>
                        {option.strategy} — score {option.weighted_score}
                      </option>
                    ))}
                  </select>
                  <Btn className="gold" onClick={handleCreateDecision} disabled={creating || !rationale.trim() || !owner.trim()}>
                    {creating ? "Saving..." : "Create decision"}
                  </Btn>
                </>
              )}
            </div>

            {evaluation && (
              <table className="small" style={{ marginTop: 14 }}>
                <thead><tr><th>#</th><th>Strategy</th><th style={{ textAlign: "right" }}>Profit</th><th style={{ textAlign: "right" }}>Δ vs base</th><th style={{ textAlign: "right" }}>Weighted</th><th></th></tr></thead>
                <tbody>
                  {evaluation.options.map((option) => (
                    <tr key={option.strategy}>
                      <td>{option.rank}</td>
                      <td>{option.strategy}</td>
                      <td style={{ textAlign: "right" }}>{money(option.outcome.profit)}</td>
                      <td style={{ textAlign: "right" }}>{money(option.financial_delta)}</td>
                      <td style={{ textAlign: "right" }}>{option.weighted_score}</td>
                      <td>{option.strategy === chosen ? <Badge tone="good">chosen</Badge> : <Btn className="tight small" onClick={() => setChosen(option.strategy)}>Pick</Btn>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}

            {evaluation && (
              <div className="grid three" style={{ marginTop: 14 }}>
                <div><label>Rationale<textarea value={rationale} onChange={(e) => setRationale(e.target.value)} placeholder="Why this strategy?" /></label></div>
                <div><label>Owner<input value={owner} onChange={(e) => setOwner(e.target.value)} placeholder="Name" /></label></div>
                <div><label>Deadline<input value={deadline} onChange={(e) => setDeadline(e.target.value)} placeholder="YYYY-MM-DD" /></label></div>
              </div>
            )}

            {decision && (
              <div style={{ marginTop: 14 }}>
                <InfoBox>
                  Decision <strong>{decision.id}</strong> — status: <strong>{decision.status}</strong>
                  {decision.status === "pending_approval" && (
                    <div className="row" style={{ marginTop: 10 }}>
                      <Btn className="gold" onClick={handleApprove}>Approve decision</Btn>
                      <Btn onClick={async () => {
                        try { await api.reject(decision.id, "Rejected by owner."); setDecision((current) => ({ ...current, status: "rejected" })); }
                        catch (err) { setError(err.message); }
                      }}>Reject</Btn>
                    </div>
                  )}
                  {decision.status === "approved" && (
                    <div style={{ marginTop: 10 }}>
                      <label>Record actual profit<input type="number" value={actualProfit} onChange={(e) => setActualProfit(e.target.value)} placeholder="e.g. 520000" /></label>
                      <div className="row" style={{ marginTop: 8 }}>
                        <Btn onClick={handleOutcome} disabled={recording}>{recording ? "Recording..." : "Record outcome"}</Btn>
                      </div>
                    </div>
                  )}
                </InfoBox>
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  );

  function updateStrategy(index, key, value) {
    setStrategies((current) => current.map((strategy, i) => (i === index ? { ...strategy, [key]: Number(value) } : strategy)));
  }
}

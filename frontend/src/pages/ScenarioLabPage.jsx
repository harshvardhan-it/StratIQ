import { useEffect, useState } from "react";
import { api } from "../api";
import { useDataset } from "../App";
import { Badge, Card, ErrorBox, Btn } from "../components/ui";

const EMPTY_STRATEGY = { name: "", expense_reduction_pct: 0, price_change_pct: 0, volume_change_pct: 0 };

export default function ScenarioLabPage() {
  const { selectedId } = useDataset();
  const [strategies, setStrategies] = useState([
    { ...EMPTY_STRATEGY, name: "Reduce operating expenses", expense_reduction_pct: 10 },
    { ...EMPTY_STRATEGY, name: "Increase pricing", price_change_pct: 5 },
    { ...EMPTY_STRATEGY, name: "Grow sales volume", volume_change_pct: 10 },
    { ...EMPTY_STRATEGY, name: "Combined strategy", expense_reduction_pct: 6, price_change_pct: 3, volume_change_pct: 4 },
  ]);
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const loadHistory = async () => {
    if (!selectedId) return;
    try {
      const res = await api.scenarioList(selectedId);
      setHistory(res.data || []);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => { loadHistory(); // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedId]);

  async function runScenario() {
    setLoading(true);
    setError("");
    try {
      const res = await api.scenarios(selectedId, strategies);
      setResult(res.data);
      await loadHistory();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  const money = (value) => (value === null || value === undefined ? "—" : `₹${Number(value).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`);

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Scenario Lab</h1>
          <p className="muted small" style={{ marginTop: 4 }}>
            Compare strategies with deterministic what-if math. Hypothetical outcomes are not forecasts.
          </p>
        </div>
        {!selectedId && <Badge tone="gold">Upload a dataset in the Command Center first</Badge>}
      </div>

      <ErrorBox message={error} />

      <div className="grid two" style={{ marginBottom: 16 }}>
        {strategies.map((strategy, i) => (
          <Card key={i} tight>
            <div className="small" style={{ fontWeight: 600, marginBottom: 8 }}>Strategy {i + 1}</div>
            <label>Name<input value={strategy.name} onChange={(e) => update(i, "name", e.target.value)} /></label>
            <div className="grid" style={{ gridTemplateColumns: "1fr 1fr 1fr", gap: 8, marginTop: 8 }}>
              <label>Expense cut (%)<input type="number" value={strategy.expense_reduction_pct} onChange={(e) => update(i, "expense_reduction_pct", e.target.value)} /></label>
              <label>Price change (%)<input type="number" value={strategy.price_change_pct} onChange={(e) => update(i, "price_change_pct", e.target.value)} /></label>
              <label>Volume change (%)<input type="number" value={strategy.volume_change_pct} onChange={(e) => update(i, "volume_change_pct", e.target.value)} /></label>
            </div>
          </Card>
        ))}
      </div>

      <div className="row" style={{ marginBottom: 20 }}>
        <Btn className="primary" onClick={runScenario} disabled={loading || !selectedId}>{loading ? "Simulating..." : "Run simulation"}</Btn>
      </div>

      {result && (
        <Card style={{ marginBottom: 16 }}>
          <h3>Results — base vs best vs worst</h3>
          <table className="small">
            <thead>
              <tr><th>Strategy</th><th style={{ textAlign: "right" }}>Base profit</th><th style={{ textAlign: "right" }}>Best case</th><th style={{ textAlign: "right" }}>Worst case</th><th style={{ textAlign: "right" }}>Upside</th><th style={{ textAlign: "right" }}>Downside</th></tr>
            </thead>
            <tbody>
              {result.strategies.map((item, i) => (
                <tr key={i}>
                  <td>{item.strategy.name}</td>
                  <td style={{ textAlign: "right" }}>{money(item.base.profit)}</td>
                  <td style={{ textAlign: "right" }}>{money(item.best_case.profit)}</td>
                  <td style={{ textAlign: "right" }}>{money(item.worst_case.profit)}</td>
                  <td style={{ textAlign: "right" }}>{money(item.best_case.profit - item.base.profit)}</td>
                  <td style={{ textAlign: "right" }}>{money(item.worst_case.profit - item.base.profit)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="tiny muted" style={{ marginTop: 8 }}>
            Best/worst flex each strategy's own assumptions by ±10 expense points and ±20% relative price/volume. Base equals current observed totals.
          </p>
        </Card>
      )}

      <Card>
        <h3>Scenario history</h3>
        {history.length === 0 ? <p className="muted small">No scenarios run yet.</p> : (
          <table className="small">
            <thead><tr><th>When</th><th>Strategies</th><th style={{ textAlign: "right" }}>Top base profit</th></tr></thead>
            <tbody>
              {history.map((entry) => (
                <tr key={entry.id}>
                  <td>{new Date(entry.created_at).toLocaleString()}</td>
                  <td>{entry.strategies.map((s) => s.strategy.name).join(" · ")}</td>
                  <td style={{ textAlign: "right" }}>{money(Math.max(...entry.strategies.map((s) => s.base.profit)))}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  );

  function update(index, key, value) {
    setStrategies((current) => current.map((strategy, i) => (i === index ? { ...strategy, [key]: key === "name" ? value : Number(value) } : strategy)));
  }
}

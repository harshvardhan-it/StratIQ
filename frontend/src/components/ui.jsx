import { useState } from "react";

export function Card({ children, className = "", tight = false }) {
  return <section className={`card ${tight ? "tight" : ""} ${className}`}>{children}</section>;
}

export function Btn({ children, variant = "", className = "", ...rest }) {
  return (
    <button className={`${variant} ${className}`} {...rest}>
      {children}
    </button>
  );
}

export function Badge({ children, tone = "" }) {
  return <span className={`badge ${tone}`}>{children}</span>;
}

export function Field({ label, children }) {
  return (
    <label>
      {label}
      {children}
    </label>
  );
}

export function ErrorBox({ message }) {
  if (!message) return null;
  return <div className="alert error">{message}</div>;
}

export function InfoBox({ children }) {
  return <div className="alert">{children}</div>;
}

export function CircularCarousel({ items, renderItem }) {
  const [index, setIndex] = useState(0);
  const count = items.length;
  if (!count) return null;
  const shift = (delta) => setIndex((current) => (current + delta + count) % count);

  return (
    <div className="carousel">
      <button className="carousel-btn prev" onClick={() => shift(-1)} aria-label="Previous">←</button>
      <div
        className="carousel-track"
        style={{ transform: `translateX(calc(-${index * (190 + 14)}px + 50%))` }}
      >
        {items.map((item, i) => (
          <div className="carousel-item" key={i}>{renderItem(item, i)}</div>
        ))}
      </div>
      <button className="carousel-btn next" onClick={() => shift(1)} aria-label="Next">→</button>
    </div>
  );
}

export function Stat({ label, value, hint }) {
  return (
    <div className="kpi">
      <span className="label">{label}</span>
      <span className="value">{value}</span>
      {hint && <span className="tiny muted">{hint}</span>}
    </div>
  );
}

export function Gauge({ value, label }) {
  return (
    <div className="gauge-box">
      <div className="row">
        <span className="small">{label}</span>
        <span className="gold small">{Math.round(value)}</span>
      </div>
      <div className="gauge" style={{ marginTop: 6 }}>
        <span style={{ width: `${Math.max(0, Math.min(100, value))}%` }} />
      </div>
    </div>
  );
}

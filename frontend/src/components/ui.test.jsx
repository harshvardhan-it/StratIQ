import { render, screen } from "@testing-library/react";
import { Gauge } from "./ui";

describe("Gauge", () => {
  it("renders the label and a rounded score", () => {
    render(<Gauge label="Health score" value={87.6} />);
    expect(screen.getByText("Health score")).toBeInTheDocument();
    expect(screen.getByText("88")).toBeInTheDocument();
  });

  it("clamps out-of-range values to the 0-100 bar", () => {
    const { container } = render(<Gauge label="Coverage" value={140} />);
    const fill = container.querySelector(".gauge > span");
    expect(fill).toHaveStyle({ width: "100%" });
  });
});
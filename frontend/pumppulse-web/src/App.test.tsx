import { render, screen, fireEvent } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import App from "./App";
import { api, clearTokens } from "./api/client";

vi.mock("./api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./api/client")>();
  return {
    ...actual,
    api: {
      get: vi.fn(),
      post: vi.fn(),
      patch: vi.fn(),
      delete: vi.fn(),
    },
  };
});

describe("PumpPulse AI Frontend", () => {
  beforeEach(() => {
    clearTokens();
    vi.clearAllMocks();
  });

  it("renders login and register tabs when unauthenticated", () => {
    render(<App />);
    expect(screen.getByText("PumpPulse AI")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Sign in" }).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByRole("button", { name: "Create workspace" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Create workspace" }));
    expect(screen.getByLabelText("Organization name")).toBeInTheDocument();
  });

  it("loads authenticated workspace and navigates between modules", async () => {
    localStorage.setItem("pumppulse_access_token", "fake-access");
    const mockedGet = vi.mocked(api.get);
    mockedGet.mockImplementation(async (url: string) => {
      if (url.includes("/auth/me/")) {
        return {
          data: {
            id: 1,
            username: "op_user",
            email: "op@plant.test",
            first_name: "Op",
            last_name: "User",
            phone: null,
            role: "OPERATOR",
            organization: 1,
            organization_name: "North Plant",
          },
        } as never;
      }
      if (url.includes("/dashboard/summary/")) {
        return {
          data: {
            equipment: { total: 2, by_status: { OPERATIONAL: 1, CRITICAL: 1 } },
            sensors: { total: 1, by_status: { ACTIVE: 1 } },
            telemetry: { readings_total: 0, batches_total: 0 },
            alerts: { open: 1, critical_open: 1, resolved: 0 },
            diagnostics: { total: 0, anomalies: 0, failed: 0 },
            maintenance: { open: 1, overdue: 0, completed: 0 },
          },
        } as never;
      }
      if (url.includes("/health/")) {
        return {
          data: {
            status: "ok",
            django: "ok",
            database: { status: "ok", engine: "postgresql", error: null },
            flask_ai_service: { status: "ok", model_version: "baseline-0.1" },
          },
        } as never;
      }
      return { data: { count: 0, next: null, previous: null, results: [] } } as never;
    });

    render(<App />);
    expect(await screen.findByText("Operations overview")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /AI diagnostics/i }));
    expect(await screen.findByText(/Diagnosis is decision support only/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Work orders/i }));
    expect(await screen.findByRole("button", { name: /Create work order/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Workspace/i }));
    expect(await screen.findByText("Integration connections")).toBeInTheDocument();
  });
});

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

  it("opens dashboard directly without showing a login page", async () => {
    vi.mocked(api.post).mockResolvedValueOnce({
      data: {
        user: {
          id: 1,
          username: "workspace_admin",
          email: "admin@pumppulse.local",
          first_name: "",
          last_name: "",
          phone: null,
          role: "ADMIN",
          organization: 1,
          organization_name: "Default Workspace",
        },
        access: "demo-access",
        refresh: "demo-refresh",
      },
    } as never);

    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url.includes("/dashboard/summary/")) {
        return {
          data: {
            equipment: { total: 0, by_status: {} },
            sensors: { total: 0, by_status: {} },
            telemetry: { readings_total: 0, batches_total: 0 },
            alerts: { open: 0, critical_open: 0, resolved: 0 },
            diagnostics: { total: 0, anomalies: 0, failed: 0 },
            maintenance: { open: 0, overdue: 0, completed: 0 },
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
    expect(screen.queryByRole("button", { name: "Create workspace" })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /AI diagnostics/i }));
    expect(await screen.findByText(/Diagnosis is decision support only/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Work orders/i }));
    expect(await screen.findByRole("button", { name: /Create work order/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Workspace/i }));
    expect(await screen.findByText("Integration connections")).toBeInTheDocument();
  });
});

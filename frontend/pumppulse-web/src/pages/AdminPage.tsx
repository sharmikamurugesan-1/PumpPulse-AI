import React, { useCallback, useEffect, useState } from "react";
import { api, extractErrorMessage } from "../api/client";
import { EmptyState, StatusPill, formatDateTime } from "../components/Common";
import { useAuth } from "../context/AuthContext";
import type {
  AuditLog,
  HealthStatus,
  Organization,
  PaginatedResponse,
  UserProfile,
} from "../types";

export const AdminPage: React.FC<{
  notify: (msg: string, isError?: boolean) => void;
  refreshKey: number;
}> = ({ notify, refreshKey }) => {
  const { user, isAdmin } = useAuth();
  const [orgs, setOrgs] = useState<Organization[]>([]);
  const [users, setUsers] = useState<UserProfile[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([]);
  const [health, setHealth] = useState<HealthStatus | null>(null);

  const load = useCallback(async () => {
    try {
      const [orgRes, auditRes, healthRes] = await Promise.all([
        api.get<PaginatedResponse<Organization>>("/api/v1/organizations/"),
        api.get<PaginatedResponse<AuditLog>>("/api/v1/audit-logs/?ordering=-created_at"),
        api.get<HealthStatus>("/api/v1/health/"),
      ]);
      setOrgs(orgRes.data.results);
      setAuditLogs(auditRes.data.results.slice(0, 15));
      setHealth(healthRes.data);

      if (isAdmin) {
        const usersRes = await api.get<PaginatedResponse<UserProfile>>("/api/v1/users/");
        setUsers(usersRes.data.results);
      }
    } catch (err) {
      notify(extractErrorMessage(err, "Failed to load workspace metadata."), true);
    }
  }, [isAdmin, notify]);

  useEffect(() => {
    load();
  }, [load, refreshKey]);

  const currentOrg = orgs[0];

  return (
    <div>
      <div className="section-head">
        <div>
          <h2>Workspace &amp; administration</h2>
          <p>Organization details, team access, audit trail and live service health</p>
        </div>
      </div>

      <div className="grid two-col" style={{ marginBottom: 14 }}>
        <div className="card">
          <h3 style={{ fontSize: 13, marginTop: 0 }}>Organization</h3>
          <div className="detail">
            <span>Workspace</span>
            <b>{currentOrg?.name || user?.organization_name || "Global"}</b>
          </div>
          <div className="detail">
            <span>Slug</span>
            <b>{currentOrg?.slug || "—"}</b>
          </div>
          <div className="detail">
            <span>Status</span>
            <StatusPill value={currentOrg?.is_active === false ? "INACTIVE" : "ACTIVE"} />
          </div>
          <div className="detail">
            <span>Signed-in user</span>
            <b>
              {user?.username} ({user?.role})
            </b>
          </div>
        </div>

        <div className="card">
          <h3 style={{ fontSize: 13, marginTop: 0 }}>Integration connections</h3>
          <div className="detail">
            <span>Django application API</span>
            <StatusPill value={health?.django === "ok" ? "OK" : "ERROR"} label={health?.django || "unknown"} />
          </div>
          <div className="detail">
            <span>PostgreSQL database</span>
            <StatusPill
              value={health?.database.status === "ok" ? "OK" : "ERROR"}
              label={health?.database.status || "unknown"}
            />
          </div>
          <div className="detail">
            <span>Flask AI microservice</span>
            <StatusPill
              value={health?.flask_ai_service.status === "ok" ? "OK" : "WARNING"}
              label={health?.flask_ai_service.status || "unreachable"}
            />
          </div>
          <div className="detail">
            <span>Loaded AI model version</span>
            <b>{health?.flask_ai_service.model_version || "—"}</b>
          </div>
        </div>
      </div>

      {isAdmin && (
        <div className="card table-card" style={{ marginBottom: 14 }}>
          <div className="card-head">
            <h3>Team access</h3>
            <span className="small muted">{users.length} user(s)</span>
          </div>
          {users.length === 0 ? (
            <EmptyState message="No users returned." />
          ) : (
            <table>
              <thead>
                <tr>
                  <th>Username</th>
                  <th>Email</th>
                  <th>Role</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="asset-name">{u.username}</td>
                    <td>{u.email || "—"}</td>
                    <td>
                      <StatusPill value="INFO" label={u.role} />
                    </td>
                    <td>
                      <StatusPill value={u.is_active === false ? "INACTIVE" : "ACTIVE"} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      <div className="card table-card">
        <div className="card-head">
          <h3>Recent audit trail</h3>
          <span className="small muted">Tenant-scoped mutation history</span>
        </div>
        {auditLogs.length === 0 ? (
          <EmptyState message="No audit events recorded yet." />
        ) : (
          <table>
            <thead>
              <tr>
                <th>Action</th>
                <th>Resource</th>
                <th>User</th>
                <th>Time</th>
              </tr>
            </thead>
            <tbody>
              {auditLogs.map((log) => (
                <tr key={log.id}>
                  <td>
                    <StatusPill value="INFO" label={log.action} />
                  </td>
                  <td>
                    {log.resource_type} #{log.resource_id}
                  </td>
                  <td>{log.username || "system"}</td>
                  <td>{formatDateTime(log.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
};

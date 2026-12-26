import React, { useState } from "react";
import { extractErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";

export const AuthPage: React.FC = () => {
  const { login, register } = useAuth();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [orgName, setOrgName] = useState("");
  const [password, setPassword] = useState("");
  const [passwordConfirm, setPasswordConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(username.trim(), password);
      } else {
        await register({
          username: username.trim(),
          email: email.trim(),
          password,
          password_confirm: passwordConfirm,
          organization_name: orgName.trim(),
        });
      }
    } catch (err) {
      setError(extractErrorMessage(err, "Authentication failed."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-screen">
      <div className="auth-card">
        <div className="brand" style={{ padding: "0 0 18px" }}>
          <div className="brand-mark">P</div>
          <div>
            <b>PumpPulse AI</b>
            <small>ASSET INTELLIGENCE</small>
          </div>
        </div>

        <div className="tabs" style={{ marginBottom: 16 }}>
          <button
            type="button"
            className={mode === "login" ? "active" : ""}
            onClick={() => {
              setMode("login");
              setError(null);
            }}
          >
            Sign in
          </button>
          <button
            type="button"
            className={mode === "register" ? "active" : ""}
            onClick={() => {
              setMode("register");
              setError(null);
            }}
          >
            Create workspace
          </button>
        </div>

        {error && <div className="callout red">{error}</div>}

        <form onSubmit={handleSubmit}>
          <div className="form-field">
            <label htmlFor="auth-username">Username</label>
            <input
              id="auth-username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
              autoComplete="username"
            />
          </div>

          {mode === "register" && (
            <>
              <div className="form-field">
                <label htmlFor="auth-email">Work email</label>
                <input
                  id="auth-email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                  autoComplete="email"
                />
              </div>
              <div className="form-field">
                <label htmlFor="auth-org">Organization name</label>
                <input
                  id="auth-org"
                  value={orgName}
                  onChange={(e) => setOrgName(e.target.value)}
                  placeholder="e.g. North Plant Operations"
                  required
                />
              </div>
            </>
          )}

          <div className="form-field">
            <label htmlFor="auth-password">Password</label>
            <input
              id="auth-password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={mode === "register" ? 10 : 1}
              autoComplete={mode === "login" ? "current-password" : "new-password"}
            />
          </div>

          {mode === "register" && (
            <div className="form-field">
              <label htmlFor="auth-password-confirm">Confirm password</label>
              <input
                id="auth-password-confirm"
                type="password"
                value={passwordConfirm}
                onChange={(e) => setPasswordConfirm(e.target.value)}
                required
                minLength={10}
                autoComplete="new-password"
              />
            </div>
          )}

          <button className="btn primary" style={{ width: "100%", marginTop: 6 }} disabled={submitting}>
            {submitting
              ? "Please wait..."
              : mode === "login"
              ? "Sign in"
              : "Create organization & sign in"}
          </button>
        </form>
      </div>
    </div>
  );
};

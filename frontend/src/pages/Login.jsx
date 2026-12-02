import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ErrorNotice } from "../components/Feedback";
import { useAuth } from "../context/AuthContext";
import { errorMessage } from "../services/api";

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [form, setForm] = useState({ username: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const user = await login(form.username.trim(), form.password);
      navigate(user.role === "therapist" ? "/shared" : location.state?.from || "/", { replace: true });
    } catch (err) {
      setError(errorMessage(err, "Login failed."));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-art" aria-hidden="true">
        <img src="/favicon.svg" alt="" />
        <p>Write it down. Notice the patterns. Share only what you choose.</p>
      </div>
      <form className="auth-card" onSubmit={submit}>
        <h1>Welcome back</h1>
        <p className="muted">Sign in to your private journal.</p>
        <label>
          Username or email
          <input autoComplete="username" value={form.username} required
            onChange={(e) => setForm({ ...form, username: e.target.value })} />
        </label>
        <label>
          Password
          <input type="password" autoComplete="current-password" value={form.password} required
            onChange={(e) => setForm({ ...form, password: e.target.value })} />
        </label>
        <ErrorNotice message={error} />
        <button className="btn-primary" disabled={busy}>{busy ? "Signing in" : "Sign in"}</button>
        <p className="small">
          New here? <Link to="/register">Create an account</Link>
        </p>
        <p className="muted small">
          Demo data: run <code>python -m scripts.seed_demo</code> in <code>backend/</code>, then sign in as{" "}
          <code>demo_user</code> or <code>demo_therapist</code>.
        </p>
      </form>
    </div>
  );
}

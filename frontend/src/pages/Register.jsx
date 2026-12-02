import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ErrorNotice } from "../components/Feedback";
import { useAuth } from "../context/AuthContext";
import { api, errorMessage } from "../services/api";

export default function Register() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ username: "", email: "", password: "", role: "user" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.register({ ...form, username: form.username.trim() });
      const user = await login(form.username.trim(), form.password);
      navigate(user.role === "therapist" ? "/shared" : "/", { replace: true });
    } catch (err) {
      setError(errorMessage(err, "Registration failed."));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-art" aria-hidden="true">
        <img src="/favicon.svg" alt="" />
        <p>Your entries stay private by default. Nothing is shared unless you confirm it.</p>
      </div>
      <form className="auth-card" onSubmit={submit}>
        <h1>Create your account</h1>
        <label>
          Username
          <input value={form.username} onChange={set("username")} required minLength={3} maxLength={50}
            pattern="[A-Za-z0-9_.\-]+" title="Letters, numbers, dot, dash or underscore" autoComplete="username" />
        </label>
        <label>
          Email
          <input type="email" value={form.email} onChange={set("email")} required autoComplete="email" />
        </label>
        <label>
          Password
          <input type="password" value={form.password} onChange={set("password")} required minLength={8}
            autoComplete="new-password" />
          <span className="hint">At least 8 characters, including a letter and a number.</span>
        </label>
        <fieldset className="role-pick">
          <legend>Account type</legend>
          <label className="radio">
            <input type="radio" name="role" value="user" checked={form.role === "user"} onChange={set("role")} />
            Journal user
          </label>
          <label className="radio">
            <input type="radio" name="role" value="therapist" checked={form.role === "therapist"} onChange={set("role")} />
            Therapist (sees only insights users share with you)
          </label>
        </fieldset>
        <ErrorNotice message={error} />
        <button className="btn-primary" disabled={busy}>{busy ? "Creating account" : "Create account"}</button>
        <p className="small">
          Already registered? <Link to="/login">Sign in</Link>
        </p>
      </form>
    </div>
  );
}

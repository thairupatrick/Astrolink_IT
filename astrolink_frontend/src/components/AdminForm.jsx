import React, { useState, useEffect } from "react";
import axios from "axios";

export default function AdminForm() {
  const [roles, setRoles] = useState([]);
  const [rolesLoading, setRolesLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [successMsg, setSuccessMsg] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const [form, setForm] = useState({
    username: "",
    email: "",
    password: "",
    role_id: null // will set after fetching roles
  });

  useEffect(() => {
    // fetch available roles from backend and set default
    let mounted = true;
    (async () => {
      try {
        const res = await axios.get("http://127.0.0.1:5000/api/auth/roles");
        // filter out regular 'user' and 'super_admin' from selectable roles
        const available = res.data.filter(r => r.name !== 'user' && r.name !== 'super_admin');
        if (!mounted) return;
        setRoles(available);
        if (available.length > 0) setForm(f => ({ ...f, role_id: available[0].id }));
        setRolesLoading(false);
      } catch (e) {
        console.error('Failed to fetch roles', e);
        setRolesLoading(false);
      }
    })();
    return () => { mounted = false; };
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();

    // Validate fields before sending
    if (!form.username || !form.email || !form.password) {
      alert("Please fill in all fields!");
      return;
    }

    try {
      setSubmitting(true);
      setErrorMsg('');
      setSuccessMsg('');
      const token = localStorage.getItem("token");

      await axios.post(
        "http://127.0.0.1:5000/api/auth/create-admin",
        {
          username: form.username,
          email: form.email,
          password: form.password,
          role_id: String(form.role_id)
        },
        {
          headers: {
            Authorization: `Bearer ${token}`,
            "Content-Type": "application/json"
          }
        }
      );

      setSuccessMsg('Admin created successfully');
      setForm({ username: "", email: "", password: "", role_id: roles.length ? roles[0].id : null });
      // notify other components to refresh
      window.dispatchEvent(new Event('admins-updated'));
    } catch (err) {
      const msg = err.response?.data?.error || err.response?.data?.message || "Unknown error";
      setErrorMsg(msg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form className="space-y-4 max-w-md" onSubmit={handleSubmit}>
      <input
        className="w-full p-2 border rounded"
        placeholder="Username"
        value={form.username}
        onChange={(e) => setForm({ ...form, username: e.target.value })}
      />
      <input
        className="w-full p-2 border rounded"
        placeholder="Email"
        type="email"
        value={form.email}
        onChange={(e) => setForm({ ...form, email: e.target.value })}
      />
      <input
        className="w-full p-2 border rounded"
        placeholder="Password"
        type="password"
        value={form.password}
        onChange={(e) => setForm({ ...form, password: e.target.value })}
      />
      <select
        className="w-full p-2 border rounded"
        value={form.role_id ?? ''}
        onChange={(e) => setForm({ ...form, role_id: Number(e.target.value) })}
      >
        {roles.length === 0 && <option value="">Loading roles...</option>}
        {roles.map((r) => (
          <option key={r.id} value={r.id}>
            {r.name.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase())}
          </option>
        ))}
      </select>
      <div className="flex items-center gap-3">
        <button disabled={rolesLoading || submitting} className={`bg-blue-600 text-white px-4 py-2 rounded ${rolesLoading || submitting ? 'opacity-50 cursor-not-allowed' : 'hover:bg-blue-500 transition'}`}>
          {submitting ? 'Creating…' : 'Create Admin'}
        </button>
        {successMsg && <div className="text-green-400">{successMsg}</div>}
        {errorMsg && <div className="text-red-400">{errorMsg}</div>}
      </div>
    </form>
  );
}

// src/components/AdminList.jsx
import React, { useEffect, useState } from "react";
import axios from "axios";

export default function AdminList() {
  const [admins, setAdmins] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [roles, setRoles] = useState([]);
  const [filterRole, setFilterRole] = useState('all');

  // Fetch admins on component mount
  useEffect(() => {
    const fetchAdmins = async () => {
      const token = localStorage.getItem("token");
      if (!token) {
        setError("No token found. Please login again.");
        setLoading(false);
        return;
      }

      try {
        const response = await axios.get("http://127.0.0.1:5000/api/auth/admins", {
          headers: { Authorization: `Bearer ${token}` },
        });
        let list = response.data || [];
        if (filterRole !== 'all') {
          list = list.filter(a => a.role === filterRole);
        }
        setAdmins(list);
        setLoading(false);
      } catch (err) {
        console.error("Error fetching admins:", err);
        const status = err.response?.status;
        if (status === 401) {
          setError("Unauthorized. Please login again.");
        } else if (status === 403) {
          setError("Access denied. You need super admin privileges.");
        } else {
          setError(err.response?.data?.error || "Failed to fetch admins");
        }
        setLoading(false);
      }
    };

    fetchAdmins();

    const handler = () => { setLoading(true); fetchAdmins(); };
    window.addEventListener('admins-updated', handler);
    return () => window.removeEventListener('admins-updated', handler);
  }, []);

  // load roles for filter dropdown
  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        const res = await axios.get('http://127.0.0.1:5000/api/auth/roles');
        if (!mounted) return;
        setRoles(res.data || []);
      } catch (e) {
        console.error('Failed to fetch roles for filter', e);
      }
    })();
    return () => { mounted = false };
  }, []);

  if (loading) return <p>Loading admins...</p>;
  if (error) return (
    <div>
      <p className="text-red-500">{error}</p>
      {error.includes('login') && (
        <div className="mt-2">
          <a href="/login" className="text-sm text-purple-300 underline">Go to login</a>
        </div>
      )}
    </div>
  );

  return (
    <div className="mt-6">
      <div className="flex items-center gap-4 mb-4">
        <label className="text-sm text-gray-400">Filter by role:</label>
        <select value={filterRole} onChange={(e) => setFilterRole(e.target.value)} className="p-1 bg-black rounded">
          <option value="all">All</option>
          {roles.filter(r => r.name !== 'user').map(r => (
            <option key={r.id} value={r.name}>{r.name.replace(/_/g,' ')}</option>
          ))}
        </select>
      </div>
      <h3 className="text-lg font-bold mb-4">All Admins</h3>
      <table className="min-w-full bg-gray-700 border border-gray-600 rounded">
        <thead>
          <tr className="bg-gray-800 text-white">
            <th className="py-2 px-4 border-b">ID</th>
            <th className="py-2 px-4 border-b">Username</th>
            <th className="py-2 px-4 border-b">Email</th>
            <th className="py-2 px-4 border-b">Role</th>
          </tr>
        </thead>
        <tbody>
          {admins.length === 0 && (
            <tr>
              <td colSpan="4" className="text-center py-4">
                No admins found.
              </td>
            </tr>
          )}
          {admins.map((admin) => (
            <tr key={admin.id} className="text-center hover:bg-gray-600">
              <td className="py-2 px-4 border-b">{admin.id}</td>
              <td className="py-2 px-4 border-b">{admin.username}</td>
              <td className="py-2 px-4 border-b">{admin.email}</td>
              <td className="py-2 px-4 border-b">{admin.role}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

import React, { useEffect, useState } from 'react';
import Topbar from '../components/Topbar';
import ProductManager from '../components/ProductManager';
import AdminSidebar from '../components/AdminSidebar';
import { fetchOrdersAdmin, fetchOrderAdmin, updateOrder } from '../api';
import { parsePrice, formatPrice } from '../utils/price';

export default function SalesAdminDashboard({ currentUser }) {
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedOrder, setSelectedOrder] = useState(null);

  const loadOrders = async () => {
    try {
      setLoading(true);
      const res = await fetchOrdersAdmin({ limit: 50 });
      // backend may return { orders: [...] } or an array
      const list = res.data?.orders || res.data || [];
      setOrders(Array.isArray(list) ? list : []);
    } catch (e) {
      console.error('Failed to load orders', e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { loadOrders(); }, []);

  const handleUpdate = async (id, payload) => {
    try {
      await updateOrder(id, payload);
      await loadOrders();
    } catch (e) {
      alert('Failed to update order');
    }
  };

  return (
    <div className="flex min-h-screen bg-gradient-to-br from-gray-900 via-black to-gray-900 text-white">
      <AdminSidebar />

      <main className="flex-1 p-6 lg:p-8">
        <Topbar user={currentUser} onLogout={() => { localStorage.removeItem('token'); localStorage.removeItem('user'); window.location.href = '/login'; }} />

        <div className="p-4 lg:p-6 bg-gray-800/70 rounded-xl border border-gray-700 shadow-lg mt-6">
          <h3 className="text-2xl font-bold mb-6">Orders & Sales</h3>
          {/* Analytics */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
            <div className="p-3 bg-gray-900 rounded">
              <div className="text-sm text-gray-400">Total Orders</div>
              <div className="text-2xl font-bold">{orders.length}</div>
            </div>
            <div className="p-3 bg-gray-900 rounded">
              <div className="text-sm text-gray-400">Revenue</div>
              <div className="text-2xl font-bold">${formatPrice(orders.reduce((s,o)=>s + (parsePrice(o?.total) || 0), 0))}</div>
            </div>
            <div className="p-3 bg-gray-900 rounded">
              <div className="text-sm text-gray-400">By Status</div>
              <div className="text-sm mt-2 space-y-1">
                {['pending','processing','shipped','completed','cancelled'].map(st=> (
                  <div key={st} className="flex justify-between"><span className="capitalize">{st}</span><span>{orders.filter(o=>o.status===st).length}</span></div>
                ))}
              </div>
            </div>
          </div>
          {loading ? <div>Loading orders...</div> : (
            <div>
              <div className="flex flex-col lg:flex-row lg:items-start gap-6">
                <div className="flex-1 p-4 bg-gray-800/70 rounded border border-gray-700">
                  <h4 className="text-lg font-semibold mb-4">Recent Orders</h4>
                  <div className="overflow-x-auto">
                    <table className="min-w-full text-left text-sm">
                      <thead>
                        <tr className="text-gray-400">
                          <th className="py-2 px-3">ID</th>
                          <th className="py-2 px-3">When</th>
                          <th className="py-2 px-3">Customer</th>
                          <th className="py-2 px-3">Items</th>
                          <th className="py-2 px-3">Total</th>
                          <th className="py-2 px-3">Status</th>
                          <th className="py-2 px-3">Actions</th>
                        </tr>
                      </thead>
                      <tbody>
                        {orders.map(o => (
                          <tr key={o.id} className="border-t border-gray-700 align-top">
                            <td className="py-2 px-3 align-top">{o.id}</td>
                            <td className="py-2 px-3 text-xs text-gray-400 align-top">{(function(){ const d=new Date(o.created_at); return isNaN(d.getTime())? '-' : d.toLocaleString(); })()}</td>
                            <td className="py-2 px-3 align-top">{o.customer_name}<div className="text-xs text-gray-500">{o.customer_email}</div></td>
                            <td className="py-2 px-3 align-top max-w-sm break-words">{(function(){
                              try {
                                const raw = o.items;
                                const items = typeof raw === 'string' ? JSON.parse(raw) : (Array.isArray(raw) ? raw : []);
                                return items.map(i => `${i.qty||i.quantity||1}× ${i.name || i.title || i.product || 'Item'}`).join(', ');
                              } catch (err) {
                                return '-';
                              }
                            })()}</td>
                            <td className="py-2 px-3 align-top">${formatPrice(parseFloat(o.total) || 0)}</td>
                            <td className="py-2 px-3 align-top">{o.status}</td>
                            <td className="py-2 px-3 align-top">
                              <select value={o.status} onChange={(e)=>handleUpdate(o.id, { status: e.target.value })} className="bg-black p-1 rounded text-sm">
                                <option value="pending">pending</option>
                                <option value="processing">processing</option>
                                <option value="shipped">shipped</option>
                                <option value="completed">completed</option>
                                <option value="cancelled">cancelled</option>
                              </select>
                              <button onClick={async ()=>{ try{ const res = await fetchOrderAdmin(o.id); setSelectedOrder(res.data?.order || res.data); }catch(e){alert('Failed');} }} className="ml-2 text-sm px-2 py-1 bg-gray-700 rounded">Details</button>
                            </td>
                          </tr>
                        ))}
                        {orders.length === 0 && (
                          <tr><td colSpan={7} className="py-4 text-gray-400">No orders yet.</td></tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>

                <aside className="w-full lg:w-[480px] p-4 bg-gray-800/70 rounded border border-gray-700">
                  <h4 className="text-lg font-semibold mb-4">Products</h4>
                  <div className="max-h-[80vh] lg:max-h-[84vh] overflow-auto">
                    <ProductManager />
                  </div>
                </aside>
              </div>
            </div>
          )}
        </div>
      </main>
      {selectedOrder && (
        <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50">
          <div className="bg-gray-900 p-6 rounded-lg w-11/12 md:w-3/4 lg:w-1/2 max-h-[90vh] overflow-auto">
            <div className="flex justify-between items-center mb-4">
              <h3 className="text-xl font-bold">Order #{selectedOrder.id}</h3>
              <button onClick={()=>{ setSelectedOrder(null); }} className="text-gray-400">Close</button>
            </div>
            <div className="space-y-3">
              <div><strong>When:</strong> {(function(){ const d=new Date(selectedOrder.created_at); return isNaN(d.getTime()) ? '-' : d.toLocaleString(); })()}</div>
              <div><strong>Customer:</strong> {selectedOrder.customer_name} — <span className="text-sm text-gray-400">{selectedOrder.customer_email}</span></div>
              <div><strong>Address:</strong> <div className="text-sm text-gray-300">{selectedOrder.shipping_address}</div></div>
              <div>
                <strong>Items:</strong>
                  <ul className="list-disc ml-6 mt-2">
                  {(function(){
                    try{
                      const raw = selectedOrder.items;
                      const items = typeof raw === 'string' ? JSON.parse(raw) : (Array.isArray(raw) ? raw : []);
                      if (!items || items.length === 0) return <li className="text-gray-400">No items</li>;
                      return items.map((it, idx) => (
                        <li key={idx}>{(it.qty||it.quantity||1)}× {it.name || it.title || it.product} — ${formatPrice(parseFloat(it.price||it.unit_price||0)||0)}</li>
                      ));
                    }catch(e){
                      return <li className="text-gray-400">Unable to parse items</li>;
                    }
                  })()}
                </ul>
              </div>
              <div className="font-bold">Total: ${formatPrice(parseFloat(selectedOrder.total) || 0)}</div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

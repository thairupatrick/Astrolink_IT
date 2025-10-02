import React, { useEffect, useState } from "react";
import axios from "axios";
import ProductForm from "./ProductForm";
import ProductCard from "./ProductCard";

export default function ProductManager() {
  const [products, setProducts] = useState([]);

  const fetchProducts = async () => {
    try {
      const res = await axios.get("http://127.0.0.1:5000/api/products");
      setProducts(res.data || []);
    } catch (err) {
      console.error("Failed to fetch products", err);
    }
  };

  useEffect(() => { fetchProducts(); }, []);

  const [editing, setEditing] = useState(null);

  const handleDelete = async (product) => {
    if (!confirm(`Delete ${product.name}?`)) return;
    try {
      const token = localStorage.getItem("token");
      await axios.delete(`http://127.0.0.1:5000/api/products/${product.id}`, { headers: { Authorization: `Bearer ${token}` } });
      fetchProducts();
    } catch (err) {
      alert("Delete failed");
    }
  };

  const handleEdit = (product) => {
    setEditing(product);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const handleUpdate = async (updated) => {
    try {
      const token = localStorage.getItem("token");
      await axios.put(`http://127.0.0.1:5000/api/products/${updated.id}`, updated, { headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" } });
      setEditing(null);
      fetchProducts();
    } catch (err) {
      alert("Update failed");
    }
  };

  return (
    <div>
      <div className="flex justify-between items-center mb-4">
        <h2 className="text-xl font-semibold">{editing ? `Edit: ${editing.name}` : "Add Product"}</h2>
      </div>

      <div className="grid grid-cols-1 gap-4">
        <div className="p-4 bg-gray-800/70 rounded border border-gray-700">
          {editing ? (
            <ProductForm onSuccess={() => handleUpdate(editing)} initialData={editing} isEdit onDone={() => setEditing(null)} />
          ) : (
            <ProductForm onSuccess={fetchProducts} />
          )}
        </div>

        <div className="p-4 bg-gray-800/70 rounded border border-gray-700">
          <h3 className="text-lg font-semibold mb-3">Existing Products</h3>
          <div className="grid gap-4">
            {products.map((p) => (
              <ProductCard key={p.id} product={p} onEdit={handleEdit} onDelete={handleDelete} />
            ))}
            {products.length === 0 && <p className="text-gray-400">No products yet.</p>}
          </div>
        </div>
      </div>
    </div>
  );
}


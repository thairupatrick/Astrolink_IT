import React from "react";
import AdminSidebar from "../components/AdminSidebar";
import ProductManager from "../components/ProductManager";

export default function AdminProducts() {
  return (
    <div className="flex">
      <aside className="w-60 hidden lg:block">
        <AdminSidebar />
      </aside>
      <main className="flex-1 p-6">
        <div className="max-w-4xl">
          <h1 className="text-2xl font-bold mb-4">Products</h1>
          <ProductManager />
        </div>
      </main>
    </div>
  );
}

import React from "react";

/**
 * Một component Card (Thẻ) đơn giản để bọc nội dung.
 */
export default function Card({ children, className = "" }) {
  return (
    <div
      className={`h-full w-full rounded-2xl border border-gray-400 p-4 ${className}`}
    >
      {children}
    </div>
  );
}

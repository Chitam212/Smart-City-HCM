import React from "react";

/**
 * Một component Nút (Button) chung.
 * Nó nhận tất cả props của thẻ <button> (như onClick, disabled)
 * và thêm các class Tailwind mặc định.
 * prop 'variant' có thể là 'primary', 'secondary', 'danger'
 */
export default function Button({
  children,
  onClick,
  disabled,
  variant = "primary",
  className = "",
}) {
  const baseStyle =
    "flex items-center justify-center gap-2 rounded-xl py-3 px-5 text-white transition-colors disabled:opacity-50";

  const variants = {
    primary: "bg-blue-600 hover:bg-blue-700",
    secondary: "bg-gray-400 hover:bg-gray-600",
    danger: "bg-red-500 hover:bg-red-600",
    success: "bg-green-600 hover:bg-green-700",
    location: "bg-red-400 hover:bg-red-800",
  };

  return (
    <button
      onClick={onClick}
      disabled={disabled}
      className={`${baseStyle} ${variants[variant]} ${className}`}
    >
      {children}
    </button>
  );
}

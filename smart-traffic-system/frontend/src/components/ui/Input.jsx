import React from "react";

/**
 * Một component Input chung.
 * CẬP NHẬT:
 * - Bỏ 'readOnly'
 * - Thêm 'onChange', 'onFocus', 'onBlur'
 */
export default function Input({
  value,
  placeholder,
  onChange, // Thêm mới
  onFocus, // Thêm mới
  onBlur, // Thêm mới
  onClick,
  icon: Icon,
  iconColor = "text-gray-400",
  isFocused = false,
}) {
  const focusStyle = isFocused
    ? "border-blue-500 ring-2 ring-blue-300"
    : "border-gray-400";

  return (
    <div className="relative">
      {Icon && (
        <Icon
          className={`absolute top-1/2 right-3 -translate-y-1/2 text-lg ${iconColor}`}
        />
      )}
      <input
        type="text"
        placeholder={placeholder}
        value={value}
        onChange={onChange} // Thêm mới
        onFocus={onFocus} // Thêm mới
        onBlur={onBlur} // Thêm mới
        onClick={onClick}
        className={`w-full rounded-xl border p-3 pr-10 transition-all ${focusStyle}`}
      />
    </div>
  );
}

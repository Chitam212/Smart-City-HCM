/**
 * Định dạng tọa độ thành chuỗi (6 chữ số sau dấu phẩy)
 */
export const formatCoords = (pos) => {
  if (!pos || !Array.isArray(pos) || pos.length < 2) {
    return "";
  }
  return `${pos[0].toFixed(6)}, ${pos[1].toFixed(6)}`;
};

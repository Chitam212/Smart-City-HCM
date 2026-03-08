import React from "react";
import { useMap } from "../context/MapContext";
import Card from "../ui/Card"; // Dùng Card UI

export default function InfoPanel() {
  const { routeInfo, directions } = useMap(); // ⭐ Lấy cả directions

  return (
    <Card className="text-sm text-gray-600">
      {/* Tổng quan lộ trình */}
      <div className="mb-4 border-b pb-3">
        <p className="font-semibold text-gray-800">{routeInfo}</p>
      </div>

      {/* Chi tiết từng bước */}
      {directions && directions.length > 0 ? (
        <div className="space-y-3">
          <h3 className="font-semibold text-gray-700 text-base mb-2">
            📍 Lộ trình chi tiết:
          </h3>
          <div className="max-h-96 overflow-y-auto space-y-2">
            {directions.map((dir, index) => (
              <div
                key={index}
                className="flex gap-3 p-3 bg-gray-50 rounded-lg border border-gray-200 hover:bg-gray-100 transition-colors"
              >
                {/* Số bước */}
                <div className="flex-shrink-0 w-8 h-8 bg-blue-500 text-white rounded-full flex items-center justify-center font-bold text-sm">
                  {dir.step}
                </div>
                
                {/* Nội dung */}
                <div className="flex-1 min-w-0">
                  {/* Hướng dẫn */}
                  <p className="font-medium text-gray-800 mb-1">
                    {dir.instruction}
                  </p>
                  
                  {/* Tên đường */}
                  <p className="text-gray-600 mb-1">
                    <span className="text-blue-600 font-semibold">
                      {dir.street}
                    </span>
                  </p>
                  
                  {/* Khoảng cách và thời gian */}
                  <div className="flex gap-4 text-xs text-gray-500">
                    <span>📏 {dir.distance} km</span>
                    <span>⏱️ {dir.duration} phút</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <p className="italic text-gray-500 text-center py-4">
          Chọn điểm đi và đến để xem lộ trình chi tiết
        </p>
      )}
    </Card>
  );
}

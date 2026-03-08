import React from "react";
import {
  FaMapMarkerAlt,
  FaRoute,
  FaPlay,
  FaLocationArrow,
  FaTimes,
} from "react-icons/fa";
import MapView from "../Map/2MapView";
export default function LayoutGroup() {
  return (
    <div className="flex h-screen w-screen gap-4 bg-gray-50 p-4">
      {/* SIDEBAR */}
      <div className="flex w-1/3 flex-col gap-4">
        <div className="relative">
          <FaMapMarkerAlt className="absolute top-1/2 right-3 -translate-y-1/2 text-lg text-blue-600" />
          <input
            type="text"
            placeholder="Điểm đi…"
            className="w-full rounded-xl border border-gray-400 p-3 pr-10"
          />
        </div>

        <div className="relative">
          <FaMapMarkerAlt className="absolute top-1/2 right-3 -translate-y-1/2 text-lg text-red-500" />
          <input
            type="text"
            placeholder="Điểm đến…"
            className="w-full rounded-xl border border-gray-400 p-3 pr-10"
          />
        </div>

        <div className="mt-4 flex flex-col gap-3">
          <button className="flex items-center justify-center gap-2 rounded-xl bg-blue-600 py-3 text-white hover:bg-blue-700">
            <FaRoute /> Tìm đường
          </button>

          <button className="flex items-center justify-center gap-2 rounded-xl bg-green-600 py-3 text-white hover:bg-green-700">
            <FaPlay /> Bắt đầu
          </button>

          <div className="flex items-center justify-center gap-4">
            <button className="flex items-center justify-center gap-2 rounded-xl bg-red-400 px-5 py-3 text-white hover:bg-red-800">
              <FaLocationArrow /> Vị trí cá nhân
            </button>

            <button className="flex items-center justify-center gap-2 rounded-xl bg-gray-400 px-5 py-3 text-white hover:bg-gray-600">
              <FaTimes /> Xoá
            </button>
          </div>
        </div>

        {/* Lộ trình hiển thị ở đây*/}
        <div className="h-full w-full rounded-2xl border border-gray-400 p-4 text-sm text-gray-600">
          <p className="text-gray-500 italic">
            Thông tin lộ trình sẽ hiển thị ở đây…
          </p>
        </div>
      </div>

      {/*Map*/}
      <div className="flex flex-1 items-center justify-center overflow-hidden rounded-2xl border border-gray-400 bg-gray-200">
        <MapView />
      </div>
    </div>
  );
}

import React from "react";
import { MapProvider } from "./components/context/MapContext";
import { UiProvider } from "./components/context/UIContext";
import ErrorBoundary, { MapErrorBoundary } from "./components/ErrorBoundary";

// Import các component layout chính
import Header from "./components/Layout/Header"; // SỬA Ở ĐÂY
import Sidebar from "./components/Layout/Sidebar"; // SỬA Ở ĐÂY
import MapView from "./components/Map/MapView";

/**
 * Component ráp nối bố cục chính
 * Task G: Wrapped with Error Boundaries
 */
function MainLayout() {
  return (
    <div className="flex h-screen w-screen flex-col bg-gray-50">
      <ErrorBoundary>
        <Header />
      </ErrorBoundary>
      <div className="flex flex-1 gap-4 overflow-hidden p-4">
        {/* Sidebar */}
        <ErrorBoundary>
          <Sidebar />
        </ErrorBoundary>

        {/* Map - with specialized map error boundary */}
        <div className="flex flex-1 items-center justify-center overflow-hidden rounded-2xl border border-gray-400">
          <MapErrorBoundary>
            <MapView />
          </MapErrorBoundary>
        </div>
      </div>
    </div>
  );
}

/**
 * App.jsx là nơi "bọc" các Provider
 * Task G: Top-level Error Boundary for entire app
 */
export default function App() {
  return (
    <ErrorBoundary>
      <UiProvider>
        <MapProvider>
          <MainLayout />
        </MapProvider>
      </UiProvider>
    </ErrorBoundary>
  );
}

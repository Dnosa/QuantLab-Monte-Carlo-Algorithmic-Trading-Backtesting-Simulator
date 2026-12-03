'use client';

import React from "react";
import { LayoutProvider } from "./LayoutContext";
import Sidebar from "./Sidebar";
import TopBar from "./TopBar";

export const DashboardLayout: React.FC<{ children: React.ReactNode }> = ({
  children,
}) => {
  return (
    <LayoutProvider>
      <div className="min-h-screen bg-[#0f1117] text-[#e4e4e7] flex">
        {/* Sidebar */}
        <Sidebar />

        {/* Main Content Area */}
        <div className="flex-1 flex flex-col min-w-0 lg:pl-[280px] transition-all duration-300">
          <TopBar />
          <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto animate-fade-in">
            {children}
          </main>
        </div>
      </div>
    </LayoutProvider>
  );
};

export default DashboardLayout;

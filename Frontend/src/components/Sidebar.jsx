import React from 'react';
import { NavLink } from 'react-router-dom';
import { LayoutDashboard, FileUp, Scale, ShieldAlert } from 'lucide-react';

const Sidebar = () => {
  const navItems = [
    { path: '/dashboard', icon: LayoutDashboard, label: 'Dashboard' },
    { path: '/upload', icon: FileUp, label: 'Upload Document' },
    { path: '/dispute', icon: ShieldAlert, label: 'File Dispute' },
    { path: '/judge', icon: Scale, label: 'Judge Panel' },
  ];

  return (
    <div className="w-64 bg-white border-r border-slate-200 flex flex-col">
      <div className="h-16 flex items-center px-6 border-b border-slate-200">
        <Scale className="w-8 h-8 text-indigo-600 mr-3" />
        <span className="font-bold text-xl text-slate-800">ClearTitle</span>
      </div>
      
      <div className="flex-1 py-6 flex flex-col gap-2 px-4">
        {navItems.map((item) => (
          <NavLink
            key={item.path}
            to={item.path}
            className={({ isActive }) =>
              `flex items-center px-4 py-3 rounded-lg transition-colors ${
                isActive
                  ? 'bg-indigo-50 text-indigo-700 font-medium'
                  : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
              }`
            }
          >
            <item.icon className="w-5 h-5 mr-3" />
            {item.label}
          </NavLink>
        ))}
      </div>
      
      <div className="p-4 border-t border-slate-200">
        <div className="bg-slate-50 p-4 rounded-lg">
          <p className="text-xs text-slate-500 font-medium uppercase tracking-wider mb-1">Network</p>
          <div className="flex items-center">
            <div className="w-2 h-2 rounded-full bg-emerald-500 mr-2"></div>
            <span className="text-sm font-medium text-slate-700">Ganache Local</span>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Sidebar;

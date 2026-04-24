import React, { useState, useEffect } from 'react';
import { Activity, ShieldCheck, AlertTriangle, Scale } from 'lucide-react';
import api from '../api/axios';

const Dashboard = () => {
  const [stats, setStats] = useState({
    totalCases: 0,
    secureDocs: 0,
    tamperedDocs: 0,
    pendingDisputes: 0
  });

  useEffect(() => {
    // In a real app, this would be an API call to a stats endpoint.
    // We are mocking it for the UI display based on the requirements.
    setStats({
      totalCases: 24,
      secureDocs: 18,
      tamperedDocs: 2,
      pendingDisputes: 4
    });
  }, []);

  const statCards = [
    { title: 'Total Cases', value: stats.totalCases, icon: Activity, color: 'text-blue-600', bg: 'bg-blue-50' },
    { title: 'Secure Documents', value: stats.secureDocs, icon: ShieldCheck, color: 'text-emerald-600', bg: 'bg-emerald-50' },
    { title: 'Tampered Docs', value: stats.tamperedDocs, icon: AlertTriangle, color: 'text-rose-600', bg: 'bg-rose-50' },
    { title: 'Pending Disputes', value: stats.pendingDisputes, icon: Scale, color: 'text-amber-600', bg: 'bg-amber-50' },
  ];

  return (
    <div className="p-8 max-w-7xl mx-auto">
      <header className="mb-8">
        <h1 className="text-3xl font-bold text-slate-900 tracking-tight">Overview</h1>
        <p className="text-slate-500 mt-1">Real-time status of land document verification and disputes.</p>
      </header>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
        {statCards.map((stat, index) => (
          <div key={index} className="bg-white p-6 rounded-2xl border border-slate-100 shadow-sm hover:shadow-md transition-shadow">
            <div className="flex justify-between items-start">
              <div>
                <p className="text-sm font-medium text-slate-500 mb-1">{stat.title}</p>
                <h3 className="text-3xl font-bold text-slate-900">{stat.value}</h3>
              </div>
              <div className={`p-3 rounded-xl ${stat.bg}`}>
                <stat.icon className={`w-6 h-6 ${stat.color}`} />
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="bg-white rounded-2xl border border-slate-100 shadow-sm overflow-hidden">
        <div className="p-6 border-b border-slate-100">
          <h2 className="text-lg font-bold text-slate-900">Recent Activity</h2>
        </div>
        <div className="divide-y divide-slate-100">
          {[1, 2, 3].map((i) => (
            <div key={i} className="p-6 flex items-center justify-between hover:bg-slate-50 transition-colors">
              <div className="flex items-center gap-4">
                <div className="w-10 h-10 rounded-full bg-indigo-50 flex items-center justify-center">
                  <Activity className="w-5 h-5 text-indigo-600" />
                </div>
                <div>
                  <p className="text-sm font-medium text-slate-900">Document Uploaded & Verified</p>
                  <p className="text-xs text-slate-500 mt-0.5">Sale_Deed_Plot99X.pdf • Case #102{i}</p>
                </div>
              </div>
              <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-emerald-100 text-emerald-800">
                Authentic
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

export default Dashboard;

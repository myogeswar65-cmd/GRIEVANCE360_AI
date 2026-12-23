import React, { useState } from 'react'
import { AlertTriangle, MapPinned, Layers } from 'lucide-react'
import {
  CATEGORY_COLORS,
  CATEGORY_LABELS,
  type CivicPulseOverview,
} from '../types/grievance'
import { CivicMap } from '../components/CivicMap'

interface CivicPulseGeoProps {
  data: CivicPulseOverview | null
  onSelectGrievance: (id: number) => void
}

export const CivicPulseGeo: React.FC<CivicPulseGeoProps> = ({
  data,
  onSelectGrievance,
}) => {
  const [selectedCategory, setSelectedCategory] = useState<string>('all')

  if (!data) {
    return (
      <div className="civic-card p-8 text-center text-sm text-slate-500">
        Loading CivicPulse geo-intelligence...
      </div>
    )
  }

  const maxCatCount = Math.max(
    ...data.category_breakdown.map((c) => c.count),
    1
  )

  return (
    <div className="space-y-5">
      {/* Explicit Signal Disclaimer */}
      <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-300 flex items-start gap-2.5 text-xs text-amber-950">
        <AlertTriangle className="w-4 h-4 shrink-0 text-amber-700 mt-0.5" />
        <div>
          <strong>Investigation Signal Notice:</strong> {data.disclaimer}
        </div>
      </div>

      {/* Category Filters */}
      <div className="flex flex-wrap items-center gap-2">
        <button
          onClick={() => setSelectedCategory('all')}
          className={`px-3 py-1.5 rounded-full text-xs font-semibold border transition-colors ${
            selectedCategory === 'all'
              ? 'bg-[#142B4A] text-white border-[#142B4A]'
              : 'bg-[#FFFDF7] text-[#142B4A] border-[#D4CEC0] hover:bg-[#EAF1F8]'
          }`}
        >
          All Categories ({data.total_mapped_complaints})
        </button>
        {data.category_breakdown.map((item) => {
          const active = selectedCategory === item.category
          return (
            <button
              key={item.category}
              onClick={() => setSelectedCategory(item.category)}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold border transition-colors ${
                active
                  ? 'bg-[#1D416B] text-white border-[#1D416B]'
                  : 'bg-[#FFFDF7] text-[#142B4A] border-[#D4CEC0] hover:bg-[#EAF1F8]'
              }`}
            >
              <span
                className="w-2 h-2 rounded-full"
                style={{ backgroundColor: CATEGORY_COLORS[item.category] || '#3976B9' }}
              />
              {item.label} ({item.count})
            </button>
          )
        })}
      </div>

      {/* Interactive Map + Hotspot Signals */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
        <div className="civic-card p-4 xl:col-span-2 space-y-3">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <h3 className="text-sm font-bold text-[#142B4A] flex items-center gap-2">
              <MapPinned className="w-4 h-4 text-[#3976B9]" />
              Interactive Municipal Complaint Map
            </h3>
            <span className="text-[11px] text-slate-600">
              Dashed rings = spatial + semantic cluster radius ({data.cluster_radius_km} km)
            </span>
          </div>
          <CivicMap
            data={data}
            selectedCategory={selectedCategory}
            onSelectPoint={onSelectGrievance}
          />
          <div className="flex flex-wrap gap-3 text-[11px] text-slate-600 pt-1">
            {Object.entries(CATEGORY_LABELS).map(([k, label]) => (
              <span key={k} className="inline-flex items-center gap-1.5">
                <span
                  className="w-2.5 h-2.5 rounded-full"
                  style={{ backgroundColor: CATEGORY_COLORS[k] }}
                />
                {label}
              </span>
            ))}
          </div>
        </div>

        <div className="civic-card p-5 space-y-3 flex flex-col">
          <div>
            <h3 className="text-sm font-bold text-[#142B4A]">
              Recurring Issue Hotspot Signals ({data.hotspot_signal_count})
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Grouped geographically close complaints in the same civic category
            </p>
          </div>
          <div className="space-y-3 overflow-y-auto max-h-[430px] pr-1">
            {data.clusters.length === 0 ? (
              <p className="text-xs text-slate-500 py-6 text-center">
                No recurring clusters detected within {data.cluster_radius_km} km.
              </p>
            ) : (
              data.clusters.map((cluster) => (
                <div
                  key={cluster.cluster_id}
                  className="p-3.5 rounded-lg bg-[#EAF1F8] border border-[#C3D5E8] space-y-1.5 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-[#142B4A]">
                      {cluster.cluster_id} · {cluster.category_label}
                    </span>
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                        cluster.signal_strength === 'HIGH_SIGNAL'
                          ? 'bg-amber-200 text-amber-950'
                          : 'bg-white text-[#1D416B] border border-[#B8CBE0]'
                      }`}
                    >
                      {cluster.signal_strength === 'HIGH_SIGNAL'
                        ? 'High Signal'
                        : 'Moderate Signal'}
                    </span>
                  </div>
                  <p className="text-slate-700">{cluster.summary}</p>
                  <p className="text-[11px] font-mono text-[#1D416B]">
                    IDs: {cluster.tracking_ids.join(', ')}
                  </p>
                  <p className="text-[10px] text-amber-900 bg-amber-50/90 border border-amber-200 rounded px-2 py-1">
                    {cluster.investigation_notice}
                  </p>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Category & Locality Patterns */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="civic-card p-5 space-y-3">
          <h4 className="text-sm font-bold text-[#142B4A] flex items-center gap-2">
            <Layers className="w-4 h-4 text-[#3976B9]" />
            Category-wise Complaint Patterns
          </h4>
          <div className="space-y-2.5">
            {data.category_breakdown.map((item) => (
              <div key={item.category} className="space-y-1 text-xs">
                <div className="flex justify-between">
                  <span className="font-medium text-[#142B4A]">{item.label}</span>
                  <span className="font-bold text-[#1D416B]">{item.count}</span>
                </div>
                <div className="h-2.5 rounded-full bg-stone-200 overflow-hidden">
                  <div
                    className="h-full rounded-full"
                    style={{
                      width: `${(item.count / maxCatCount) * 100}%`,
                      backgroundColor: CATEGORY_COLORS[item.category] || '#3976B9',
                    }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="civic-card overflow-hidden">
          <div className="px-5 py-4 border-b border-[#E3DDD0]">
            <h4 className="text-sm font-bold text-[#142B4A]">
              Locality-wise Concentration Summary
            </h4>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#EAF1F8]/70 text-[#1D416B] font-semibold">
                <tr>
                  <th className="px-4 py-2.5">Locality</th>
                  <th className="px-4 py-2.5">Complaints</th>
                  <th className="px-4 py-2.5">Dominant Category</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EAE5D8]">
                {data.locality_breakdown.map((row) => (
                  <tr key={row.locality}>
                    <td className="px-4 py-2.5 font-semibold text-[#142B4A]">
                      {row.locality}
                    </td>
                    <td className="px-4 py-2.5 font-bold text-[#1D416B]">{row.count}</td>
                    <td className="px-4 py-2.5 text-slate-700">
                      {row.dominant_category_label} ({row.dominant_count})
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  )
}

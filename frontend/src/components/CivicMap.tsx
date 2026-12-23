import React, { useMemo, useState } from 'react'
import { CATEGORY_COLORS, type CivicPulseOverview } from '../types/grievance'

interface CivicMapProps {
  data: CivicPulseOverview
  selectedCategory: string
  onSelectPoint?: (grievanceId: number) => void
}

/**
 * Interactive municipal coordinate map rendered with crisp SVG projection.
 * Works reliably offline (zero third-party tile failures) while supporting
 * category filtering, hover inspection, click selection, and hotspot radius rings.
 */
export const CivicMap: React.FC<CivicMapProps> = ({
  data,
  selectedCategory,
  onSelectPoint,
}) => {
  const [hoveredId, setHoveredId] = useState<number | null>(null)
  const [hoveredCluster, setHoveredCluster] = useState<string | null>(null)

  const filteredPoints = useMemo(
    () =>
      selectedCategory === 'all'
        ? data.points
        : data.points.filter((p) => p.category === selectedCategory),
    [data.points, selectedCategory]
  )

  const filteredClusters = useMemo(
    () =>
      selectedCategory === 'all'
        ? data.clusters
        : data.clusters.filter((c) => c.category === selectedCategory),
    [data.clusters, selectedCategory]
  )

  const bounds = useMemo(() => {
    const pts = data.points
    if (!pts.length) {
      return { minLat: 17.33, maxLat: 17.51, minLng: 78.34, maxLng: 78.57 }
    }
    const lats = pts.map((p) => p.latitude)
    const lngs = pts.map((p) => p.longitude)
    const padLat = Math.max(0.025, (Math.max(...lats) - Math.min(...lats)) * 0.16)
    const padLng = Math.max(0.025, (Math.max(...lngs) - Math.min(...lngs)) * 0.14)
    return {
      minLat: Math.min(...lats) - padLat,
      maxLat: Math.max(...lats) + padLat,
      minLng: Math.min(...lngs) - padLng,
      maxLng: Math.max(...lngs) + padLng,
    }
  }, [data.points])

  const W = 760
  const H = 410
  const project = (lat: number, lng: number) => {
    const x = ((lng - bounds.minLng) / Math.max(bounds.maxLng - bounds.minLng, 0.001)) * W
    const y =
      H - ((lat - bounds.minLat) / Math.max(bounds.maxLat - bounds.minLat, 0.001)) * H
    return { x, y }
  }

  // Unique locality labels for subtle geographic orientation
  const localityAnchors = useMemo(() => {
    const map = new Map<string, { lat: number; lng: number; count: number }>()
    for (const p of data.points) {
      const curr = map.get(p.locality)
      if (!curr) {
        map.set(p.locality, { lat: p.latitude, lng: p.longitude, count: 1 })
      } else {
        map.set(p.locality, {
          lat: (curr.lat * curr.count + p.latitude) / (curr.count + 1),
          lng: (curr.lng * curr.count + p.longitude) / (curr.count + 1),
          count: curr.count + 1,
        })
      }
    }
    return Array.from(map.entries()).map(([name, info]) => ({ name, ...info }))
  }, [data.points])

  const hoveredPoint = filteredPoints.find((p) => p.id === hoveredId) || null
  const activeClusterObj = filteredClusters.find((c) => c.cluster_id === hoveredCluster) || null

  return (
    <div className="relative w-full rounded-xl overflow-hidden border border-[#C8D6E5] bg-[#EAF1F8]">
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="w-full h-[380px] sm:h-[420px] block select-none"
        role="img"
        aria-label="CivicPulse interactive grievance coordinate map"
      >
        <defs>
          <pattern id="civicGrid" width="44" height="44" patternUnits="userSpaceOnUse">
            <path
              d="M 44 0 L 0 0 0 44"
              fill="none"
              stroke="#D2E0EE"
              strokeWidth="1"
            />
          </pattern>
        </defs>

        {/* Subtle topographic civic canvas */}
        <rect width={W} height={H} fill="#F2F6FA" />
        <rect width={W} height={H} fill="url(#civicGrid)" />

        {/* Subtle stylized arterial road/water bands for spatial legibility */}
        <path
          d={`M 40 ${H * 0.62} Q ${W * 0.35} ${H * 0.48} ${W * 0.62} ${H * 0.56} T ${W - 20} ${H * 0.42}`}
          fill="none"
          stroke="#DCE7F2"
          strokeWidth="14"
          strokeLinecap="round"
        />
        <path
          d={`M ${W * 0.18} 20 L ${W * 0.46} ${H * 0.52} L ${W * 0.85} ${H - 25}`}
          fill="none"
          stroke="#E5E1D6"
          strokeWidth="5"
          strokeDasharray="6 6"
        />
        <path
          d={`M ${W * 0.12} ${H - 30} Q ${W * 0.45} ${H * 0.25} ${W * 0.92} ${H * 0.22}`}
          fill="none"
          stroke="#E5E1D6"
          strokeWidth="4"
        />

        {/* Cluster investigation rings */}
        {filteredClusters.map((cluster) => {
          const { x, y } = project(cluster.center_lat, cluster.center_lng)
          const color = CATEGORY_COLORS[cluster.category] || '#3976B9'
          const r = cluster.signal_strength === 'HIGH_SIGNAL' ? 42 : 30
          return (
            <g
              key={cluster.cluster_id}
              onMouseEnter={() => setHoveredCluster(cluster.cluster_id)}
              onMouseLeave={() => setHoveredCluster(null)}
              className="cursor-pointer"
            >
              <circle
                cx={x}
                cy={y}
                r={r}
                fill={color}
                fillOpacity={0.14}
                stroke={color}
                strokeWidth={1.8}
                strokeDasharray="5 4"
              />
              <text
                x={x}
                y={y - r - 6}
                textAnchor="middle"
                fontSize="10"
                fontWeight="700"
                fill="#142B4A"
              >
                {cluster.cluster_id} ({cluster.complaint_count})
              </text>
            </g>
          )
        })}

        {/* Locality orientation labels */}
        {localityAnchors.map((loc) => {
          const { x, y } = project(loc.lat, loc.lng)
          return (
            <text
              key={loc.name}
              x={x}
              y={y + 20}
              textAnchor="middle"
              fontSize="10.5"
              fontWeight="600"
              fill="#4B627B"
            >
              {loc.name}
            </text>
          )
        })}

        {/* Complaint markers */}
        {filteredPoints.map((pt, idx) => {
          const base = project(pt.latitude, pt.longitude)
          // Gentle deterministic micro-jitter so exact co-located points stay individually clickable
          const angle = (idx * 137.5 * Math.PI) / 180
          const x = base.x + Math.cos(angle) * 4
          const y = base.y + Math.sin(angle) * 4
          const color = CATEGORY_COLORS[pt.category] || '#3976B9'
          const isHovered = hoveredId === pt.id
          const isOpen = !['RESOLVED', 'CLOSED'].includes(pt.status)

          return (
            <g
              key={pt.id}
              className="cursor-pointer transition-transform"
              onMouseEnter={() => setHoveredId(pt.id)}
              onMouseLeave={() => setHoveredId(null)}
              onClick={() => onSelectPoint && onSelectPoint(pt.id)}
            >
              <circle
                cx={x}
                cy={y}
                r={isHovered ? 11 : pt.priority_level === 'CRITICAL' ? 8.5 : 7}
                fill={color}
                stroke="#FFFDF7"
                strokeWidth={2.2}
                opacity={isOpen ? 0.96 : 0.62}
              />
              {pt.priority_level === 'CRITICAL' && isOpen && (
                <circle
                  cx={x}
                  cy={y}
                  r={12}
                  fill="none"
                  stroke="#B91C1C"
                  strokeWidth={1.3}
                  opacity={0.7}
                />
              )}
            </g>
          )
        })}
      </svg>

      {/* Coordinate watermark */}
      <div className="absolute bottom-2.5 left-3 px-2.5 py-1 rounded bg-[#FFFDF7]/90 border border-[#D4DEE9] text-[10px] font-medium text-[#1D416B]">
        Hyderabad Municipal Grid · Lat {bounds.minLat.toFixed(2)}–{bounds.maxLat.toFixed(2)} · Radius {data.cluster_radius_km} km
      </div>

      {/* Interactive tooltip overlay */}
      {(hoveredPoint || activeClusterObj) && (
        <div className="absolute top-3 right-3 max-w-xs p-3 rounded-lg bg-[#FFFDF7] border border-[#1D416B]/25 shadow-lg text-xs text-[#142B4A] pointer-events-none">
          {hoveredPoint ? (
            <>
              <div className="flex items-center justify-between gap-2 mb-1">
                <span className="font-bold">{hoveredPoint.tracking_id}</span>
                <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded bg-[#EAF1F8] text-[#1D416B]">
                  {hoveredPoint.category_label}
                </span>
              </div>
              <p className="font-medium text-slate-700 mb-1">
                {hoveredPoint.locality} {hoveredPoint.ward ? `· ${hoveredPoint.ward}` : ''}
              </p>
              <p className="text-slate-600 line-clamp-2 mb-1.5">{hoveredPoint.summary}</p>
              <p className="text-[10px] text-[#3976B9] font-semibold">
                Click marker to inspect full lifecycle & audit log
              </p>
            </>
          ) : activeClusterObj ? (
            <>
              <div className="font-bold mb-1">
                Cluster Signal {activeClusterObj.cluster_id}
              </div>
              <p className="text-slate-700 mb-1">{activeClusterObj.summary}</p>
              <p className="text-[10px] text-amber-800 bg-amber-50 border border-amber-200 rounded px-1.5 py-1">
                {activeClusterObj.investigation_notice}
              </p>
            </>
          ) : null}
        </div>
      )}
    </div>
  )
}

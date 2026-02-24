import { useEffect, useRef, useState, useCallback, useMemo } from "react";
import { MapContainer, TileLayer, GeoJSON, Marker, Popup, useMap } from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { DistrictData } from "@/data/mockData";

// ── Fix Leaflet's missing default marker icons when bundled with Vite ─────────
import markerIcon2x from "leaflet/dist/images/marker-icon-2x.png";
import markerIcon from "leaflet/dist/images/marker-icon.png";
import markerShadow from "leaflet/dist/images/marker-shadow.png";
delete (L.Icon.Default.prototype as any)._getIconUrl;
L.Icon.Default.mergeOptions({
  iconUrl: markerIcon,
  iconRetinaUrl: markerIcon2x,
  shadowUrl: markerShadow,
});

type QuarterLabel = "Q1" | "Q2" | "Q3" | "Q4";

interface TamilNaduMapProps {
  districts: DistrictData[];
  selectedDistrict: string | null;
  onSelectDistrict: (id: string) => void;
  selectedQuarter?: QuarterLabel | null;
}

// ── GeoJSON id → app district id mapping ─────────────────────────────────────
// The GeoJSON uses Tamil Nadu Survey spellings; the app uses simplified IDs.
// Chengalpattu has its own polygon (added to the GeoJSON by splitting the old
// pre-2019 Kancheepuram polygon at latitude 12.67).
const GEO_TO_APP_ID: Record<string, string> = {
  kancheepuram: "kanchipuram",
  villupuram:   "viluppuram",
  // chengalpattu id matches exactly — no alias needed
};
// All 5 active district GeoJSON IDs
const ACTIVE_GEO_IDS = new Set([
  "chennai",
  "thiruvallur",
  "kancheepuram",   // Kancheepuram proper (southern polygon)
  "chengalpattu",   // Chengalpattu (northern polygon, split from old Kancheepuram)
  "villupuram",
]);

// ── Risk palette ─────────────────────────────────────────────────────────────
const RISK_META = [
  { key: "Normal",   color: "#16a34a", border: "#15803d" },
  { key: "Watch",    color: "#ca8a04", border: "#a16207" },
  { key: "Warning",  color: "#ea580c", border: "#c2410c" },
  { key: "Critical", color: "#dc2626", border: "#991b1b" },
] as const;
const RISK_COLORS: Record<string, string> = Object.fromEntries(RISK_META.map(r => [r.key, r.color]));
const RISK_BORDER:  Record<string, string> = Object.fromEntries(RISK_META.map(r => [r.key, r.border]));

const hospitalLocations = [
  { name: "Apollo Hospital Greams Road", district: "Chennai", lat: 13.0605, lng: 80.2511 },
  { name: "SIMS Hospitals", district: "Chennai", lat: 13.0526, lng: 80.2125 },
  { name: "Apollo Spectra Hospital", district: "Chennai", lat: 13.0827, lng: 80.2707 },
  { name: "Rela Hospital", district: "Chennai", lat: 12.9516, lng: 80.1410 },
  { name: "MIOT International", district: "Chennai", lat: 13.0124, lng: 80.1885 },

  { name: "Sunshine Multispeciality Hospital", district: "Thiruvallur", lat: 13.1439, lng: 79.9086 },
  { name: "MV Life Care Multispeciality Hospital", district: "Thiruvallur", lat: 13.1500, lng: 79.9100 },
  { name: "Grand Care Multispeciality Hospital", district: "Thiruvallur", lat: 13.1300, lng: 79.9050 },
  { name: "Logidasan Hospital", district: "Thiruvallur", lat: 13.1450, lng: 79.9200 },
  { name: "G.K. Hospitals", district: "Thiruvallur", lat: 13.1400, lng: 79.9000 },

  { name: "Sri Dkk Multispeciality Hospital", district: "Kanchipuram", lat: 12.8342, lng: 79.7036 },
  { name: "Sri Ne Medical Foundation", district: "Kanchipuram", lat: 12.8380, lng: 79.7100 },
  { name: "EMMESS Women Care Centre", district: "Kanchipuram", lat: 12.8300, lng: 79.7050 },
  { name: "Sankara Multi Speciality Hospital", district: "Kanchipuram", lat: 12.8400, lng: 79.6950 },
  { name: "Krupa Hospital", district: "Kanchipuram", lat: 12.8250, lng: 79.7000 },

  { name: "Medway JSP Hospital", district: "Chengalpattu", lat: 12.6841, lng: 79.9836 },
  { name: "Sree Renga Hospital", district: "Chengalpattu", lat: 12.6900, lng: 79.9900 },
  { name: "SIVA Hospital 24x7", district: "Chengalpattu", lat: 12.6800, lng: 79.9800 },
  { name: "Sai Fertility Centre", district: "Chengalpattu", lat: 12.6750, lng: 79.9850 },
  { name: "Athveka Multispeciality Clinic", district: "Chengalpattu", lat: 12.6880, lng: 79.9950 },

  { name: "E.S. Hospital", district: "Viluppuram", lat: 11.9401, lng: 79.4861 },
  { name: "Medway Hospitals", district: "Viluppuram", lat: 11.9450, lng: 79.4900 },
  { name: "Dr Agarwals Eye Hospital", district: "Viluppuram", lat: 11.9300, lng: 79.4800 },
  { name: "Sundara Pandian Bone and Joint Hospital", district: "Viluppuram", lat: 11.9500, lng: 79.5000 },
  { name: "Jayam Nallam Hospital", district: "Viluppuram", lat: 11.9350, lng: 79.4700 }
];

const PLUS_ICON = L.divIcon({
  className: "",
  html: `<div style="width:18px;height:18px;background:#0ea5e9;border-radius:50%;border:2px solid #fff;box-shadow:0 0 6px #0ea5e9aa;display:flex;align-items:center;justify-content:center;"><span style="color:#fff;font-size:13px;font-weight:900;line-height:1;">+</span></div>`,
  iconSize: [18, 18],
  iconAnchor: [9, 9],
});

// ── Auto-fit map to GeoJSON bounds (runs only once) ───────────────────────────
function FitBounds({ layerRef }: { layerRef: React.RefObject<L.GeoJSON | null> }) {
  const map = useMap();
  const done = useRef(false);
  useEffect(() => {
    if (!done.current && layerRef.current) {
      const b = layerRef.current.getBounds();
      if (b.isValid()) { map.fitBounds(b, { padding: [24, 24] }); done.current = true; }
    }
  });
  return null;
}

// ── Tooltip HTML ──────────────────────────────────────────────────────────────
function bar(value: number, color: string) {
  return `<div style="height:5px;background:#e5e7eb;border-radius:3px;margin-top:2px;">
    <div style="height:5px;width:${Math.min(value,100)}%;background:${color};border-radius:3px;"></div></div>`;
}
function buildTooltip(d: DistrictData & { risk: string }) {
  return `
    <div style="font-family:Inter,sans-serif;min-width:170px;">
      <div style="font-size:14px;font-weight:700;color:#111827;margin-bottom:4px;">${d.name}</div>
      <div style="font-size:12px;font-weight:600;color:${RISK_COLORS[d.risk]};margin-bottom:6px;">● ${d.risk} &nbsp;·&nbsp; ${d.confidence}% conf.</div>
      <div style="font-size:11px;color:#6b7280;margin-bottom:1px;">Cluster: <span style="color:#374151;">${d.dominantCluster}</span></div>
      <div style="font-size:11px;color:#6b7280;margin-bottom:8px;">Hospitals: <span style="color:#374151;">${d.activeHospitals}</span></div>
      <div style="font-size:10px;color:#9ca3af;">ER Load &nbsp;${d.erLoad}%</div>${bar(d.erLoad,"#f97316")}
      <div style="font-size:10px;color:#9ca3af;margin-top:5px;">ICU Usage &nbsp;${d.icuUsage}%</div>${bar(d.icuUsage,"#dc2626")}
      <div style="font-size:10px;color:#9ca3af;margin-top:5px;">Fever Cases &nbsp;${d.feverCases}%</div>${bar(d.feverCases,"#ca8a04")}
    </div>`;
}

// ── Floating legend ───────────────────────────────────────────────────────────
function RiskLegend() {
  return (
    <div style={{ position:"absolute", bottom:28, left:12, zIndex:1000,
      background:"rgba(255,255,255,0.92)", border:"1px solid #d1d5db",
      borderRadius:8, padding:"8px 12px", boxShadow:"0 2px 8px rgba(0,0,0,0.15)",
      pointerEvents:"none", backdropFilter:"blur(4px)" }}>
      <div style={{ fontSize:10, fontWeight:700, color:"#6b7280", marginBottom:6,
        letterSpacing:"0.08em", textTransform:"uppercase" }}>Risk Level</div>
      {RISK_META.map(r => (
        <div key={r.key} style={{ display:"flex", alignItems:"center", gap:6, marginBottom:3 }}>
          <div style={{ width:12, height:12, borderRadius:3, background:r.color, flexShrink:0 }} />
          <span style={{ fontSize:11, color:"#374151" }}>{r.key}</span>
        </div>
      ))}
    </div>
  );
}

export default function TamilNaduMap({ districts, selectedDistrict, onSelectDistrict }: TamilNaduMapProps) {
  const geoJsonRef = useRef<L.GeoJSON | null>(null);
  const [geoJsonData, setGeoJsonData] = useState<GeoJSON.FeatureCollection | null>(null);

  // Normalize riskLevel → display string, memoised
  // Also insert GeoJSON-spelling aliases so riskMap["kancheepuram"] / riskMap["villupuram"] work.
  // For Chengalpattu (no own GeoJSON polygon), merge its risk onto the Kancheepuram proxy entry
  // by taking whichever is more severe.
  const riskMap = useMemo(() => {
    const toRisk = (r: string) =>
      r === "normal" ? "Normal" : r === "watch" ? "Watch" : r === "warning" ? "Warning" : "Critical";

    // Build primary map keyed by app ID
    const byAppId = Object.fromEntries(districts.map(d => [d.id, { ...d, risk: toRisk(d.riskLevel) }]));

    // Build final map keyed by GeoJSON ID (add aliases for spelling differences)
    const result: typeof byAppId = {};
    for (const [appId, data] of Object.entries(byAppId)) {
      result[appId] = data;
      // Find if this appId has a GeoJSON alias (reverse of GEO_TO_APP_ID)
      const geoId = Object.entries(GEO_TO_APP_ID).find(([, v]) => v === appId)?.[0];
      if (geoId) result[geoId] = data;
    }
    return result;
  }, [districts]);

  // Changing key forces GeoJSON remount → onEachFeature always runs with fresh data
  // This is the correct fix for the stale-closure problem (no useEffect workaround needed)
  const geoJsonKey = useMemo(
    () => districts.map(d => `${d.id}:${d.riskLevel}`).join("|") + "|" + (selectedDistrict ?? ""),
    [districts, selectedDistrict]
  );

  useEffect(() => {
    fetch("/maps/tamilnadu-districts.geojson")
      .then(r => r.json())
      .then(data => setGeoJsonData(data))
      .catch(err => console.error("[TamilNaduMap] GeoJSON load failed:", err));
  }, []);

  const getStyle = useCallback((feature: GeoJSON.Feature | undefined): L.PathOptions => {
    const geoId = feature?.properties?.id as string | undefined;
    const appId = geoId ? (GEO_TO_APP_ID[geoId] ?? geoId) : undefined;
    const d = geoId ? riskMap[geoId] : undefined;
    const isActive = geoId ? ACTIVE_GEO_IDS.has(geoId) : false;

    if (!isActive || !d) {
      // Non-active district — faint gray context polygon
      return { fillColor: "#d1d5db", fillOpacity: 0.25, color: "#9ca3af", weight: 0.6 };
    }

    const risk = d.risk;
    const selected = appId === selectedDistrict;
    return {
      fillColor:   RISK_COLORS[risk] ?? "#6b7280",
      fillOpacity: selected ? 0.88 : 0.68,
      color:       selected ? "#2563eb" : "#ffffff",
      weight:      selected ? 3 : 1.4,
    };
  }, [riskMap, selectedDistrict]);

  const onEachFeature = useCallback((feature: GeoJSON.Feature, layer: L.Layer) => {
    const geoId = feature.properties?.id as string | undefined;
    if (!geoId) return;

    // Skip non-active districts (no interaction/tooltip)
    if (!ACTIVE_GEO_IDS.has(geoId)) return;

    const d = riskMap[geoId];
    if (!d) return;

    // Resolve app-side ID for selection (so clicking kancheepuram → selects "kanchipuram")
    const appId = GEO_TO_APP_ID[geoId] ?? geoId;

    (layer as L.Path).bindTooltip(buildTooltip(d), {
      sticky: true,
      opacity: 1,
      className: "tn-map-tooltip",
    });

    layer.on({
      click: () => onSelectDistrict(appId),
      mouseover: (e: L.LeafletMouseEvent) => {
        e.target.setStyle({ fillOpacity: 0.92, weight: 2.5, color: RISK_BORDER[d.risk] ?? "#374151" });
      },
      mouseout: (e: L.LeafletMouseEvent) => {
        if (geoJsonRef.current) geoJsonRef.current.resetStyle(e.target);
      },
    });
  }, [riskMap, selectedDistrict, onSelectDistrict]);

  if (!geoJsonData) {
    return (
      <div className="glass-card p-4 flex-1" style={{ minHeight: 400 }}>
        <span className="section-title">Tamil Nadu District Heatmap</span>
        <div className="flex items-center justify-center h-full text-muted-foreground text-sm">Loading map…</div>
      </div>
    );
  }

  return (
    <div className="glass-card p-4 flex-1" style={{ minHeight: 400, maxHeight: 600, position: "relative" }}>
      <span className="section-title">Tamil Nadu District Heatmap</span>
      <div style={{ height: "calc(100% - 32px)", marginTop: 8, position: "relative" }}>
        <MapContainer
          center={[11.5, 79.5]}
          zoom={7}
          style={{ height: "100%", width: "100%", borderRadius: 8 }}
          zoomControl
        >
          {/* Light basemap — district colors pop properly on white/light background */}
          <TileLayer
            attribution="&copy; <a href='https://carto.com/'>CARTO</a>"
            url="https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png"
          />

          {/* Re-keyed on every risk/selection change → clean remount, no stale closure */}
          <GeoJSON
            key={geoJsonKey}
            ref={geoJsonRef}
            data={geoJsonData}
            style={getStyle}
            onEachFeature={onEachFeature}
          />

          <FitBounds layerRef={geoJsonRef} />

          {hospitalLocations.map(h => (
            <Marker key={h.name} position={[h.lat, h.lng]} icon={PLUS_ICON}>
              <Popup>
                <strong style={{ fontSize: 13 }}>{h.name}</strong><br />
                <span style={{ fontSize: 11, color: "#6b7280" }}>{h.district} District</span>
              </Popup>
            </Marker>
          ))}
        </MapContainer>

        {/* Legend rendered outside MapContainer so z-index works cleanly */}
        <RiskLegend />
      </div>
    </div>
  );
}

import { useEffect, useRef, useState } from "react";
import { MapContainer, TileLayer, GeoJSON, Marker, Popup, useMap } from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { DistrictData, RiskLevel } from "@/data/mockData";

interface TamilNaduMapProps {
  districts: DistrictData[];
  selectedDistrict: string | null;
  onSelectDistrict: (id: string) => void;
}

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

const plusIcon = L.divIcon({
  className: "custom-plus-icon",
  html: `<div style="font-size:18px;color:#38bdf8;font-weight:bold;">+</div>`,
  iconSize: [20, 20],
  iconAnchor: [10, 10]
});

function getDistrictColor(risk: string) {
  switch (risk) {
    case "Normal":
      return "#22c55e";
    case "Watch":
      return "#eab308";
    case "Warning":
      return "#f97316";
    case "Critical":
      return "#ef4444";
    default:
      return "#334155";
  }
}

function FitBoundsComponent({ geoJsonRef }: { geoJsonRef: React.RefObject<L.GeoJSON> }) {
  const map = useMap();
  
  useEffect(() => {
    if (geoJsonRef.current) {
      const bounds = geoJsonRef.current.getBounds();
      map.fitBounds(bounds, { padding: [20, 20] });
    }
  }, [geoJsonRef, map]);

  return null;
}

export default function TamilNaduMap({ districts, selectedDistrict, onSelectDistrict }: TamilNaduMapProps) {
  const geoJsonRef = useRef<L.GeoJSON | null>(null);
  const [geoJsonData, setGeoJsonData] = useState<any>(null);

  const districtRiskData = districts.reduce((acc, d) => {
    acc[d.id] = {
      risk: d.riskLevel === "normal" ? "Normal" :
            d.riskLevel === "watch" ? "Watch" :
            d.riskLevel === "warning" ? "Warning" : "Critical",
      ...d
    };
    return acc;
  }, {} as Record<string, any>);

  useEffect(() => {
    fetch("/maps/tamilnadu-districts.geojson")
      .then(res => res.json())
      .then(data => setGeoJsonData(data))
      .catch(err => console.error("Failed to load GeoJSON:", err));
  }, []);

  const getDistrictStyle = (feature: any) => {
    const districtId = feature.properties?.id;
    const risk = districtRiskData[districtId]?.risk;
    const isSelected = selectedDistrict === districtId;

    return {
      fillColor: getDistrictColor(risk),
      weight: isSelected ? 3 : 1,
      color: isSelected ? "#06b6d4" : "#1e293b",
      fillOpacity: 0.7
    };
  };

  const onEachFeature = (feature: any, layer: L.Layer) => {
    const districtId = feature.properties?.id;
    if (!districtId) return;

    const district = districtRiskData[districtId];
    if (!district) return;

    layer.bindTooltip(
      `<div style="font-family: Inter, sans-serif;">
        <strong style="font-size: 14px;">${district.name}</strong><br/>
        <span style="font-weight: 600;">${district.risk}</span><br/>
        <span style="font-size: 12px;">Cluster: ${district.dominantCluster}</span><br/>
        <span style="font-size: 12px;">Hospitals: ${district.activeHospitals}</span>
      </div>`,
      { sticky: true }
    );

    layer.on({
      click: () => {
        onSelectDistrict(districtId);
      },
      mouseover: (e: L.LeafletMouseEvent) => {
        const target = e.target;
        target.setStyle({ weight: 3 });
      },
      mouseout: (e: L.LeafletMouseEvent) => {
        if (geoJsonRef.current && selectedDistrict !== districtId) {
          geoJsonRef.current.resetStyle(e.target);
        }
      }
    });
  };

  useEffect(() => {
    if (geoJsonRef.current) {
      geoJsonRef.current.eachLayer((layer: any) => {
        const districtId = layer.feature?.properties?.id;
        if (districtId) {
          layer.setStyle(getDistrictStyle(layer.feature));
        }
      });
    }
  }, [selectedDistrict, districts]);

  if (!geoJsonData) {
    return (
      <div className="glass-card p-4 flex-1" style={{ minHeight: "400px" }}>
        <span className="section-title">Tamil Nadu District Heatmap</span>
        <div className="flex items-center justify-center h-full">
          <span className="text-muted-foreground">Loading map...</span>
        </div>
      </div>
    );
  }

  return (
    <div className="glass-card p-4 flex-1" style={{ minHeight: "400px", maxHeight: "600px" }}>
      <span className="section-title">Tamil Nadu District Heatmap</span>
      <div style={{ height: "calc(100% - 32px)", marginTop: "8px" }}>
        <MapContainer
          center={[10.8505, 78.6569]}
          zoom={6}
          style={{ height: "100%", width: "100%", borderRadius: "8px" }}
          zoomControl={true}
        >
          <TileLayer
            attribution=""
            url="https://{s}.basemaps.cartocdn.com/dark_nolabels/{z}/{x}/{y}{r}.png"
          />
          <GeoJSON
            ref={geoJsonRef}
            data={geoJsonData}
            style={getDistrictStyle}
            onEachFeature={onEachFeature}
          />
          {geoJsonData && <FitBoundsComponent geoJsonRef={geoJsonRef} />}
          {hospitalLocations.map(h => (
            <Marker key={h.name} position={[h.lat, h.lng]} icon={plusIcon}>
              <Popup>
                <strong>{h.name}</strong><br/>
                District: {h.district}
              </Popup>
            </Marker>
          ))}
        </MapContainer>
      </div>
    </div>
  );
}

import { useState } from "react";
import { DistrictData, ClimateData } from "@/data/mockData";
import TamilNaduMap from "../TamilNaduMap";
import AnalyticsPanel from "./AnalyticsPanel";

interface MapsViewProps {
  districts: DistrictData[];
  climate: ClimateData;
}

export default function MapsView({ districts, climate }: MapsViewProps) {
  const [selectedDistrict, setSelectedDistrict] = useState<string | null>("chennai");
  const districtData = districts.find(d => d.id === selectedDistrict) ?? null;

  return (
    <div className="flex gap-4 flex-1 animate-fade-in">
      <TamilNaduMap
        districts={districts}
        selectedDistrict={selectedDistrict}
        onSelectDistrict={setSelectedDistrict}
      />
      <AnalyticsPanel district={districtData} climate={climate} />
    </div>
  );
}

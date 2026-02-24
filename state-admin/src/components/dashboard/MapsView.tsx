import { useState } from "react";
import { DistrictData, ClimateData } from "@/data/mockData";
import TamilNaduMap from "../TamilNaduMap";
import AnalyticsPanel from "./AnalyticsPanel";

type QuarterLabel = "Q1" | "Q2" | "Q3" | "Q4";

interface MapsViewProps {
  districts: DistrictData[];
  climate: ClimateData;
  selectedQuarter?: QuarterLabel | null;
}

export default function MapsView({ districts, climate, selectedQuarter }: MapsViewProps) {
  const [selectedDistrict, setSelectedDistrict] = useState<string | null>("chennai");
  const districtData = districts.find(d => d.id === selectedDistrict) ?? null;

  return (
    <div className="flex gap-4 flex-1 animate-fade-in">
      <TamilNaduMap
        districts={districts}
        selectedDistrict={selectedDistrict}
        onSelectDistrict={setSelectedDistrict}
        selectedQuarter={selectedQuarter ?? null}
      />
      <AnalyticsPanel district={districtData} climate={climate} selectedQuarter={selectedQuarter ?? null} />
    </div>
  );
}

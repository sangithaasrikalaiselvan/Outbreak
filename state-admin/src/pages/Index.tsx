import { useState, useMemo, useCallback } from "react";
import { Activity, Database, Loader2 } from "lucide-react";
import TopControlBar from "@/components/dashboard/TopControlBar";
import LeftPanel, { ViewType } from "@/components/dashboard/LeftPanel";
import MapsView from "@/components/dashboard/MapsView";
import OutbreakPredictions from "@/components/dashboard/OutbreakPredictions";
import NoticesAlerts from "@/components/dashboard/NoticesAlerts";
import { useSimulation } from "@/hooks/useSimulation";
import { useBackendData } from "@/hooks/useBackendData";
import { seasons, getDistrictData } from "@/data/mockData";

type QuarterLabel = "Q1" | "Q2" | "Q3" | "Q4";

// Maps each v3 quarter to the closest mock seasonKey (for mock chart / mock district fallback).
const QUARTER_SEASON_KEY: Record<QuarterLabel, string> = {
  Q1: "jan-apr",  // Dec–Feb — closest legacy season
  Q2: "jan-apr",  // Mar–Apr — within jan-apr legacy season
  Q3: "may-aug",  // May–Aug — exact match
  Q4: "sep-dec",  // Sep–Nov — closest legacy season
};

// Direct start date for each v3 quarter:
//   Q1 = Dec–Feb  → Dec 1 (v3 quarter begins in December)
//   Q2 = Mar–Apr  → Mar 1
//   Q3 = May–Aug  → May 1
//   Q4 = Sep–Nov  → Sep 1
const QUARTER_START_DATES: Record<QuarterLabel, Date> = {
  Q1: new Date(2025, 11, 1),  // Dec 1, 2025
  Q2: new Date(2026,  2, 1),  // Mar 1, 2026
  Q3: new Date(2026,  4, 1),  // May 1, 2026
  Q4: new Date(2026,  8, 1),  // Sep 1, 2026
};

const Index = () => {
  const [activeView,      setActiveView]      = useState<ViewType>("maps");
  // null = no filter (initial load shows all data, backward-compatible)
  const [selectedQuarter, setSelectedQuarter] = useState<QuarterLabel | null>(null);

  const sim     = useSimulation();
  const backend = useBackendData(selectedQuarter);   // quarter drives URL param

  // When a quarter button is clicked:
  //   1. Set selectedQuarter → useBackendData rebuilds its URL and refetches
  //      immediately with the matching ?quarter=Qx filter.
  //   2. Jump the simulation clock to the matching date range.
  const handleQuarterChange = useCallback((q: QuarterLabel) => {
    setSelectedQuarter(q);
    sim.jumpToDate(QUARTER_START_DATES[q]);
  }, [sim]);

  // Derive mock data keys from the active quarter (fallback: "may-aug").
  const seasonKey = selectedQuarter ? QUARTER_SEASON_KEY[selectedQuarter] : "may-aug";
  const climate   = (seasons.find(s => s.months === seasonKey) ?? seasons[1]).climate;

  // Build mock districts for the active season (used as fallback / supplement).
  const mockDistricts = useMemo(
    () => getDistrictData(seasonKey, sim.dayOffset),
    [seasonKey, sim.dayOffset]
  );

  // Merge strategy: prefer real backend data per district; supplement any
  // missing districts from mock so all 5 polygons always appear on the map.
  const districts = useMemo(() => {
    if (!backend.hasRealData) return mockDistricts;
    const backendIds = new Set(backend.districts.map(d => d.id));
    const missing = mockDistricts.filter(d => !backendIds.has(d.id));
    return missing.length === 0 ? backend.districts : [...backend.districts, ...missing];
  }, [backend.hasRealData, backend.districts, mockDistricts]);

  return (
    <div className="flex flex-col h-screen overflow-hidden bg-background">
      {/* Header */}
      <div className="px-4 pt-3 pb-2 flex items-center gap-3">
        <div className="flex items-center gap-2">
          <Activity className="w-5 h-5 text-primary" />
          <h1 className="text-base font-bold tracking-tight text-foreground">
            Tamil Nadu Health Command Center
          </h1>
        </div>
        <span className="text-xs text-muted-foreground mono-text ml-auto">
          STATE ADMIN DASHBOARD
        </span>
        {/* Live data indicator */}
        {!backend.loading && (
          <span className={`flex items-center gap-1.5 text-xs mono-text ${
            backend.hasRealData ? "text-emerald-400" : "text-muted-foreground"
          }`}>
            {backend.hasRealData
              ? <><Database className="w-3 h-3" /> LIVE DATA</>  
              : <><Loader2 className="w-3 h-3 animate-spin" /> MOCK — run aggregation to load real data</>}
          </span>
        )}
      </div>

      {/* Top Control Bar */}
      <div className="px-4 pb-3">
        <TopControlBar
          selectedQuarter={selectedQuarter}
          onQuarterChange={handleQuarterChange}
          isPlaying={sim.isPlaying}
          onPlay={sim.play}
          onPause={sim.pause}
          onReset={sim.reset}
          currentDate={sim.currentDate}
        />
      </div>

      {/* Main Content */}
      <div className="flex flex-1 overflow-hidden px-4 pb-4 gap-4">
        <LeftPanel activeView={activeView} onViewChange={setActiveView} />
        <div className="flex-1 flex overflow-auto">
          {activeView === "maps" && (
            <MapsView districts={districts} climate={climate} selectedQuarter={selectedQuarter} />
          )}
          {activeView === "predictions" && (
            <OutbreakPredictions
              seasonKey={seasonKey}
              dayOffset={sim.dayOffset}
              predictions={backend.predictions}
              hasRealData={backend.hasRealData}
              selectedQuarter={selectedQuarter}
            />
          )}
          {activeView === "alerts" && (
            <NoticesAlerts seasonKey={seasonKey} dayOffset={sim.dayOffset} />
          )}
        </div>
      </div>
    </div>
  );
};

export default Index;

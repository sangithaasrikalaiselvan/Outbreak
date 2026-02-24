export type RiskLevel = "normal" | "watch" | "warning" | "critical";

export interface DistrictData {
  id: string;
  name: string;
  riskLevel: RiskLevel;
  confidence: number;
  dominantCluster: string;
  activeHospitals: number;
  feverCases: number;
  erLoad: number;
  icuUsage: number;
  explanation: string;
  /** 4-quarter case breakdown from the backend (absent on mock data — treated as 0). */
  quarter_breakdown_v2?: Record<"Q1" | "Q2" | "Q3" | "Q4", number>;
  /** 4-quarter case breakdown (v3 mapping, absent on mock data — treated as 0). */
  quarter_breakdown_v3?: Record<"Q1" | "Q2" | "Q3" | "Q4", number>;
}

export interface ClimateData {
  temperature: number;
  humidity: number;
  rainfallIndex: number;
}

export interface AlertData {
  id: string;
  severity: "HIGH" | "MEDIUM";
  district: string;
  message: string;
}

export interface SeasonConfig {
  label: string;
  months: string;
  climate: ClimateData;
}

export const seasons: SeasonConfig[] = [
  { label: "Jan – Apr", months: "jan-apr", climate: { temperature: 32, humidity: 65, rainfallIndex: 12 } },
  { label: "May – Aug", months: "may-aug", climate: { temperature: 38, humidity: 78, rainfallIndex: 45 } },
  { label: "Sept – Dec", months: "sep-dec", climate: { temperature: 29, humidity: 85, rainfallIndex: 78 } },
];

const baseDistricts: DistrictData[] = [
  { id: "chennai", name: "Chennai", riskLevel: "critical", confidence: 89, dominantCluster: "Fever + Respiratory", activeHospitals: 42, feverCases: 78, erLoad: 85, icuUsage: 72, explanation: "Driven by respiratory + fever surge in dense urban zones." },
  { id: "thiruvallur", name: "Thiruvallur", riskLevel: "warning", confidence: 74, dominantCluster: "Dengue + Fever", activeHospitals: 18, feverCases: 55, erLoad: 62, icuUsage: 48, explanation: "Dengue cluster emerging near water-logged areas." },
  { id: "kanchipuram", name: "Kanchipuram", riskLevel: "watch", confidence: 61, dominantCluster: "GI + Waterborne", activeHospitals: 14, feverCases: 34, erLoad: 41, icuUsage: 28, explanation: "Moderate waterborne illness reports post-rainfall." },
  { id: "chengalpattu", name: "Chengalpattu", riskLevel: "normal", confidence: 45, dominantCluster: "Seasonal Flu", activeHospitals: 12, feverCases: 18, erLoad: 25, icuUsage: 15, explanation: "Stable conditions with minor seasonal flu activity." },
  { id: "viluppuram", name: "Viluppuram", riskLevel: "watch", confidence: 58, dominantCluster: "Fever + Malaria", activeHospitals: 16, feverCases: 42, erLoad: 38, icuUsage: 22, explanation: "Rural fever clusters under observation." },
];

const seasonVariants: Record<string, Partial<DistrictData>[]> = {
  "jan-apr": [
    { riskLevel: "warning", confidence: 72, feverCases: 60, erLoad: 68, icuUsage: 55 },
    { riskLevel: "watch", confidence: 58, feverCases: 38, erLoad: 45, icuUsage: 32 },
    { riskLevel: "normal", confidence: 42, feverCases: 22, erLoad: 30, icuUsage: 18 },
    { riskLevel: "normal", confidence: 38, feverCases: 15, erLoad: 20, icuUsage: 12 },
    { riskLevel: "normal", confidence: 40, feverCases: 28, erLoad: 25, icuUsage: 16 },
  ],
  "may-aug": [
    { riskLevel: "critical", confidence: 89, feverCases: 78, erLoad: 85, icuUsage: 72 },
    { riskLevel: "warning", confidence: 74, feverCases: 55, erLoad: 62, icuUsage: 48 },
    { riskLevel: "watch", confidence: 61, feverCases: 34, erLoad: 41, icuUsage: 28 },
    { riskLevel: "normal", confidence: 45, feverCases: 18, erLoad: 25, icuUsage: 15 },
    { riskLevel: "watch", confidence: 58, feverCases: 42, erLoad: 38, icuUsage: 22 },
  ],
  "sep-dec": [
    { riskLevel: "critical", confidence: 92, feverCases: 90, erLoad: 92, icuUsage: 80 },
    { riskLevel: "critical", confidence: 82, feverCases: 70, erLoad: 78, icuUsage: 65 },
    { riskLevel: "warning", confidence: 71, feverCases: 52, erLoad: 58, icuUsage: 42 },
    { riskLevel: "watch", confidence: 55, feverCases: 30, erLoad: 35, icuUsage: 25 },
    { riskLevel: "warning", confidence: 68, feverCases: 58, erLoad: 55, icuUsage: 38 },
  ],
};

export function getDistrictData(seasonKey: string, dayOffset: number = 0): DistrictData[] {
  const variants = seasonVariants[seasonKey] || seasonVariants["may-aug"];
  return baseDistricts.map((d, i) => {
    const v = variants[i];
    const jitter = Math.sin(dayOffset * 0.3 + i) * 8;
    const fever = Math.max(5, Math.round((v.feverCases ?? d.feverCases) + jitter));
    const er = Math.max(5, Math.min(100, Math.round((v.erLoad ?? d.erLoad) + jitter * 0.8)));
    const icu = Math.max(5, Math.min(100, Math.round((v.icuUsage ?? d.icuUsage) + jitter * 0.6)));
    
    let riskLevel = v.riskLevel ?? d.riskLevel;
    if (fever > 75) riskLevel = "critical";
    else if (fever > 50) riskLevel = riskLevel === "normal" ? "watch" : riskLevel;

    return { ...d, ...v, riskLevel, feverCases: fever, erLoad: er, icuUsage: icu };
  });
}

export function getTrendData(seasonKey: string, days: number): { day: number; risk: number; label: string }[] {
  const base = seasonKey === "sep-dec" ? 70 : seasonKey === "may-aug" ? 55 : 35;
  return Array.from({ length: days }, (_, i) => ({
    day: i + 1,
    risk: Math.max(10, Math.min(100, base + Math.sin(i * 0.4) * 20 + Math.random() * 10)),
    label: `Day ${i + 1}`,
  }));
}

export const alerts: AlertData[] = [
  { id: "1", severity: "HIGH", district: "Chennai", message: "Prepare isolation wards for respiratory surge. ICU capacity at 72%." },
  { id: "2", severity: "HIGH", district: "Thiruvallur", message: "Dengue vector control teams needed in 4 sub-districts immediately." },
  { id: "3", severity: "MEDIUM", district: "Kanchipuram", message: "Waterborne illness reports increasing. Monitor water supply systems." },
  { id: "4", severity: "MEDIUM", district: "Viluppuram", message: "Fever cluster in rural blocks. Deploy mobile testing units." },
  { id: "5", severity: "HIGH", district: "Chennai", message: "ER load exceeding 85%. Activate overflow protocols." },
  { id: "6", severity: "MEDIUM", district: "Chengalpattu", message: "Seasonal flu vaccination drive recommended for vulnerable populations." },
];

export const districtList = baseDistricts.map(d => d.name);
export const hospitalsByDistrict: Record<string, string[]> = {
  Chennai: ["GH Chennai", "Rajiv Gandhi GH", "Stanley Medical", "Kilpauk Medical"],
  Thiruvallur: ["GH Thiruvallur", "Ponneri GH"],
  Kanchipuram: ["GH Kanchipuram", "Sriperumbudur GH"],
  Chengalpattu: ["GH Chengalpattu", "Tambaram GH"],
  Viluppuram: ["GH Viluppuram", "Tindivanam GH"],
};

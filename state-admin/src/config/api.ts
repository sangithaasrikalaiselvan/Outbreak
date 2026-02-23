/**
 * State Admin API Configuration
 * Backend base URL for Tamil Nadu State-level monitoring endpoints
 */
export const API_BASE_URL = "http://127.0.0.1:8000";

/**
 * API Endpoints for State Admin Dashboard
 * Note: Most of these endpoints are not yet implemented in the backend
 * Currently using mock data from src/data/mockData.ts
 */
export const API_ENDPOINTS = {
  // Districts
  districts: {
    list: `${API_BASE_URL}/api/state-admin/districts`,
    detail: (id: string) => `${API_BASE_URL}/api/state-admin/districts/${id}`,
    risk: `${API_BASE_URL}/api/state-admin/districts/risk-summary`,
  },
  
  // Hospitals
  hospitals: {
    list: `${API_BASE_URL}/api/state-admin/hospitals`,
    detail: (id: string) => `${API_BASE_URL}/api/state-admin/hospitals/${id}`,
    byDistrict: (districtId: string) => 
      `${API_BASE_URL}/api/state-admin/hospitals?district_id=${districtId}`,
  },
  
  // Outbreak Clusters
  clusters: {
    list: `${API_BASE_URL}/api/state-admin/outbreak-clusters`,
    active: `${API_BASE_URL}/api/state-admin/outbreak-clusters?status=active`,
  },
  
  // Alerts & Notifications
  alerts: {
    list: `${API_BASE_URL}/api/state-admin/alerts`,
    active: `${API_BASE_URL}/api/state-admin/alerts?status=active`,
  },
  
  // Climate Data
  climate: {
    current: `${API_BASE_URL}/api/state-admin/climate/current`,
    byDistrict: (districtId: string) => 
      `${API_BASE_URL}/api/state-admin/climate/${districtId}`,
  },
  
  // Analytics
  analytics: {
    stateSummary: `${API_BASE_URL}/api/state-admin/analytics/summary`,
    trends: `${API_BASE_URL}/api/state-admin/analytics/trends`,
  },
  
  // Simulation
  simulation: {
    start: `${API_BASE_URL}/api/state-admin/simulation/start`,
    stop: `${API_BASE_URL}/api/state-admin/simulation/stop`,
    status: `${API_BASE_URL}/api/state-admin/simulation/status`,
  },
  
  // Hospital Context (for district-hospital view)
  context: {
    get: (contextId: string) => `${API_BASE_URL}/api/context/${contextId}`,
    hospitals: `${API_BASE_URL}/api/context/hospital`,
  },
};

/**
 * Fetch helper with error handling
 */
export async function apiFetch<T>(url: string, options?: RequestInit): Promise<T> {
  try {
    const response = await fetch(url, {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        ...options?.headers,
      },
    });
    
    if (!response.ok) {
      throw new Error(`API Error: ${response.status} ${response.statusText}`);
    }
    
    return await response.json();
  } catch (error) {
    console.error('API request failed:', error);
    throw error;
  }
}
